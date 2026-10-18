"""Process listing and inspection via psutil."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

import psutil

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ProcessInfo:
    pid: int
    name: str = ""
    status: str = ""
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_rss_mb: float = 0.0
    username: str = ""
    cmdline: str = ""
    create_time: float = 0.0
    num_threads: int = 0
    exe: str = ""


class ProcessService:
    def list_processes(self, sort_by: str = "cpu") -> List[ProcessInfo]:
        """Return running processes. sort_by: cpu | memory | name | pid."""
        results: List[ProcessInfo] = []
        # Prime cpu counters then brief sleep ONLY when not on UI thread concern —
        # callers should use QThread. Keep sleep short.
        for proc in psutil.process_iter(["pid"]):
            try:
                proc.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        import time
        time.sleep(0.08)
        for proc in psutil.process_iter(
            [
                "pid", "name", "status", "cpu_percent", "memory_percent",
                "memory_info", "username", "cmdline", "create_time",
                "num_threads", "exe",
            ]
        ):
            try:
                info = proc.info
                mem = info.get("memory_info")
                rss = (mem.rss / (1024 * 1024)) if mem else 0.0
                cmd = info.get("cmdline") or []
                results.append(
                    ProcessInfo(
                        pid=info["pid"],
                        name=info.get("name") or "",
                        status=info.get("status") or "",
                        cpu_percent=info.get("cpu_percent") or 0.0,
                        memory_percent=info.get("memory_percent") or 0.0,
                        memory_rss_mb=round(rss, 1),
                        username=info.get("username") or "",
                        cmdline=" ".join(cmd)[:200] if cmd else "",
                        create_time=info.get("create_time") or 0.0,
                        num_threads=info.get("num_threads") or 0,
                        exe=info.get("exe") or "",
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        key_map = {
            "cpu": lambda p: p.cpu_percent,
            "memory": lambda p: p.memory_percent,
            "name": lambda p: p.name.lower(),
            "pid": lambda p: p.pid,
        }
        key = key_map.get(sort_by, key_map["cpu"])
        reverse = sort_by in ("cpu", "memory")
        results.sort(key=key, reverse=reverse)
        return results

    def get_process(self, pid: int) -> Optional[ProcessInfo]:
        try:
            p = psutil.Process(pid)
            with p.oneshot():
                mem = p.memory_info()
                cmd = p.cmdline()
                return ProcessInfo(
                    pid=pid,
                    name=p.name(),
                    status=p.status(),
                    cpu_percent=p.cpu_percent(interval=0.1),
                    memory_percent=p.memory_percent(),
                    memory_rss_mb=round(mem.rss / (1024 * 1024), 1),
                    username=p.username(),
                    cmdline=" ".join(cmd)[:200],
                    create_time=p.create_time(),
                    num_threads=p.num_threads(),
                    exe=p.exe() if hasattr(p, "exe") else "",
                )
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            logger.debug("get_process %s: %s", pid, exc)
            return None

    def top(self, n: int = 15, sort_by: str = "cpu") -> List[ProcessInfo]:
        return self.list_processes(sort_by=sort_by)[:n]
