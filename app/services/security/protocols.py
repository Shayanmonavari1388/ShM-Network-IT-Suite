"""Security protocol inspection – TLS versions, weak ciphers, SSH ident, cert hygiene.

Real socket/ssl probes only. No invented scores.
"""

from __future__ import annotations

import socket
import ssl
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple

from app.core.logging import get_logger
from app.services.security.audit import Finding

logger = get_logger(__name__)


@dataclass
class ProtocolReport:
    host: str = ""
    port: int = 443
    ok: bool = False
    findings: List[Finding] = field(default_factory=list)
    tls_version_negotiated: str = ""
    cipher: str = ""
    alpn: str = ""
    cert_subject: str = ""
    cert_issuer: str = ""
    days_remaining: Optional[int] = None
    fingerprint_sha256: str = ""
    versions_accepted: List[str] = field(default_factory=list)
    versions_rejected: List[str] = field(default_factory=list)
    ssh_banner: str = ""
    error: str = ""


def _try_tls_version(host: str, port: int, version_const, label: str, timeout: float) -> Tuple[bool, str, str]:
    """Return (accepted, negotiated_or_error, cipher)."""
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        # Restrict to one version when API allows
        if hasattr(ctx, "minimum_version") and hasattr(ssl, "TLSVersion"):
            try:
                ctx.minimum_version = version_const
                ctx.maximum_version = version_const
            except Exception:
                pass
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as ssock:
                ver = ssock.version() or label
                cipher = ssock.cipher()
                cname = cipher[0] if cipher else ""
                return True, ver, cname
    except Exception as exc:
        return False, str(exc)[:100], ""


class ProtocolSecurityAuditor:
    def audit_tls(self, host: str, port: int = 443, timeout: float = 6.0) -> ProtocolReport:
        host = host.strip().replace("https://", "").replace("http://", "").split("/")[0]
        if ":" in host and not host.startswith("["):
            h, _, p = host.rpartition(":")
            if p.isdigit():
                host, port = h, int(p)

        rep = ProtocolReport(host=host, port=port)

        # Primary connection with verification
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection((host, port), timeout=timeout) as raw:
                with ctx.wrap_socket(raw, server_hostname=host) as ssock:
                    rep.ok = True
                    rep.tls_version_negotiated = ssock.version() or ""
                    cipher = ssock.cipher()
                    rep.cipher = f"{cipher[0]} {cipher[1]}bits" if cipher else ""
                    try:
                        rep.alpn = ssock.selected_alpn_protocol() or ""
                    except Exception:
                        pass
                    cert = ssock.getpeercert()
                    der = ssock.getpeercert(binary_form=True)
                    if cert:
                        rep.cert_subject = _dn(cert.get("subject"))
                        rep.cert_issuer = _dn(cert.get("issuer"))
                        rep.days_remaining = _days_left(cert.get("notAfter", ""))
                    if der:
                        import hashlib
                        rep.fingerprint_sha256 = hashlib.sha256(der).hexdigest()
        except Exception as exc:
            rep.error = str(exc)
            # still try version probes without verify
            logger.debug("TLS primary failed: %s", exc)

        # Version probes (CERT_NONE – only for capability check)
        version_tests = []
        if hasattr(ssl, "TLSVersion"):
            version_tests = [
                (getattr(ssl.TLSVersion, "TLSv1", None), "TLS 1.0"),
                (getattr(ssl.TLSVersion, "TLSv1_1", None), "TLS 1.1"),
                (getattr(ssl.TLSVersion, "TLSv1_2", None), "TLS 1.2"),
                (getattr(ssl.TLSVersion, "TLSv1_3", None), "TLS 1.3"),
            ]
        for const, label in version_tests:
            if const is None:
                continue
            ok, detail, _c = _try_tls_version(host, port, const, label, timeout)
            if ok:
                rep.versions_accepted.append(label)
            else:
                rep.versions_rejected.append(label)

        # Findings from real data
        if rep.ok:
            if rep.days_remaining is not None:
                if rep.days_remaining < 0:
                    rep.findings.append(Finding("critical", "tls", "Certificate expired", f"{rep.days_remaining} days"))
                elif rep.days_remaining < 14:
                    rep.findings.append(Finding("high", "tls", "Certificate expires soon", f"{rep.days_remaining} days left"))
                elif rep.days_remaining < 30:
                    rep.findings.append(Finding("medium", "tls", "Certificate expires within 30 days", f"{rep.days_remaining} days left"))
                else:
                    rep.findings.append(Finding("info", "tls", "Certificate validity", f"{rep.days_remaining} days left"))

            if "TLSv1.3" in (rep.tls_version_negotiated or ""):
                rep.findings.append(Finding("info", "tls", "Negotiated TLS 1.3", rep.tls_version_negotiated))
            elif "TLSv1.2" in (rep.tls_version_negotiated or ""):
                rep.findings.append(Finding("low", "tls", "Negotiated TLS 1.2", "Prefer TLS 1.3 when possible"))
            elif rep.tls_version_negotiated:
                rep.findings.append(Finding("high", "tls", f"Weak/old negotiated: {rep.tls_version_negotiated}", ""))

            for weak in ("TLS 1.0", "TLS 1.1"):
                if weak in rep.versions_accepted:
                    rep.findings.append(Finding("high", "tls", f"Server accepts {weak}", "Disable legacy TLS"))

            if "TLS 1.3" in rep.versions_accepted:
                rep.findings.append(Finding("info", "tls", "Server supports TLS 1.3", ""))
            if "TLS 1.2" not in rep.versions_accepted and "TLS 1.3" not in rep.versions_accepted and rep.versions_accepted:
                rep.findings.append(Finding("critical", "tls", "No TLS 1.2/1.3 detected", str(rep.versions_accepted)))

            ciph = (rep.cipher or "").upper()
            if any(x in ciph for x in ("RC4", "DES", "MD5", "NULL", "EXPORT", "ANON")):
                rep.findings.append(Finding("critical", "tls", "Weak cipher negotiated", rep.cipher))
            elif "3DES" in ciph:
                rep.findings.append(Finding("high", "tls", "3DES cipher", rep.cipher))
        else:
            rep.findings.append(Finding("high", "tls", "TLS handshake failed", rep.error[:160]))

        return rep

    def audit_ssh(self, host: str, port: int = 22, timeout: float = 5.0) -> ProtocolReport:
        rep = ProtocolReport(host=host, port=port)
        try:
            sock = socket.create_connection((host, port), timeout=timeout)
            sock.settimeout(3.0)
            banner = sock.recv(256).decode("utf-8", errors="replace").strip()
            sock.close()
            rep.ok = True
            rep.ssh_banner = banner
            if banner.startswith("SSH-1"):
                rep.findings.append(Finding("critical", "ssh", "SSH protocol 1", banner))
            elif "SSH-2" in banner or banner.startswith("SSH-2"):
                rep.findings.append(Finding("info", "ssh", "SSH-2 banner", banner[:120]))
            else:
                rep.findings.append(Finding("medium", "ssh", "Unexpected SSH banner", banner[:120]))
            # crude software hints
            low = banner.lower()
            if "openssh_7." in low or "openssh_6." in low or "openssh_5." in low:
                rep.findings.append(Finding("medium", "ssh", "Possibly old OpenSSH", banner))
        except OSError as exc:
            rep.error = str(exc)
            rep.findings.append(Finding("info", "ssh", "SSH unreachable", str(exc)[:120]))
        return rep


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
    for fmt in ("%b %d %H:%M:%S %Y %Z", "%Y%m%d%H%M%SZ"):
        try:
            exp = datetime.strptime(not_after, fmt)
            return (exp - datetime.utcnow()).days
        except ValueError:
            continue
    return None
