"""Web headers, probes, wifi risk helpers.

 No password cracking, no exploit delivery.
"""

from __future__ import annotations

import re
import socket
import ssl
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class Finding:
    severity: str  # critical | high | medium | low | info
    category: str
    title: str
    detail: str = ""



_OPEN = re.compile(r"open|none|\[ess\]", re.I)
_WEP = re.compile(r"\bwep\b", re.I)
_WPA3 = re.compile(r"wpa3|sae", re.I)
_WPA2 = re.compile(r"wpa2|rsn", re.I)
_WPA = re.compile(r"\bwpa\b", re.I)


def wifi_risk(security: str, encryption: str = "") -> Tuple[str, str]:
    s = f"{security} {encryption}".strip() or "unknown"
    if _OPEN.search(s) and not (_WPA.search(s) or _WPA2.search(s) or _WPA3.search(s)):
        return "critical", "Open network (no encryption)"
    if _WEP.search(s):
        return "critical", "WEP is broken – migrate to WPA2/WPA3"
    if _WPA3.search(s):
        return "info", "WPA3 – good"
    if _WPA2.search(s):
        return "low", "WPA2 – acceptable; prefer WPA3 if available"
    if _WPA.search(s):
        return "high", "WPA (v1) is weak – upgrade to WPA2/WPA3"
    return "medium", f"Unrecognized security: {s[:60]}"


def audit_wifi_aps(aps: list) -> List[Finding]:
    findings: List[Finding] = []
    for ap in aps:
        ssid = getattr(ap, "ssid", "") or "(hidden)"
        sec = getattr(ap, "security", "") or ""
        enc = getattr(ap, "encryption", "") or ""
        level, reason = wifi_risk(sec, enc)
        if level in ("critical", "high", "medium"):
            findings.append(
                Finding(
                    severity=level,
                    category="wifi",
                    title=f"Wi-Fi «{ssid}»",
                    detail=f"{reason} · auth={sec or '—'} · enc={enc or '—'}",
                )
            )
    return findings



IMPORTANT_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-content-type-options",
    "x-frame-options",
    "referrer-policy",
    "permissions-policy",
]


@dataclass
class WebAuditResult:
    url: str = ""
    ok: bool = False
    status: int = 0
    headers: Dict[str, str] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)
    error: str = ""


class WebSecurityAuditor:
    def audit(self, url: str, timeout: float = 8.0) -> WebAuditResult:
        r = WebAuditResult(url=url)
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
            r.url = url
        try:
            req = urllib.request.Request(
                url,
                method="GET",
                headers={"User-Agent": "ShM-Suite-SecurityAudit/1.6"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                r.status = getattr(resp, "status", 0) or resp.getcode()
                # headers case-insensitive map
                for k, v in resp.headers.items():
                    r.headers[k.lower()] = v
                r.ok = True
        except Exception as exc:
            r.error = str(exc)
            r.findings.append(
                Finding("high", "web", "Request failed", r.error[:200])
            )
            return r

        if url.startswith("http://"):
            r.findings.append(
                Finding("high", "web", "HTTP without TLS", "Site served over cleartext HTTP")
            )

        for h in IMPORTANT_HEADERS:
            if h not in r.headers:
                sev = "medium" if h in ("strict-transport-security", "content-security-policy") else "low"
                r.findings.append(
                    Finding(sev, "web", f"Missing header: {h}", "Add this response header")
                )

        server = r.headers.get("server", "")
        if server and any(x in server.lower() for x in ("apache/", "nginx/", "iis/", "microsoft-iis")):
            r.findings.append(
                Finding("info", "web", "Server header present", f"Server: {server[:80]}")
            )

        xcto = r.headers.get("x-content-type-options", "")
        if xcto and xcto.lower() != "nosniff":
            r.findings.append(
                Finding("low", "web", "X-Content-Type-Options odd value", xcto)
            )
        return r



@dataclass
class ServiceProbe:
    host: str
    port: int
    open: bool = False
    banner: str = ""
    latency_ms: float = 0.0
    error: str = ""
    note: str = ""


class ServiceProbeService:
    """TCP connect + optional banner – no credentials, no brute force."""

    KNOWN = {
        3306: "MySQL/MariaDB",
        5432: "PostgreSQL",
        1433: "Microsoft SQL Server",
        1521: "Oracle",
        27017: "MongoDB",
        6379: "Redis",
        11211: "Memcached",
        9200: "Elasticsearch",
        5984: "CouchDB",
        22: "SSH",
        21: "FTP",
        23: "Telnet",
        3389: "RDP",
        445: "SMB",
        139: "NetBIOS",
    }

    def probe(self, host: str, port: int, timeout: float = 3.0) -> ServiceProbe:
        import time
        r = ServiceProbe(host=host, port=port, note=self.KNOWN.get(port, ""))
        t0 = time.perf_counter()
        try:
            sock = socket.create_connection((host, port), timeout=timeout)
            r.open = True
            r.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            sock.settimeout(1.0)
            try:
                data = sock.recv(256)
                if data:
                    r.banner = data.decode("utf-8", errors="replace").strip()[:120]
            except Exception:
                pass
            sock.close()
            if port in (21, 23) and r.open:
                r.note = (r.note + " · cleartext protocol – avoid on untrusted networks").strip(" ·")
            if port == 6379 and r.open and not r.banner:
                r.note = "Redis port open – ensure bind/auth not exposed to internet"
        except OSError as exc:
            r.error = str(exc)
            r.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return r

    def probe_common_db(self, host: str) -> List[ServiceProbe]:
        ports = [3306, 5432, 1433, 1521, 27017, 6379, 9200]
        return [self.probe(host, p) for p in ports]



def password_strength(password: str) -> Finding:
    """Local heuristic only – does not crack or submit anywhere."""
    if not password:
        return Finding("info", "password", "Empty password", "")
    score = 0
    detail = []
    if len(password) >= 12:
        score += 2
        detail.append("length≥12")
    elif len(password) >= 8:
        score += 1
        detail.append("length≥8")
    else:
        detail.append("short")
    if re.search(r"[a-z]", password) and re.search(r"[A-Z]", password):
        score += 1
        detail.append("mixed case")
    if re.search(r"\d", password):
        score += 1
        detail.append("digit")
    if re.search(r"[^A-Za-z0-9]", password):
        score += 1
        detail.append("symbol")
    common = {"password", "123456", "admin", "qwerty", "letmein", "welcome"}
    if password.lower() in common:
        return Finding("critical", "password", "Common password", "Change immediately")
    if score >= 5:
        return Finding("info", "password", "Strong (heuristic)", ", ".join(detail))
    if score >= 3:
        return Finding("medium", "password", "Moderate (heuristic)", ", ".join(detail))
    return Finding("high", "password", "Weak (heuristic)", ", ".join(detail))
