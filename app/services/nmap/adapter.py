"""Network scanner – uses system nmap if present, otherwise built-in Python scanner."""

from __future__ import annotations

import concurrent.futures
import ipaddress
import re
import shutil
import socket
import subprocess
from dataclasses import dataclass, field
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)

COMMON_PORTS = [
    21, 22, 23, 25, 53, 80, 110, 111, 135, 139, 143, 443, 445, 993, 995,
    1433, 1521, 3306, 3389, 5432, 5900, 5985, 6379, 8080, 8443, 27017,
]

SERVICE_GUESS = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 80: "http",
    110: "pop3", 135: "msrpc", 139: "netbios", 143: "imap", 443: "https",
    445: "smb", 993: "imaps", 995: "pop3s", 1433: "mssql", 3306: "mysql",
    3389: "rdp", 5432: "postgres", 5900: "vnc", 6379: "redis", 8080: "http-alt",
    8443: "https-alt", 27017: "mongodb",
}


@dataclass
class NmapHost:
    address: str = ""
    hostname: str = ""
    status: str = ""
    ports: List[str] = field(default_factory=list)


@dataclass
class NmapResult:
    success: bool = False
    command: str = ""
    raw: str = ""
    hosts: List[NmapHost] = field(default_factory=list)
    error: str = ""
    available: bool = True  # always true – built-in or external
    engine: str = ""  # "nmap" | "builtin"


class NmapAdapter:
    """
    Prefer system nmap when installed.
    Otherwise run built-in TCP connect scanner (authorized use only).
    """

    ALLOWED_PROFILES = {
        "ping_sweep": ["-sn"],
        "tcp_connect": ["-sT", "-T4", "--top-ports", "100"],
        "version_light": ["-sT", "-sV", "--version-intensity", "2", "--top-ports", "50"],
        "web_ports": ["-sT", "-T4", "-p", "80,443,8080,8443,8000,8888"],
        "smb_check": ["-sT", "-T4", "-p", "139,445"],
        "custom_ports": ["-sT", "-T4"],
    }

    def available(self) -> bool:
        return True  # built-in always works

    def has_external_nmap(self) -> bool:
        return shutil.which("nmap") is not None

    def version(self) -> str:
        path = shutil.which("nmap")
        if path:
            try:
                out = subprocess.check_output(
                    [path, "--version"], text=True, timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                return out.strip().splitlines()[0]
            except Exception as exc:
                return str(exc)
        return "Built-in TCP scanner (no external nmap required)"

    def run(
        self,
        target: str,
        profile: str = "tcp_connect",
        ports: str = "",
        timeout: float = 120.0,
    ) -> NmapResult:
        target = (target or "").strip()
        if not target:
            return NmapResult(success=False, error="Empty target", available=True)
        try:
            from app.security.permission import ScopeEngine
            ScopeEngine().check("nmap", target.split("/")[0])
        except Exception as scope_exc:
            # Only block on real scope violations
            from app.core.exceptions import AppError
            if isinstance(scope_exc, AppError):
                return NmapResult(success=False, error=str(scope_exc), available=True)

        if self.has_external_nmap():
            r = self._run_external(target, profile, ports, timeout)
            r.engine = "nmap"
            return r
        r = self._run_builtin(target, profile, ports, timeout)
        r.engine = "builtin"
        r.available = True
        return r

    def _run_external(self, target, profile, ports, timeout) -> NmapResult:
        result = NmapResult(available=True)
        flags = list(self.ALLOWED_PROFILES.get(profile, self.ALLOWED_PROFILES["tcp_connect"]))
        if profile == "custom_ports" and ports.strip():
            clean = re.sub(r"[^0-9,\-]", "", ports)
            if clean:
                flags.extend(["-p", clean])
        cmd = [shutil.which("nmap"), *flags, "-oG", "-", target]
        result.command = " ".join(cmd)
        try:
            out = subprocess.check_output(
                cmd, text=True, timeout=timeout, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            result.raw = out
            result.hosts = self._parse_greppable(out)
            result.success = True
        except subprocess.TimeoutExpired:
            result.error = f"nmap timed out after {timeout}s"
        except subprocess.CalledProcessError as exc:
            result.error = f"nmap exit {exc.returncode}"
            result.raw = (exc.output or "")[:5000]
        except Exception as exc:
            result.error = str(exc)
        return result

    def _parse_port_list(self, ports: str) -> List[int]:
        if not ports.strip():
            return list(COMMON_PORTS)
        out: List[int] = []
        for part in ports.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                try:
                    lo, hi = int(a), int(b)
                    out.extend(range(max(1, lo), min(65535, hi) + 1))
                except ValueError:
                    pass
            else:
                try:
                    out.append(int(part))
                except ValueError:
                    pass
        return out[:500] if out else list(COMMON_PORTS)

    def _tcp_check(self, ip: str, port: int, timeout: float = 0.8, grab_banner: bool = False) -> Optional[str]:
        """Real TCP connect. Banner only if grab_banner and server sends data."""
        try:
            sock = socket.create_connection((ip, port), timeout=timeout)
            sock.settimeout(0.8)
            banner = ""
            if grab_banner:
                try:
                    # some services send banner first (ssh, smtp, ftp)
                    data = sock.recv(256)
                    if data:
                        banner = data.decode("utf-8", errors="replace").strip().splitlines()[0][:80]
                except Exception:
                    # HTTP-style: send minimal request on 80/443/8080
                    if port in (80, 8080, 8000, 8888):
                        try:
                            sock.sendall(b"HEAD / HTTP/1.0\r\nHost: %b\r\n\r\n" % ip.encode())
                            data = sock.recv(256)
                            if data:
                                banner = data.decode("utf-8", errors="replace").strip().splitlines()[0][:80]
                        except Exception:
                            pass
            sock.close()
            svc = SERVICE_GUESS.get(port, "unknown")
            if banner:
                return f"{port}/open/tcp//{svc}//{banner}/"
            return f"{port}/open/tcp//{svc}///"
        except OSError:
            return None


    def _run_builtin(self, target: str, profile: str, ports: str, timeout: float) -> NmapResult:
        # Prefer full built-in engine
        try:
            from app.services.nmap.builtin_engine import BuiltinNmapEngine
            mode = "ping" if profile == "ping_sweep" else ("version" if profile == "version_light" else "connect")
            if profile == "udp_common":
                mode = "udp_common"
            if profile == "syn_stealth":
                return self._run_syn(target, ports, timeout)
            eng = BuiltinNmapEngine()
            rep = eng.scan(target, ports=ports or "top", mode=mode, timeout=min(1.2, timeout / 10 or 0.8))
            result = NmapResult(available=True, engine="builtin", success=rep.success, error=rep.error)
            result.command = rep.command_line
            result.raw = eng.to_text(rep)
            for h in rep.hosts:
                nh = NmapHost(address=h.ip, hostname=h.hostname, status=h.status)
                nh.ports = [
                    f"{p.port}/{p.proto}/{p.state}/{p.service}/{p.product or p.banner}"
                    for p in h.ports if p.state == "open" or p.state.startswith("open")
                ]
                result.hosts.append(nh)
            return result
        except Exception as exc:
            logger.warning("BuiltinNmapEngine failed: %s – fallback", exc)
            return self._run_builtin_legacy(target, profile, ports, timeout)

    def _run_syn(self, target: str, ports: str, timeout: float) -> NmapResult:
        from app.services.nmap.syn_scan import SynScanner
        from app.services.nmap.builtin_engine import parse_ports
        port_list = parse_ports(ports or "top")[:100]
        # single host for SYN
        host = target.split("/")[0].split(",")[0].strip()
        rep = SynScanner().scan(host, port_list, timeout=min(timeout / max(len(port_list),1), 2.0) or 1.0)
        result = NmapResult(available=True, engine=rep.engine or "syn", success=rep.success, error=rep.error)
        result.command = f"[SYN-STEALTH] {host} ports={len(port_list)} engine={rep.engine}"
        lines = [result.command, ""]
        nh = NmapHost(address=host, status="up" if any(p.state=="open" for p in rep.ports) else "unknown")
        for p in rep.ports:
            if p.state == "open":
                nh.ports.append(f"{p.port}/tcp/open//{p.reason}")
            lines.append(f"{p.port}/tcp\t{p.state}\t{p.reason}")
        result.hosts = [nh]
        result.raw = "\n".join(lines)
        if rep.error and not rep.ports:
            result.success = False
        return result

    def _run_builtin_legacy(
self, target: str, profile: str, ports: str, timeout: float) -> NmapResult:
        result = NmapResult(available=True, engine="builtin")
        result.command = f"[BUILT-IN-NOT-NMAP] profile={profile} target={target} ports={ports or 'common'}"
        lines = [f"# Built-in scanner (no external nmap)", f"# profile={profile} target={target}", ""]

        # Expand targets
        hosts_to_scan: List[str] = []
        try:
            if "/" in target:
                net = ipaddress.ip_network(target, strict=False)
                # limit large nets
                hosts_to_scan = [str(h) for h in list(net.hosts())[:256]]
            else:
                hosts_to_scan = [target]
        except ValueError:
            hosts_to_scan = [target]

        if profile == "ping_sweep":
            port_list = []
        elif profile == "web_ports":
            port_list = [80, 443, 8080, 8443, 8000, 8888]
        elif profile == "smb_check":
            port_list = [139, 445]
        else:
            port_list = self._parse_port_list(ports)

        from app.services.network.diagnostics import DiagnosticsService
        diag = DiagnosticsService()

        for ip in hosts_to_scan:
            host = NmapHost(address=ip, status="Down")
            # reachability
            try:
                pr = diag.ping(ip, count=1, timeout=1.0)
                loss = pr.get("packet_loss", 100) if isinstance(pr, dict) else 100
                if loss < 100:
                    host.status = "Up"
            except Exception:
                # still try ports for localhost etc.
                pass

            if profile == "ping_sweep":
                lines.append(f"Host: {ip} () Status: {host.status}")
                if host.status == "Up":
                    result.hosts.append(host)
                continue

            # TCP connect scan
            open_ports: List[str] = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
                grab = profile == "version_light"
                futs = {ex.submit(self._tcp_check, ip, p, 0.8, grab): p for p in port_list}
                for fut in concurrent.futures.as_completed(futs, timeout=max(timeout, 30)):
                    try:
                        r = fut.result()
                        if r:
                            open_ports.append(r)
                            host.status = "Up"
                    except Exception:
                        pass
            host.ports = sorted(open_ports, key=lambda s: int(s.split("/")[0]))
            if host.status == "Up" or host.ports:
                host.status = "Up"
                result.hosts.append(host)
                if host.ports:
                    lines.append(f"Host: {ip} () Ports: {', '.join(host.ports)}")
                else:
                    lines.append(f"Host: {ip} () Status: Up")
            else:
                lines.append(f"Host: {ip} () Status: Down")

        result.raw = "\n".join(lines)
        result.success = True
        return result

    def _parse_greppable(self, text: str) -> List[NmapHost]:
        hosts: List[NmapHost] = []
        for line in text.splitlines():
            if not line.startswith("Host:"):
                continue
            m = re.match(r"Host:\s+(\S+)\s+\(([^)]*)\)\s+Status:\s+(\S+)", line)
            if m:
                hosts.append(NmapHost(address=m.group(1), hostname=m.group(2), status=m.group(3)))
                continue
            m2 = re.match(r"Host:\s+(\S+)\s+\(([^)]*)\)\s+Ports:\s+(.*)", line)
            if m2:
                port_parts = [p.strip() for p in m2.group(3).split(",") if p.strip()]
                hosts.append(
                    NmapHost(address=m2.group(1), hostname=m2.group(2), status="Up", ports=port_parts)
                )
        return hosts
