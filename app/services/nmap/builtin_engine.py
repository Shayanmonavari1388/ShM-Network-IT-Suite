"""TCP connect scanner + a few UDP probes. No raw SYN unless you use syn_scan."""

from __future__ import annotations

import concurrent.futures
import ipaddress
import re
import socket
import struct
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from app.core.logging import get_logger

logger = get_logger(__name__)

# common TCP ports
TOP_PORTS = [
    21, 22, 23, 25, 53, 80, 110, 111, 135, 139, 143, 443, 445, 993, 995,
    1433, 1521, 1723, 3306, 3389, 5432, 5900, 5985, 6379, 8080, 8443, 27017,
    20, 26, 37, 49, 81, 88, 119, 123, 161, 162, 179, 199, 389, 427, 465, 514,
    548, 554, 587, 631, 636, 873, 902, 989, 990, 992, 1025, 1080, 1194, 1434,
    1701, 1812, 2049, 2082, 2083, 2086, 2087, 2095, 2096, 2222, 3000, 3128,
    3268, 3269, 3690, 4443, 5000, 5222, 5269, 5357, 5431, 5666, 5800, 5901,
    6000, 6001, 6443, 6667, 7001, 8000, 8008, 8009, 8081, 8088, 8888, 9090,
    9100, 9200, 9418, 10000, 11211, 27018, 50000,
]

SERVICE_MAP = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 80: "http",
    110: "pop3", 111: "rpcbind", 135: "msrpc", 139: "netbios-ssn", 143: "imap",
    161: "snmp", 389: "ldap", 443: "https", 445: "microsoft-ds", 465: "smtps",
    587: "submission", 993: "imaps", 995: "pop3s", 1433: "ms-sql-s", 1521: "oracle",
    3306: "mysql", 3389: "ms-wbt-server", 5432: "postgresql", 5900: "vnc",
    6379: "redis", 8080: "http-proxy", 8443: "https-alt", 27017: "mongod",
}


@dataclass
class PortResult:
    port: int
    proto: str = "tcp"
    state: str = "closed"  # open | closed | filtered | open|filtered
    service: str = ""
    product: str = ""
    banner: str = ""
    reason: str = ""


@dataclass
class HostResult:
    ip: str
    status: str = "down"  # up | down
    hostname: str = ""
    mac: str = ""
    os_guess: str = ""
    ttl: Optional[int] = None
    ports: List[PortResult] = field(default_factory=list)
    latency_ms: Optional[float] = None


@dataclass
class ScanReport:
    engine: str = "builtin-nmap"
    command_line: str = ""
    hosts: List[HostResult] = field(default_factory=list)
    elapsed_sec: float = 0.0
    error: str = ""
    success: bool = True


def parse_ports(spec: str) -> List[int]:
    if not spec or spec.strip() in ("-", "common", "top"):
        return list(TOP_PORTS)
    out: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            if a.isdigit() and b.isdigit():
                lo, hi = int(a), int(b)
                if lo > hi:
                    lo, hi = hi, lo
                out.extend(range(max(1, lo), min(65535, hi) + 1))
        elif part.isdigit():
            out.append(int(part))
    # de-dupe preserve order
    seen = set()
    uniq = []
    for p in out:
        if 1 <= p <= 65535 and p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq[:2000]  # safety cap


class BuiltinNmapEngine:
    def scan(
        self,
        target: str,
        ports: str = "top",
        mode: str = "connect",  # connect | ping | version | udp_common
        max_workers: int = 64,
        timeout: float = 0.8,
        progress: Optional[Callable[[float, str], None]] = None,
    ) -> ScanReport:
        t0 = time.perf_counter()
        report = ScanReport(command_line=f"builtin -mode {mode} -p {ports} {target}")
        hosts_ips = self._expand_targets(target)
        if not hosts_ips:
            report.success = False
            report.error = "No valid targets"
            return report

        port_list = parse_ports(ports) if mode != "ping" else []
        total = max(1, len(hosts_ips) * max(1, len(port_list)))
        done = 0

        for ip in hosts_ips:
            hr = HostResult(ip=ip)
            # discovery
            up, lat, ttl = self._probe_host(ip, timeout=max(timeout, 1.0))
            hr.latency_ms = lat
            hr.ttl = ttl
            if up:
                hr.status = "up"
                hr.os_guess = self._os_from_ttl(ttl)
            try:
                hr.hostname = socket.getfqdn(ip)
                if hr.hostname == ip:
                    hr.hostname = ""
            except Exception:
                pass

            if mode == "ping":
                report.hosts.append(hr)
                done += 1
                if progress:
                    progress(done / len(hosts_ips), ip)
                continue

            if mode in ("connect", "version") and (up or True):
                # still scan ports even if ping blocked (common)
                results = self._tcp_scan(ip, port_list, timeout, max_workers, grab=(mode == "version"))
                hr.ports = [p for p in results if p.state == "open"]
                if hr.ports:
                    hr.status = "up"
                report.hosts.append(hr)
                done += len(port_list)
                if progress:
                    progress(min(1.0, done / total), ip)

            if mode == "udp_common":
                hr.ports = self._udp_common(ip, timeout)
                if any(p.state.startswith("open") for p in hr.ports):
                    hr.status = "up"
                report.hosts.append(hr)

        report.elapsed_sec = round(time.perf_counter() - t0, 2)
        report.success = True
        return report

    def _expand_targets(self, target: str) -> List[str]:
        target = target.strip()
        out: List[str] = []
        for part in re.split(r"[\s,;]+", target):
            if not part:
                continue
            try:
                if "/" in part:
                    net = ipaddress.ip_network(part, strict=False)
                    hosts = list(net.hosts())
                    out.extend(str(h) for h in hosts[:512])
                else:
                    out.append(str(ipaddress.ip_address(part)))
            except ValueError:
                # hostname
                try:
                    infos = socket.getaddrinfo(part, None, socket.AF_INET)
                    if infos:
                        out.append(infos[0][4][0])
                    else:
                        out.append(part)
                except Exception:
                    out.append(part)
        return out

    def _probe_host(self, ip: str, timeout: float = 1.0) -> Tuple[bool, Optional[float], Optional[int]]:
        try:
            from app.services.network.diagnostics import DiagnosticsService
            pr = DiagnosticsService().ping(ip, count=1, timeout=timeout)
            if isinstance(pr, dict):
                loss = pr.get("packet_loss", 100)
                rtt = pr.get("rtt_avg")
                ttl = pr.get("ttl")
                return loss < 100, rtt, ttl
            loss = getattr(pr, "packet_loss", 100)
            return loss < 100, getattr(pr, "rtt_avg", None), getattr(pr, "ttl", None)
        except Exception:
            # TCP fallback to 80/443
            for p in (80, 443, 22):
                try:
                    t0 = time.perf_counter()
                    with socket.create_connection((ip, p), timeout=timeout):
                        return True, (time.perf_counter() - t0) * 1000, None
                except OSError:
                    continue
            return False, None, None

    def _os_from_ttl(self, ttl: Optional[int]) -> str:
        if ttl is None:
            return ""
        # common initial TTL heuristics (coarse, real TTL from OS)
        if ttl <= 64:
            return f"Linux/Unix-like (ttl={ttl})"
        if ttl <= 128:
            return f"Windows-like (ttl={ttl})"
        return f"Network device/other (ttl={ttl})"

    def _tcp_scan(
        self, ip: str, ports: List[int], timeout: float, workers: int, grab: bool
    ) -> List[PortResult]:
        out: List[PortResult] = []

        def one(port: int) -> PortResult:
            pr = PortResult(port=port, proto="tcp", service=SERVICE_MAP.get(port, ""))
            try:
                sock = socket.create_connection((ip, port), timeout=timeout)
                pr.state = "open"
                pr.reason = "syn-ack"
                if grab:
                    sock.settimeout(1.2)
                    try:
                        if port in (80, 8080, 8000, 8888):
                            sock.sendall(f"HEAD / HTTP/1.0\r\nHost: {ip}\r\n\r\n".encode())
                        data = sock.recv(256)
                        if data:
                            text = data.decode("utf-8", errors="replace").strip().splitlines()[0][:120]
                            pr.banner = text
                            pr.product = text[:60]
                    except Exception:
                        pass
                sock.close()
            except socket.timeout:
                pr.state = "filtered"
                pr.reason = "timeout"
            except ConnectionRefusedError:
                pr.state = "closed"
                pr.reason = "reset"
            except OSError as exc:
                pr.state = "filtered"
                pr.reason = str(exc)[:40]
            return pr

        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for r in ex.map(one, ports):
                out.append(r)
        return out

    def _udp_common(self, ip: str, timeout: float) -> List[PortResult]:
        probes = [
            (53, "dns", self._udp_dns),
            (161, "snmp", self._udp_snmp),
            (123, "ntp", self._udp_ntp),
        ]
        results = []
        for port, svc, fn in probes:
            pr = PortResult(port=port, proto="udp", service=svc)
            try:
                ok, detail = fn(ip, port, timeout)
                if ok:
                    pr.state = "open"
                    pr.banner = detail
                    pr.reason = "udp-response"
                else:
                    pr.state = "open|filtered"
                    pr.reason = detail[:40]
            except Exception as exc:
                pr.state = "open|filtered"
                pr.reason = str(exc)[:40]
            results.append(pr)
        return results

    def _udp_dns(self, ip: str, port: int, timeout: float) -> Tuple[bool, str]:
        # minimal DNS query for .
        txn = b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x00\x01"
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.sendto(txn, (ip, port))
        try:
            data, _ = sock.recvfrom(512)
            sock.close()
            return True, f"dns_resp_len={len(data)}"
        except socket.timeout:
            sock.close()
            return False, "no-response"

    def _udp_snmp(self, ip: str, port: int, timeout: float) -> Tuple[bool, str]:
        from app.services.network.snmp_tool import SnmpTool
        r = SnmpTool().get_sys(ip, "public", timeout=timeout)
        if r.success:
            return True, (r.values[0][:80] if r.values else "snmp-ok")
        return False, r.error or "no-response"

    def _udp_ntp(self, ip: str, port: int, timeout: float) -> Tuple[bool, str]:
        # NTP client mode 3
        msg = b"\x1b" + 47 * b"\0"
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.sendto(msg, (ip, port))
        try:
            data, _ = sock.recvfrom(128)
            sock.close()
            return True, f"ntp_resp_len={len(data)}"
        except socket.timeout:
            sock.close()
            return False, "no-response"

    def to_text(self, report: ScanReport) -> str:
        lines = [
            f"# {report.engine}",
            f"# {report.command_line}",
            f"# elapsed={report.elapsed_sec}s",
            "",
        ]
        for h in report.hosts:
            lines.append(f"Nmap scan report for {h.hostname + ' ' if h.hostname else ''}({h.ip})")
            lines.append(f"Host is {h.status}" + (f" ({h.latency_ms:.1f}ms)" if h.latency_ms else ""))
            if h.os_guess:
                lines.append(f"OS guess: {h.os_guess}")
            open_ports = [p for p in h.ports if p.state == "open" or p.state.startswith("open")]
            if open_ports:
                lines.append(f"{'PORT':9} {'STATE':14} SERVICE  VERSION")
                for p in open_ports:
                    lines.append(
                        f"{p.port}/{p.proto:3}  {p.state:14} {p.service:8} {p.product or p.banner}"
                    )
            else:
                lines.append("All scanned ports are closed or filtered (or host down)")
            lines.append("")
        return "\n".join(lines)
