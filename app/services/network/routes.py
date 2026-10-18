"""Routing table & hosts file – real OS data only."""

from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


def _cf() -> int:
    return subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0


@dataclass
class RouteEntry:
    destination: str = ""
    gateway: str = ""
    mask: str = ""
    interface: str = ""
    metric: str = ""
    raw: str = ""


class RouteService:
    def list_routes(self) -> List[RouteEntry]:
        system = platform.system().lower()
        if system == "windows":
            return self._windows()
        return self._linux()

    def _windows(self) -> List[RouteEntry]:
        entries: List[RouteEntry] = []
        try:
            out = subprocess.check_output(
                ["route", "print", "-4"],
                text=True,
                timeout=15,
                encoding="utf-8",
                errors="replace",
                creationflags=_cf(),
            )
        except Exception as exc:
            logger.warning("route print failed: %s", exc)
            return entries

        in_table = False
        for line in out.splitlines():
            s = line.strip()
            if not s:
                continue
            if "Network Destination" in line or "Destination" in line and "Gateway" in line:
                in_table = True
                continue
            if in_table:
                if s.startswith("=") or s.lower().startswith("ipv6") or s.lower().startswith("persistent"):
                    if entries:
                        break
                    continue
                parts = s.split()
                if len(parts) >= 5 and parts[0][0].isdigit():
                    entries.append(
                        RouteEntry(
                            destination=parts[0],
                            mask=parts[1],
                            gateway=parts[2],
                            interface=parts[3],
                            metric=parts[4] if len(parts) > 4 else "",
                            raw=s,
                        )
                    )
        return entries

    def _linux(self) -> List[RouteEntry]:
        entries: List[RouteEntry] = []
        try:
            out = subprocess.check_output(
                ["ip", "-4", "route", "show"],
                text=True,
                timeout=10,
            )
            for line in out.splitlines():
                parts = line.split()
                if not parts:
                    continue
                dest = parts[0]
                gw = ""
                dev = ""
                if "via" in parts:
                    gw = parts[parts.index("via") + 1]
                if "dev" in parts:
                    dev = parts[parts.index("dev") + 1]
                entries.append(RouteEntry(destination=dest, gateway=gw, interface=dev, raw=line.strip()))
        except Exception as exc:
            logger.warning("ip route failed: %s", exc)
        return entries


class HostsFileService:
    def path(self) -> Path:
        if platform.system().lower() == "windows":
            return Path(r"C:\Windows\System32\drivers\etc\hosts")
        return Path("/etc/hosts")

    def read_entries(self) -> List[str]:
        """Return non-comment host lines as-is (real file contents)."""
        p = self.path()
        if not p.exists():
            return []
        lines: List[str] = []
        try:
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                lines.append(s)
        except Exception as exc:
            logger.warning("hosts read failed: %s", exc)
        return lines
