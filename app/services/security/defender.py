"""Windows Defender / antivirus status (read-only)."""

from __future__ import annotations

import platform
import re
import subprocess
from dataclasses import dataclass
from typing import Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class DefenderStatus:
    product_name: str = ""
    enabled: Optional[bool] = None
    realtime_protection: Optional[bool] = None
    antivirus_enabled: Optional[bool] = None
    antispyware_enabled: Optional[bool] = None
    ioav_protection: Optional[bool] = None
    nri_enabled: Optional[bool] = None
    behavior_monitor: Optional[bool] = None
    last_quick_scan: str = ""
    last_full_scan: str = ""
    signature_version: str = ""
    signature_age_days: Optional[int] = None
    raw: str = ""
    available: bool = False


class DefenderService:
    def get_status(self) -> DefenderStatus:
        if platform.system().lower() != "windows":
            return DefenderStatus(
                product_name="N/A (non-Windows)",
                available=False,
                raw="Defender status is Windows-only",
            )
        return self._status_windows()

    def _status_windows(self) -> DefenderStatus:
        status = DefenderStatus(product_name="Windows Defender")
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-MpComputerStatus | Format-List *",
            ]
            out = subprocess.check_output(
                cmd,
                text=True,
                timeout=25,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            status.raw = out
            status.available = True
            data = {}
            for line in out.splitlines():
                if ":" in line:
                    k, _, v = line.partition(":")
                    data[k.strip().lower()] = v.strip()

            def _bool(key: str) -> Optional[bool]:
                val = data.get(key, "").lower()
                if val in ("true", "1", "yes"):
                    return True
                if val in ("false", "0", "no"):
                    return False
                return None

            status.realtime_protection = _bool("realtimeprotectionsenabled")
            status.antivirus_enabled = _bool("antivirusenabled")
            status.antispyware_enabled = _bool("antispywareenabled")
            status.ioav_protection = _bool("ioavprotectionenabled")
            status.nri_enabled = _bool("nrisenabled") or _bool("nisenabled")
            status.behavior_monitor = _bool("behaviormonitorenabled")
            status.enabled = status.realtime_protection or status.antivirus_enabled
            status.last_quick_scan = data.get("quickscantimeend", data.get("quickscanendtime", ""))
            status.last_full_scan = data.get("fullscantimeend", data.get("fullscanendtime", ""))
            status.signature_version = data.get("antivirussignatureversion", "")
            age = data.get("antivirussignatureage", "")
            if age.isdigit():
                status.signature_age_days = int(age)
        except Exception as exc:
            logger.warning("Defender status failed: %s", exc)
            status.raw = str(exc)
            status.available = False
            # fallback: Security Center product list
            try:
                cmd2 = [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | "
                    "Select-Object displayName, productState | Format-List",
                ]
                out2 = subprocess.check_output(
                    cmd2,
                    text=True,
                    timeout=15,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                status.raw = out2
                status.available = True
                m = re.search(r"displayName\s*:\s*(.+)", out2, re.I)
                if m:
                    status.product_name = m.group(1).strip()
            except Exception as exc2:
                logger.debug("SecurityCenter2 fallback: %s", exc2)
        return status
