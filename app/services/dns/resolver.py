"""DNS via dnspython, socket fallback."""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)

RECORD_TYPES = ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA", "PTR", "SRV", "CAA"]

try:
    import dns.resolver
    import dns.reversename
    import dns.query
    import dns.zone

    HAS_DNSPYTHON = True
except ImportError:
    HAS_DNSPYTHON = False


@dataclass
class DNSResult:
    name: str = ""
    record_type: str = "A"
    answers: List[str] = field(default_factory=list)
    server: str = ""
    latency_ms: Optional[float] = None
    error: str = ""
    success: bool = False


class DNSService:
    def lookup(self, name: str, rtype: str = "A", server: Optional[str] = None, timeout: float = 5.0) -> DNSResult:
        name = (name or "").strip()
        rtype = (rtype or "A").upper()
        out = DNSResult(name=name, record_type=rtype, server=server or "")
        if not name:
            out.error = "empty name"
            return out

        t0 = time.perf_counter()
        if rtype == "PTR":
            return self.reverse(name, server, timeout)

        if HAS_DNSPYTHON:
            try:
                res = dns.resolver.Resolver(configure=True)
                res.lifetime = timeout
                if server:
                    res.nameservers = [server]
                ans = res.resolve(name, rtype)
                out.success = True
                out.server = server or (res.nameservers[0] if res.nameservers else "")
                out.answers = [rr.to_text() for rr in ans]
            except Exception as exc:
                out.error = str(exc)
            out.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            return out

        try:
            if rtype in ("A", "AAAA"):
                fam = socket.AF_INET6 if rtype == "AAAA" else socket.AF_INET
                infos = socket.getaddrinfo(name, None, fam)
                seen = set()
                for info in infos:
                    ip = info[4][0]
                    if ip not in seen:
                        seen.add(ip)
                        out.answers.append(ip)
                out.success = bool(out.answers)
                if not out.success:
                    out.error = "no addresses"
            else:
                out.error = f"{rtype} needs dnspython"
        except Exception as exc:
            out.error = str(exc)
        out.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return out

    def reverse(self, ip: str, server: Optional[str] = None, timeout: float = 5.0) -> DNSResult:
        ip = (ip or "").strip()
        out = DNSResult(name=ip, record_type="PTR", server=server or "")
        t0 = time.perf_counter()
        if not ip:
            out.error = "empty"
            return out
        if HAS_DNSPYTHON:
            try:
                rev = dns.reversename.from_address(ip)
                res = dns.resolver.Resolver(configure=True)
                res.lifetime = timeout
                if server:
                    res.nameservers = [server]
                ans = res.resolve(rev, "PTR")
                out.success = True
                out.answers = [rr.to_text() for rr in ans]
                out.server = server or (res.nameservers[0] if res.nameservers else "")
            except Exception as exc:
                out.error = str(exc)
            out.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            return out
        try:
            host, _, _ = socket.gethostbyaddr(ip)
            out.success = True
            out.answers = [host]
        except Exception as e:
            out.error = str(e)
        out.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return out

    def compare_servers(self, name: str, rtype: str, servers: List[str]) -> List[DNSResult]:
        return [self.lookup(name, rtype, server=s) for s in servers]

    def axfr(self, zone: str, nameserver: str, timeout: float = 10.0) -> DNSResult:
        out = DNSResult(name=zone, record_type="AXFR", server=nameserver)
        if not HAS_DNSPYTHON:
            out.error = "dnspython required"
            return out
        t0 = time.perf_counter()
        try:
            z = dns.zone.from_xfr(dns.query.xfr(nameserver, zone, lifetime=timeout))
            out.success = True
            for n, node in list(z.nodes.items())[:200]:
                out.answers.append(f"{n} {node.to_text(n)}")
        except Exception as exc:
            out.error = str(exc)
        out.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return out
