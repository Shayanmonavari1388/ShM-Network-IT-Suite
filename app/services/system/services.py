"""OS service / daemon listing (Windows SCM + Linux systemd/sysv)."""

from __future__ import annotations

import platform
import re
import subprocess
from dataclasses import dataclass
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ServiceInfo:
    name: str
    display_name: str = ""
    status: str = ""  # running / stopped / unknown
    start_type: str = ""  # auto / manual / disabled
    description: str = ""


class ServiceManager:
    def list_services(self) -> List[ServiceInfo]:
        system = platform.system().lower()
        if system == "windows":
            return self._list_windows()
        return self._list_linux()

    def _list_windows(self) -> List[ServiceInfo]:
        services: List[ServiceInfo] = []
        try:
            # sc query type= service state= all  can be huge; use powershell for cleaner output
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-Service | Select-Object Name, DisplayName, Status, StartType | ConvertTo-Csv -NoTypeInformation",
            ]
            out = subprocess.check_output(
                cmd,
                text=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            lines = out.strip().splitlines()
            if len(lines) < 2:
                return services
            # header: "Name","DisplayName","Status","StartType"
            for line in lines[1:]:
                # simple CSV parse for quoted fields
                parts = re.findall(r'"([^"]*)"', line)
                if len(parts) >= 3:
                    services.append(
                        ServiceInfo(
                            name=parts[0],
                            display_name=parts[1] if len(parts) > 1 else parts[0],
                            status=parts[2].lower() if len(parts) > 2 else "unknown",
                            start_type=parts[3].lower() if len(parts) > 3 else "",
                        )
                    )
        except Exception as exc:
            logger.warning("Windows service list failed, trying sc: %s", exc)
            try:
                out = subprocess.check_output(
                    ["sc", "query", "type=", "service", "state=", "all"],
                    text=True,
                    timeout=30,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                current: Optional[ServiceInfo] = None
                for line in out.splitlines():
                    line = line.strip()
                    if line.startswith("SERVICE_NAME:"):
                        if current:
                            services.append(current)
                        current = ServiceInfo(name=line.split(":", 1)[-1].strip())
                    elif current and line.startswith("DISPLAY_NAME:"):
                        current.display_name = line.split(":", 1)[-1].strip()
                    elif current and "STATE" in line:
                        if "RUNNING" in line:
                            current.status = "running"
                        elif "STOPPED" in line:
                            current.status = "stopped"
                        else:
                            current.status = "unknown"
                if current:
                    services.append(current)
            except Exception as exc2:
                logger.error("sc query also failed: %s", exc2)
        return services

    def _list_linux(self) -> List[ServiceInfo]:
        services: List[ServiceInfo] = []
        try:
            out = subprocess.check_output(
                ["systemctl", "list-units", "--type=service", "--all", "--no-pager", "--no-legend"],
                text=True,
                timeout=20,
            )
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 4:
                    name = parts[0].replace(".service", "")
                    active = parts[2]  # active / inactive / failed
                    status = "running" if active == "active" else ("stopped" if active == "inactive" else active)
                    services.append(
                        ServiceInfo(
                            name=name,
                            display_name=name,
                            status=status,
                            description=" ".join(parts[4:]) if len(parts) > 4 else "",
                        )
                    )
        except FileNotFoundError:
            logger.warning("systemctl not found")
        except Exception as exc:
            logger.warning("Linux service list failed: %s", exc)
        return services
