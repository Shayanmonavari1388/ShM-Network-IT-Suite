"""Extended system information: disks, boot, users, env, startup."""

from __future__ import annotations

import os
import platform
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import psutil

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class DiskPartitionInfo:
    device: str
    mountpoint: str
    fstype: str
    total_gb: float = 0.0
    used_gb: float = 0.0
    free_gb: float = 0.0
    percent: float = 0.0


@dataclass
class StartupItem:
    name: str
    command: str = ""
    location: str = ""  # registry / folder path


class SystemInfoService:
    def get_disks(self) -> List[DiskPartitionInfo]:
        result: List[DiskPartitionInfo] = []
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                result.append(
                    DiskPartitionInfo(
                        device=part.device,
                        mountpoint=part.mountpoint,
                        fstype=part.fstype,
                        total_gb=round(usage.total / (1024**3), 2),
                        used_gb=round(usage.used / (1024**3), 2),
                        free_gb=round(usage.free / (1024**3), 2),
                        percent=usage.percent,
                    )
                )
            except (PermissionError, OSError):
                result.append(
                    DiskPartitionInfo(
                        device=part.device,
                        mountpoint=part.mountpoint,
                        fstype=part.fstype,
                    )
                )
        return result

    def get_boot_time(self) -> float:
        return psutil.boot_time()

    def get_users(self) -> List[str]:
        try:
            return sorted({u.name for u in psutil.users() if u.name})
        except Exception:
            return []

    def get_env_sample(self, limit: int = 40) -> Dict[str, str]:
        """Return a sample of environment variables (no secrets filtering beyond common names)."""
        sensitive = {"PASSWORD", "SECRET", "TOKEN", "API_KEY", "CREDENTIAL", "PRIVATE"}
        out: Dict[str, str] = {}
        for i, (k, v) in enumerate(sorted(os.environ.items())):
            if i >= limit:
                break
            if any(s in k.upper() for s in sensitive):
                out[k] = "***"
            else:
                out[k] = v[:120]
        return out

    def get_startup_items(self) -> List[StartupItem]:
        system = platform.system().lower()
        if system == "windows":
            return self._startup_windows()
        return self._startup_linux()

    def _startup_windows(self) -> List[StartupItem]:
        items: List[StartupItem] = []
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_StartupCommand | Select-Object Name, Command, Location | ConvertTo-Csv -NoTypeInformation",
            ]
            out = subprocess.check_output(
                cmd,
                text=True,
                timeout=20,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            import re
            lines = out.strip().splitlines()
            for line in lines[1:]:
                parts = re.findall(r'"([^"]*)"', line)
                if parts:
                    items.append(
                        StartupItem(
                            name=parts[0],
                            command=parts[1] if len(parts) > 1 else "",
                            location=parts[2] if len(parts) > 2 else "",
                        )
                    )
        except Exception as exc:
            logger.warning("Startup list failed: %s", exc)
        return items

    def _startup_linux(self) -> List[StartupItem]:
        items: List[StartupItem] = []
        # user autostart
        autostart = os.path.expanduser("~/.config/autostart")
        if os.path.isdir(autostart):
            for name in os.listdir(autostart):
                if name.endswith(".desktop"):
                    items.append(StartupItem(name=name, location=autostart))
        return items

    def get_summary(self) -> dict:
        mem = psutil.virtual_memory()
        return {
            "hostname": platform.node(),
            "os": f"{platform.system()} {platform.release()}",
            "arch": platform.machine(),
            "cpu_count": psutil.cpu_count(),
            "cpu_freq_mhz": (psutil.cpu_freq().current if psutil.cpu_freq() else None),
            "ram_total_gb": round(mem.total / (1024**3), 2),
            "ram_percent": mem.percent,
            "boot_time": psutil.boot_time(),
            "python": platform.python_version(),
        }
