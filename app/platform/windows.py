"""Windows platform adapter."""

from __future__ import annotations

import platform
import re
import subprocess
from typing import List, Optional

import psutil

from .base import InterfaceInfo, PlatformAdapter, SystemInfo
from app.core.logging import get_logger

logger = get_logger(__name__)


class WindowsAdapter(PlatformAdapter):
    def get_interfaces(self) -> List[InterfaceInfo]:
        result: List[InterfaceInfo] = []
        try:
            stats = psutil.net_if_stats()
            addrs = psutil.net_if_addrs()
            for name, addr_list in addrs.items():
                info = InterfaceInfo(name=name)
                st = stats.get(name)
                if st:
                    info.is_up = st.isup
                    info.status = "up" if st.isup else "down"
                    info.mtu = st.mtu
                    if st.speed and st.speed > 0:
                        info.speed = f"{st.speed} Mbps"

                for addr in addr_list:
                    if addr.family.name == "AF_LINK" or addr.family == psutil.AF_LINK:
                        info.mac = addr.address
                    elif addr.family.name == "AF_INET":
                        info.ipv4.append(addr.address)
                    elif addr.family.name == "AF_INET6":
                        # skip link-local for cleaner view optionally
                        info.ipv6.append(addr.address)

                if name.lower().startswith("lo") or "loopback" in name.lower():
                    info.is_loopback = True

                result.append(info)
        except Exception as exc:
            logger.exception("Failed to enumerate interfaces: %s", exc)
        return result

    def get_system_info(self) -> SystemInfo:
        uname = platform.uname()
        return SystemInfo(
            hostname=uname.node,
            os_name=uname.system,
            os_version=uname.version,
            architecture=uname.machine,
            cpu_count=psutil.cpu_count() or 0,
            boot_time=psutil.boot_time(),
        )

    def get_default_gateway(self) -> Optional[str]:
        try:
            # Use route print or netstat
            out = subprocess.check_output(
                ["route", "print", "0.0.0.0"],
                text=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            for line in out.splitlines():
                if "0.0.0.0" in line and "0.0.0.0" in line:
                    parts = line.split()
                    if len(parts) >= 3:
                        # typical: 0.0.0.0  0.0.0.0  gateway  interface  metric
                        for p in parts:
                            if re.match(r"^\d+\.\d+\.\d+\.\d+$", p) and p != "0.0.0.0":
                                return p
        except Exception as exc:
            logger.debug("Gateway detection failed: %s", exc)
        return None

    def get_dns_servers(self) -> List[str]:
        servers: List[str] = []
        try:
            out = subprocess.check_output(
                ["ipconfig", "/all"],
                text=True,
                timeout=8,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            for line in out.splitlines():
                if "DNS Servers" in line or "DNS server" in line.lower():
                    parts = line.split(":", 1)
                    if len(parts) == 2:
                        ip = parts[1].strip()
                        if ip and re.match(r"^[\d.:a-fA-F]+$", ip):
                            servers.append(ip)
                elif servers and re.match(r"^\s+[\d.:a-fA-F]+$", line):
                    servers.append(line.strip())
        except Exception as exc:
            logger.debug("DNS detection failed: %s", exc)
        return servers

    def ping(self, target: str, count: int = 4, timeout: float = 5.0) -> dict:
        result = {
            "success": False,
            "target": target,
            "packets_sent": count,
            "packets_received": 0,
            "packet_loss": 100.0,
            "rtt_min": None,
            "rtt_avg": None,
            "rtt_max": None,
            "raw": "",
        }
        try:
            cmd = ["ping", "-n", str(count), "-w", str(int(timeout * 1000)), target]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout * count + 5,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            result["raw"] = proc.stdout + proc.stderr
            # Parse
            loss_m = re.search(r"\((\d+)% loss\)", proc.stdout)
            if loss_m:
                result["packet_loss"] = float(loss_m.group(1))
            recv_m = re.search(r"Received = (\d+)", proc.stdout)
            if recv_m:
                result["packets_received"] = int(recv_m.group(1))
            rtt_m = re.search(r"Minimum = (\d+)ms, Maximum = (\d+)ms, Average = (\d+)ms", proc.stdout)
            if rtt_m:
                result["rtt_min"] = float(rtt_m.group(1))
                result["rtt_max"] = float(rtt_m.group(2))
                result["rtt_avg"] = float(rtt_m.group(3))
            result["success"] = result["packets_received"] > 0
        except Exception as exc:
            result["raw"] = str(exc)
            logger.debug("Ping failed: %s", exc)
        return result

    def traceroute(self, target: str, max_hops: int = 30, timeout: float = 3.0) -> dict:
        result = {"success": False, "target": target, "hops": [], "raw": ""}
        try:
            cmd = ["tracert", "-h", str(max_hops), "-w", str(int(timeout * 1000)), target]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout * max_hops + 10,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            result["raw"] = proc.stdout + proc.stderr
            hops = []
            for line in proc.stdout.splitlines():
                # typical:  1    <1 ms    <1 ms    <1 ms  192.168.1.1
                m = re.match(r"^\s*(\d+)\s+(.*)$", line)
                if m:
                    hops.append({"hop": int(m.group(1)), "detail": m.group(2).strip()})
            result["hops"] = hops
            result["success"] = len(hops) > 0
        except Exception as exc:
            result["raw"] = str(exc)
            logger.debug("Traceroute failed: %s", exc)
        return result
