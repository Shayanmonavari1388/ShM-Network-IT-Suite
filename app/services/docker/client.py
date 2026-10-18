"""Docker inspection via CLI (docker/podman). Read-focused."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ContainerInfo:
    id: str = ""
    name: str = ""
    image: str = ""
    status: str = ""
    ports: str = ""


class DockerService:
    def available(self) -> bool:
        return shutil.which("docker") is not None or shutil.which("podman") is not None

    def _bin(self) -> Optional[str]:
        return shutil.which("docker") or shutil.which("podman")

    def list_containers(self, all_containers: bool = True) -> List[ContainerInfo]:
        binary = self._bin()
        if not binary:
            return []
        cmd = [binary, "ps", "--format", "{{json .}}"]
        if all_containers:
            cmd.insert(2, "-a")
        try:
            out = subprocess.check_output(
                cmd, text=True, timeout=20,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            items = []
            for line in out.strip().splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    items.append(ContainerInfo(
                        id=(obj.get("ID") or obj.get("Id") or "")[:12],
                        name=obj.get("Names") or obj.get("Name") or "",
                        image=obj.get("Image") or "",
                        status=obj.get("Status") or obj.get("State") or "",
                        ports=obj.get("Ports") or "",
                    ))
                except json.JSONDecodeError:
                    continue
            return items
        except Exception as exc:
            logger.warning("docker ps failed: %s", exc)
            return []

    def version(self) -> str:
        binary = self._bin()
        if not binary:
            return "not installed"
        try:
            out = subprocess.check_output(
                [binary, "version", "--format", "{{.Server.Version}}"],
                text=True, timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            return out.strip() or "unknown"
        except Exception:
            try:
                out = subprocess.check_output(
                    [binary, "--version"], text=True, timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                return out.strip()
            except Exception as exc:
                return str(exc)
