"""General-purpose Task Engine with progress, cancellation and status."""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from .events import EventBus, TaskStatusChanged, get_event_bus
from .logging import get_logger

logger = get_logger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


@dataclass
class Task:
    """Base task representation."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Task"
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0  # 0.0 – 1.0
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error: Optional[str] = None
    result: Any = None
    logs: List[str] = field(default_factory=list)
    timeout: Optional[float] = None  # seconds
    _cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)

    def cancel(self) -> None:
        self._cancel_event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def log(self, message: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self.logs.append(f"[{ts}] {message}")
        logger.debug("Task %s: %s", self.id[:8], message)


class TaskEngine:
    """
    Manages background tasks.
    """

    def __init__(self, event_bus: Optional[EventBus] = None) -> None:
        self._tasks: Dict[str, Task] = {}
        self._lock = threading.RLock()
        self._bus = event_bus or get_event_bus()
        self._max_concurrent = 8
        self._active_count = 0

    def submit(
        self,
        name: str,
        func: Callable[["Task"], Any],
        timeout: Optional[float] = None,
        on_finished: Optional[Callable[[Task], None]] = None,
    ) -> Task:
        task = Task(name=name, timeout=timeout)
        with self._lock:
            self._tasks[task.id] = task

        def runner() -> None:
            with self._lock:
                self._active_count += 1
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.now(timezone.utc)
            self._emit_status(task)
            try:
                result = func(task)
                if task.is_cancelled:
                    task.status = TaskStatus.CANCELLED
                else:
                    task.result = result
                    task.status = TaskStatus.COMPLETED
                    task.progress = 1.0
            except Exception as exc:
                if task.is_cancelled:
                    task.status = TaskStatus.CANCELLED
                else:
                    task.status = TaskStatus.FAILED
                    task.error = str(exc)
                    logger.exception("Task %s failed", task.id)
            finally:
                task.finished_at = datetime.now(timezone.utc)
                with self._lock:
                    self._active_count -= 1
                self._emit_status(task)
                if on_finished:
                    try:
                        on_finished(task)
                    except Exception:
                        logger.exception("on_finished callback error")

        t = threading.Thread(target=runner, name=f"Task-{task.id[:8]}", daemon=True)
        t.start()
        return task

    def get(self, task_id: str) -> Optional[Task]:
        with self._lock:
            return self._tasks.get(task_id)

    def cancel(self, task_id: str) -> bool:
        task = self.get(task_id)
        if task and task.status == TaskStatus.RUNNING:
            task.cancel()
            return True
        return False

    def list_active(self) -> List[Task]:
        with self._lock:
            return [t for t in self._tasks.values() if t.status == TaskStatus.RUNNING]

    def _emit_status(self, task: Task) -> None:
        self._bus.publish(
            TaskStatusChanged(
                task_id=task.id,
                status=task.status.value,
                progress=task.progress,
                source="TaskEngine",
            )
        )
