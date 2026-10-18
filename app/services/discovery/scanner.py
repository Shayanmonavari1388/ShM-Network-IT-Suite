"""Host discovery: Ping Sweep + ARP table + optional reverse DNS."""

from __future__ import annotations

import concurrent.futures
import ipaddress
import platform
import re
import socket
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from app.core.logging import get_logger
from app.platform import get_platform_adapter
from app.services.oui import OuiLookup

logger = get_logger(__name__)


@dataclass
class DiscoveredHost:
    ip: str
    mac: Optional[str] = None
    hostname: Optional[str] = None
    latency_ms: Optional[float] = None
    status: str = "unknown"  # online / offline
    source: str = ""  # ping / arp / both
    vendor: Optional[str] = None  # filled later if OUI available


def _enrich_vendor(hosts: List[DiscoveredHost]) -> List[DiscoveredHost]:
    oui = OuiLookup()
    for h in hosts:
        if h.mac and not h.vendor:
            h.vendor = oui.lookup(h.mac) or None
    return hosts


class DiscoveryService:
    """
    Real discovery using:
      - ICMP ping (platform adapter)
      - Local ARP table
      - Optional reverse DNS
    Rate-limited parallel ping sweep.
    """

    def __init__(self) -> None:
        self._adapter = get_platform_adapter()

    # ARP
    def get_arp_table(self) -> List[DiscoveredHost]:
        # returns real ARP; vendor via OUI table (empty if unknown)
        hosts: List[DiscoveredHost] = []
        system = platform.system().lower()
        try:
            if system == "windows":
                out = subprocess.check_output(
                    ["arp", "-a"],
                    text=True,
                    timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                #  192.168.1.1           00-11-22-33-44-55     dynamic
                for line in out.splitlines():
                    m = re.search(
                        r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}[-:][0-9a-fA-F]{2}[-:][0-9a-fA-F]{2}[-:][0-9a-fA-F]{2}[-:][0-9a-fA-F]{2}[-:][0-9a-fA-F]{2})\s+(\w+)",
                        line,
                    )
                    if m:
                        mac = m.group(2).replace("-", ":").lower()
                        hosts.append(
                            DiscoveredHost(
                                ip=m.group(1),
                                mac=mac,
                                status="online",
                                source="arp",
                            )
                        )
            else:
                out = subprocess.check_output(["ip", "neigh", "show"], text=True, timeout=10)
                # 192.168.1.1 dev eth0 lladdr aa:bb:cc:dd:ee:ff REACHABLE
                for line in out.splitlines():
                    m = re.search(
                        r"([0-9a-fA-F:.]+)\s+.*lladdr\s+([0-9a-fA-F:]{11,17})\s+(\w+)",
                        line,
                    )
                    if m:
                        hosts.append(
                            DiscoveredHost(
                                ip=m.group(1),
                                mac=m.group(2).lower(),
                                status="online" if m.group(3).upper() in ("REACHABLE", "STALE", "DELAY") else "unknown",
                                source="arp",
                            )
                        )
        except Exception as exc:
            logger.warning("ARP table read failed: %s", exc)
        return _enrich_vendor(hosts)

    def check_host(self, ip: str, timeout: float = 1.5) -> DiscoveredHost:
        result = self._adapter.ping(ip, count=1, timeout=timeout)
        host = DiscoveredHost(ip=ip, source="ping")
        if result.get("success") or result.get("packets_received", 0) > 0:
            host.status = "online"
            host.latency_ms = result.get("rtt_avg") or result.get("rtt_min")
        else:
            host.status = "offline"
        return host

    def ping_sweep(
        self,
        cidr: str,
        timeout: float = 1.0,
        max_workers: int = 64,
        progress_cb: Optional[Callable[[float, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> List[DiscoveredHost]:
        """
        Sweep an IPv4 CIDR range with parallel pings.
        Returns only online hosts.
        """
        try:
            net = ipaddress.IPv4Network(cidr, strict=False)
        except Exception as exc:
            raise ValueError(f"Invalid CIDR: {cidr}") from exc

        targets = [str(h) for h in net.hosts()]
        # safety limit
        if len(targets) > 1024:
            targets = targets[:1024]
            logger.warning("Sweep limited to first 1024 hosts of %s", cidr)

        total = len(targets)
        online: List[DiscoveredHost] = []
        done = 0

        def _ping_one(ip: str) -> Optional[DiscoveredHost]:
            if cancel_check and cancel_check():
                return None
            h = self.check_host(ip, timeout=timeout)
            return h if h.status == "online" else None

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_ping_one, ip): ip for ip in targets}
            for fut in concurrent.futures.as_completed(futures):
                done += 1
                if progress_cb:
                    progress_cb(done / total, futures[fut])
                if cancel_check and cancel_check():
                    break
                try:
                    host = fut.result()
                    if host:
                        online.append(host)
                except Exception:
                    pass

        # enrich with ARP
        arp_map = {h.ip: h.mac for h in self.get_arp_table() if h.mac}
        for h in online:
            if h.ip in arp_map:
                h.mac = arp_map[h.ip]
                h.source = "ping+arp"

        # optional reverse DNS (fast fail)
        for h in online:
            try:
                name = socket.gethostbyaddr(h.ip)[0]
                h.hostname = name
            except Exception:
                pass

        online.sort(key=lambda x: tuple(int(p) for p in x.ip.split(".")))
        return online

    def discover_local(self) -> List[DiscoveredHost]:
        """Combine ARP table + quick gateway/DNS check."""
        hosts = self.get_arp_table()
        seen = {h.ip for h in hosts}

        # ensure gateway is present
        gw = self._adapter.get_default_gateway()
        if gw and gw not in seen:
            h = self.check_host(gw)
            hosts.append(h)
            seen.add(gw)

        hosts.sort(key=lambda x: x.ip)
        return _enrich_vendor(hosts)
