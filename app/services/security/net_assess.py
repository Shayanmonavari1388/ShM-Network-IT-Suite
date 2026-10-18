"""Path checks, HTTP methods, DNS, banner grab."""

from __future__ import annotations

import concurrent.futures
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

from app.core.logging import get_logger

logger = get_logger(__name__)

COMMON_PATHS = [
    "/", "/robots.txt", "/sitemap.xml", "/.env", "/admin", "/login",
    "/wp-login.php", "/wp-admin/", "/api", "/api/v1", "/swagger",
    "/graphql", "/server-status", "/.git/HEAD", "/backup", "/phpinfo.php",
    "/actuator/health", "/manager/html", "/console",
]

HTTP_METHODS = ["GET", "HEAD", "OPTIONS", "POST", "PUT", "DELETE", "TRACE", "PATCH"]


@dataclass
class PathHit:
    path: str
    status: int = 0
    length: int = 0
    error: str = ""


@dataclass
class MethodResult:
    method: str
    status: int = 0
    allow: str = ""
    error: str = ""


@dataclass
class DnsRecord:
    rtype: str
    value: str


@dataclass
class BannerResult:
    host: str
    port: int
    open: bool = False
    banner: str = ""
    error: str = ""


class WebPathChecker:
    def check(self, base_url: str, timeout: float = 5.0, paths: Optional[List[str]] = None) -> List[PathHit]:
        if not base_url.startswith(("http://", "https://")):
            base_url = "https://" + base_url
        paths = paths or COMMON_PATHS
        hits: List[PathHit] = []
        for path in paths:
            url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
            if path == "/":
                url = base_url.rstrip("/") + "/"
            h = PathHit(path=path)
            try:
                req = urllib.request.Request(url, method="GET", headers={"User-Agent": "ShM-Suite-Assess/1.9"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = resp.read(2048)
                    h.status = resp.status
                    h.length = len(body)
            except urllib.error.HTTPError as e:
                h.status = e.code
                try:
                    h.length = len(e.read(512))
                except Exception:
                    pass
            except Exception as exc:
                h.error = str(exc)[:80]
            hits.append(h)
        return hits


class HttpMethodProbe:
    def probe(self, url: str, timeout: float = 5.0) -> List[MethodResult]:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        out: List[MethodResult] = []
        for m in HTTP_METHODS:
            r = MethodResult(method=m)
            try:
                req = urllib.request.Request(url, method=m, headers={"User-Agent": "ShM-Suite-Assess/1.9"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    r.status = resp.status
                    r.allow = resp.headers.get("Allow", "")
            except urllib.error.HTTPError as e:
                r.status = e.code
                r.allow = e.headers.get("Allow", "") if e.headers else ""
            except Exception as exc:
                r.error = str(exc)[:80]
            out.append(r)
        return out


class DnsAssess:
    def lookup_all(self, name: str) -> List[DnsRecord]:
        records: List[DnsRecord] = []
        # system / dnspython
        try:
            import dns.resolver
            for rtype in ("A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"):
                try:
                    ans = dns.resolver.resolve(name, rtype, lifetime=4)
                    for rr in ans:
                        records.append(DnsRecord(rtype=rtype, value=rr.to_text()))
                except Exception:
                    pass
        except ImportError:
            # socket fallback A only
            try:
                for info in socket.getaddrinfo(name, None):
                    records.append(DnsRecord(rtype="A/AAAA", value=info[4][0]))
            except Exception as exc:
                records.append(DnsRecord(rtype="error", value=str(exc)))
        return records

    def try_axfr(self, zone: str, nameserver: str, timeout: float = 5.0) -> Tuple[bool, str]:
        """Attempt zone transfer – real result only (usually refused)."""
        try:
            import dns.query
            import dns.zone
            import dns.resolver
        except ImportError:
            return False, "dnspython required for AXFR (installed with suite requirements)"
        try:
            z = dns.zone.from_xfr(dns.query.xfr(nameserver, zone, lifetime=timeout))
            names = list(z.nodes.keys())[:50]
            return True, f"AXFR succeeded: {len(list(z.nodes.keys()))} names (showing up to 50): " + ", ".join(str(n) for n in names)
        except Exception as exc:
            return False, f"AXFR failed/refused: {exc}"


class BannerGrabber:
    def grab(self, host: str, port: int, timeout: float = 3.0) -> BannerResult:
        r = BannerResult(host=host, port=port)
        try:
            sock = socket.create_connection((host, port), timeout=timeout)
            r.open = True
            sock.settimeout(2.0)
            try:
                if port in (80, 8080, 8000, 8888):
                    sock.sendall(f"HEAD / HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
                elif port in (443, 8443):
                    ctx = ssl.create_default_context()
                    ssock = ctx.wrap_socket(sock, server_hostname=host)
                    ssock.sendall(f"HEAD / HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
                    data = ssock.recv(512)
                    r.banner = data.decode("utf-8", errors="replace").strip()[:200]
                    ssock.close()
                    return r
                data = sock.recv(512)
                if data:
                    r.banner = data.decode("utf-8", errors="replace").strip()[:200]
            except Exception:
                pass
            sock.close()
        except OSError as exc:
            r.error = str(exc)
        return r

    def grab_many(self, host: str, ports: List[int], max_workers: int = 32) -> List[BannerResult]:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
            return list(ex.map(lambda p: self.grab(host, p), ports))
