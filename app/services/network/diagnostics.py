"""Network diagnostics: ping, traceroute."""

from __future__ import annotations

from typing import Any, Dict

from app.platform import get_platform_adapter
from app.core.logging import get_logger
from app.core.task_engine import Task, TaskEngine
from app.core.events import ScanStarted, ScanFinished, get_event_bus

logger = get_logger(__name__)


class DiagnosticsService:
    def __init__(self, task_engine: TaskEngine | None = None) -> None:
        self._adapter = get_platform_adapter()
        self._engine = task_engine
        self._bus = get_event_bus()

    def ping(self, target: str, count: int = 4, timeout: float = 5.0) -> Dict[str, Any]:
        logger.info("Ping %s count=%d", target, count)
        return self._adapter.ping(target, count=count, timeout=timeout)

    def traceroute(self, target: str, max_hops: int = 30, timeout: float = 3.0) -> Dict[str, Any]:
        logger.info("Traceroute %s max_hops=%d", target, max_hops)
        return self._adapter.traceroute(target, max_hops=max_hops, timeout=timeout)

    def ping_async(self, target: str, count: int = 4, timeout: float = 5.0) -> Task | None:
        if not self._engine:
            return None

        def work(task: Task) -> Dict[str, Any]:
            self._bus.publish(ScanStarted(task_id=task.id, scan_type="ping", target=target, source="Diagnostics"))
            task.log(f"Pinging {target} ...")
            result = self.ping(target, count=count, timeout=timeout)
            task.progress = 1.0
            self._bus.publish(
                ScanFinished(
                    task_id=task.id,
                    success=result.get("success", False),
                    summary=f"loss={result.get('packet_loss')}%",
                    source="Diagnostics",
                )
            )
            return result

        return self._engine.submit(name=f"ping:{target}", func=work, timeout=timeout * count + 10)
