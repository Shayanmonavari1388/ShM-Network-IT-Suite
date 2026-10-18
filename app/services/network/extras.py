"""Extra network tools – public IP, DNS cache, ARP – real OS/network only."""

from __future__ import annotations

import platform
import re
import socket
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


def _cf() -> int:
    return subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0


@dataclass
class PublicIPResult:
    ip: str = ""
    success: bool = False
    latency_ms: float = 0.0
    source: str = ""
    error: str = ""


class PublicIPService:
    """Query public IP via HTTPS. Never invents an address."""

    ENDPOINTS = (
        ("https://api.ipify.org", "ipify"),
        ("https://ifconfig.me/ip", "ifconfig.me"),
        ("https://icanhazip.com", "icanhazip"),
    )

    def lookup(self, timeout: float = 5.0) -> PublicIPResult:
        last_err = ""
        for url, name in self.ENDPOINTS:
            try:
                t0 = time.perf_counter()
                req = urllib.request.Request(url, headers={"User-Agent": "ShM-Suite/1.6"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = resp.read().decode("utf-8", errors="replace").strip()
                ms = (time.perf_counter() - t0) * 1000
                # validate IPv4/IPv6-ish
                if not body or " " in body or len(body) > 45:
                    last_err = f"bad response from {name}"
                    continue
                return PublicIPResult(ip=body, success=True, latency_ms=round(ms, 1), source=name)
            except Exception as exc:
                last_err = str(exc)
                logger.debug("public IP %s failed: %s", name, exc)
        return PublicIPResult(error=last_err or "all endpoints failed")


@dataclass
class ArpEntry:
    ip: str = ""
    mac: str = ""
    type: str = ""
    vendor: str = ""


class ArpService:
    def list_entries(self) -> List[ArpEntry]:
        system = platform.system().lower()
        if system == "windows":
            return self._windows()
        return self._linux()

    def _windows(self) -> List[ArpEntry]:
        out_list: List[ArpEntry] = []
        try:
            out = subprocess.check_output(
                ["arp", "-a"], text=True, timeout=15, encoding="utf-8", errors="replace",
                creationflags=_cf(),
            )
        except Exception as exc:
            logger.warning("arp -a failed: %s", exc)
            return out_list
        #  192.168.1.1           00-11-22-33-44-55     dynamic
        pat = re.compile(
            r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F\-]{17}|[0-9a-fA-F:]{17})\s+(\w+)",
            re.I,
        )
        from app.services.oui import OuiLookup
        oui = OuiLookup()
        for m in pat.finditer(out):
            mac = m.group(2).replace("-", ":").upper()
            out_list.append(
                ArpEntry(ip=m.group(1), mac=mac, type=m.group(3), vendor=oui.lookup(mac))
            )
        return out_list

    def _linux(self) -> List[ArpEntry]:
        out_list: List[ArpEntry] = []
        try:
            out = subprocess.check_output(["ip", "neigh"], text=True, timeout=10)
        except Exception:
            try:
                out = subprocess.check_output(["arp", "-an"], text=True, timeout=10)
            except Exception as exc:
                logger.warning("arp failed: %s", exc)
                return out_list
        from app.services.oui import OuiLookup
        oui = OuiLookup()
        for line in out.splitlines():
            ips = re.findall(r"(\d+\.\d+\.\d+\.\d+)", line)
            macs = re.findall(r"([0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5})", line)
            if ips and macs:
                mac = macs[0].upper()
                out_list.append(ArpEntry(ip=ips[0], mac=mac, type="neigh", vendor=oui.lookup(mac)))
        return out_list


class DnsCacheService:
    """Windows: ipconfig /displaydns – real output. Linux: empty + note."""

    def dump(self, max_lines: int = 200) -> str:
        if platform.system().lower() != "windows":
            return "(DNS client cache dump is Windows-only via ipconfig /displaydns)"
        try:
            out = subprocess.check_output(
                ["ipconfig", "/displaydns"],
                text=True, timeout=30, encoding="utf-8", errors="replace",
                creationflags=_cf(),
            )
            lines = out.splitlines()
            if len(lines) > max_lines:
                return "\n".join(lines[:max_lines]) + f"\n… ({len(lines) - max_lines} more lines)"
            return out
        except Exception as exc:
            return f"Error: {exc}"

    def flush(self) -> str:
        if platform.system().lower() != "windows":
            return "Flush DNS is Windows-only (ipconfig /flushdns)."
        try:
            out = subprocess.check_output(
                ["ipconfig", "/flushdns"],
                text=True, timeout=15, encoding="utf-8", errors="replace",
                creationflags=_cf(),
            )
            return out.strip() or "DNS cache flushed."
        except Exception as exc:
            return f"Error: {exc}"


def local_hostname_resolve() -> List[str]:
    """Real local hostname + resolved addresses."""
    names = []
    try:
        names.append(socket.gethostname())
        names.append(socket.getfqdn())
    except Exception:
        pass
    return [n for n in names if n]
