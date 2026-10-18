"""TLS probe using ssl + cryptography when available."""

from __future__ import annotations

import socket
import ssl
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend

    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False


@dataclass
class CertInfo:
    host: str = ""
    port: int = 443
    subject: str = ""
    issuer: str = ""
    serial: str = ""
    version: int = 0
    not_before: str = ""
    not_after: str = ""
    days_remaining: Optional[int] = None
    san: List[str] = field(default_factory=list)
    fingerprint_sha256: str = ""
    tls_version: str = ""
    cipher: str = ""
    signature_algorithm: str = ""
    public_key_bits: Optional[int] = None
    error: str = ""
    ok: bool = False


def _dn_from_crypto(name) -> str:
    try:
        return ", ".join(f"{a.oid._name}={a.value}" for a in name)
    except Exception:
        return str(name)


class TLSInspector:
    def inspect(self, host: str, port: int = 443, timeout: float = 8.0) -> CertInfo:
        host = host.strip().replace("https://", "").replace("http://", "").split("/")[0]
        if ":" in host and not host.startswith("["):
            h, _, p = host.rpartition(":")
            if p.isdigit():
                host, port = h, int(p)

        info = CertInfo(host=host, port=port)
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection((host, port), timeout=timeout) as raw:
                with ctx.wrap_socket(raw, server_hostname=host) as ssock:
                    info.tls_version = ssock.version() or ""
                    cipher = ssock.cipher()
                    info.cipher = f"{cipher[0]} {cipher[1]}bits" if cipher else ""
                    der = ssock.getpeercert(binary_form=True)
                    pem_cert = ssock.getpeercert()
                    info.ok = True
                    if pem_cert:
                        info.subject = _dn(pem_cert.get("subject"))
                        info.issuer = _dn(pem_cert.get("issuer"))
                        info.serial = str(pem_cert.get("serialNumber", ""))
                        info.not_before = pem_cert.get("notBefore", "")
                        info.not_after = pem_cert.get("notAfter", "")
                        info.days_remaining = _days_left(info.not_after)
                        sans = pem_cert.get("subjectAltName") or []
                        info.san = [v for t, v in sans if t == "DNS"]
                    if der:
                        import hashlib

                        info.fingerprint_sha256 = hashlib.sha256(der).hexdigest()
                        if HAS_CRYPTO:
                            cert = x509.load_der_x509_certificate(der, default_backend())
                            info.subject = _dn_from_crypto(cert.subject) or info.subject
                            info.issuer = _dn_from_crypto(cert.issuer) or info.issuer
                            info.serial = format(cert.serial_number, "x")
                            try:
                                info.signature_algorithm = cert.signature_hash_algorithm.name  # type: ignore
                            except Exception:
                                pass
                            try:
                                pk = cert.public_key()
                                info.public_key_bits = getattr(pk, "key_size", None)
                            except Exception:
                                pass
                            try:
                                ext = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
                                info.san = ext.value.get_values_for_type(x509.DNSName)
                            except Exception:
                                pass
                            nb = cert.not_valid_before_utc if hasattr(cert, "not_valid_before_utc") else cert.not_valid_before.replace(tzinfo=timezone.utc)
                            na = cert.not_valid_after_utc if hasattr(cert, "not_valid_after_utc") else cert.not_valid_after.replace(tzinfo=timezone.utc)
                            info.not_before = nb.isoformat()
                            info.not_after = na.isoformat()
                            info.days_remaining = (na - datetime.now(timezone.utc)).days
        except Exception as exc:
            info.error = str(exc)
            info.ok = False
            logger.debug("TLS %s:%s %s", host, port, exc)
        return info


def _dn(parts) -> str:
    if not parts:
        return ""
    items = []
    for rdn in parts:
        for k, v in rdn:
            items.append(f"{k}={v}")
    return ", ".join(items)


def _days_left(not_after: str) -> Optional[int]:
    if not not_after:
        return None
    for fmt in ("%b %d %H:%M:%S %Y %Z", "%Y%m%d%H%M%SZ", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            exp = datetime.strptime(not_after.replace("+00:00", "+0000"), fmt)
            if exp.tzinfo is None:
                return (exp - datetime.utcnow()).days
            return (exp - datetime.now(timezone.utc)).days
        except ValueError:
            continue
    return None
