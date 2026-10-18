"""Remote access helpers – RDP launch (Windows), SSH reachability check."""

from __future__ import annotations

import platform
import shutil
import socket
import subprocess
from dataclasses import dataclass
from typing import Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ReachResult:
    host: str
    port: int
    open: bool = False
    latency_ms: float = 0.0
    error: str = ""


class RemoteService:
    def check_port(self, host: str, port: int, timeout: float = 3.0) -> ReachResult:
        import time
        r = ReachResult(host=host, port=port)
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                r.open = True
        except Exception as exc:
            r.error = str(exc)
        r.latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return r

    def launch_rdp(self, host: str, port: int = 3389) -> str:
        """Launch mstsc on Windows. Returns status message."""
        if platform.system().lower() != "windows":
            return "RDP launcher is Windows-only (mstsc)."
        target = f"{host}:{port}" if port != 3389 else host
        try:
            subprocess.Popen(
                ["mstsc", f"/v:{target}"],
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            return f"Launched mstsc → {target}"
        except Exception as exc:
            return f"Failed: {exc}"

    def ssh_client_available(self) -> bool:
        return shutil.which("ssh") is not None
