"""Linux platform adapter."""

from __future__ import annotations

import platform
import re
import subprocess
from typing import List, Optional

import psutil

from .base import InterfaceInfo, PlatformAdapter, SystemInfo
from app.core.logging import get_logger

logger = get_logger(__name__)


class LinuxAdapter(PlatformAdapter):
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
                    if addr.family.name == "AF_PACKET" or getattr(addr.family, "name", "") == "AF_LINK":
                        info.mac = addr.address
                    elif addr.family.name == "AF_INET":
                        info.ipv4.append(addr.address)
                    elif addr.family.name == "AF_INET6":
                        info.ipv6.append(addr.address)

                if name == "lo":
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
            os_version=uname.release,
            architecture=uname.machine,
            cpu_count=psutil.cpu_count() or 0,
            boot_time=psutil.boot_time(),
        )

    def get_default_gateway(self) -> Optional[str]:
        try:
            out = subprocess.check_output(["ip", "route", "show", "default"], text=True, timeout=5)
            m = re.search(r"default via ([0-9a-fA-F:.]+)", out)
            if m:
                return m.group(1)
        except Exception as exc:
            logger.debug("Gateway detection failed: %s", exc)
        return None

    def get_dns_servers(self) -> List[str]:
        servers: List[str] = []
        try:
            with open("/etc/resolv.conf", "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip().startswith("nameserver"):
                        parts = line.split()
                        if len(parts) >= 2:
                            servers.append(parts[1])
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
            cmd = ["ping", "-c", str(count), "-W", str(int(timeout)), target]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout * count + 5)
            result["raw"] = proc.stdout + proc.stderr
            loss_m = re.search(r"(\d+)% packet loss", proc.stdout)
            if loss_m:
                result["packet_loss"] = float(loss_m.group(1))
            recv_m = re.search(r"(\d+) received", proc.stdout)
            if recv_m:
                result["packets_received"] = int(recv_m.group(1))
            rtt_m = re.search(r"rtt min/avg/max/[^=]+=\s*([\d.]+)/([\d.]+)/([\d.]+)", proc.stdout)
            if rtt_m:
                result["rtt_min"] = float(rtt_m.group(1))
                result["rtt_avg"] = float(rtt_m.group(2))
                result["rtt_max"] = float(rtt_m.group(3))
            result["success"] = result["packets_received"] > 0
        except Exception as exc:
            result["raw"] = str(exc)
            logger.debug("Ping failed: %s", exc)
        return result

    def traceroute(self, target: str, max_hops: int = 30, timeout: float = 3.0) -> dict:
        result = {"success": False, "target": target, "hops": [], "raw": ""}
        try:
            # Prefer traceroute, fallback to tracepath
            cmd = ["traceroute", "-m", str(max_hops), "-w", str(int(timeout)), target]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout * max_hops + 10)
            except FileNotFoundError:
                cmd = ["tracepath", "-m", str(max_hops), target]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout * max_hops + 10)

            result["raw"] = proc.stdout + proc.stderr
            hops = []
            for line in proc.stdout.splitlines():
                m = re.match(r"^\s*(\d+)\s+(.*)$", line)
                if m:
                    hops.append({"hop": int(m.group(1)), "detail": m.group(2).strip()})
            result["hops"] = hops
            result["success"] = len(hops) > 0
        except Exception as exc:
            result["raw"] = str(exc)
            logger.debug("Traceroute failed: %s", exc)
        return result
