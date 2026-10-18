"""Typed Event Bus for loose coupling between modules."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Type


@dataclass
class Event:
    """Base event. Subclass for specific events."""

    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)



@dataclass
class HostDiscovered(Event):
    ip: str = ""
    mac: Optional[str] = None
    hostname: Optional[str] = None


@dataclass
class PortDiscovered(Event):
    ip: str = ""
    port: int = 0
    protocol: str = "tcp"
    state: str = "open"


@dataclass
class ScanStarted(Event):
    task_id: str = ""
    scan_type: str = ""
    target: str = ""


@dataclass
class ScanProgress(Event):
    task_id: str = ""
    progress: float = 0.0  # 0.0 – 1.0
    message: str = ""


@dataclass
class ScanFinished(Event):
    task_id: str = ""
    success: bool = True
    summary: str = ""


@dataclass
class DeviceOnline(Event):
    ip: str = ""
    device_id: Optional[int] = None


@dataclass
class DeviceOffline(Event):
    ip: str = ""
    device_id: Optional[int] = None


@dataclass
class AlertCreated(Event):
    alert_id: int = 0
    severity: str = "info"
    title: str = ""


@dataclass
class AlertResolved(Event):
    alert_id: int = 0


@dataclass
class MetricUpdated(Event):
    metric_name: str = ""
    value: float = 0.0
    target: Optional[str] = None


@dataclass
class ProjectChanged(Event):
    project_id: Optional[int] = None
    project_name: Optional[str] = None


@dataclass
class PluginLoaded(Event):
    plugin_name: str = ""
    version: str = ""


@dataclass
class PluginUnloaded(Event):
    plugin_name: str = ""


@dataclass
class TaskStatusChanged(Event):
    task_id: str = ""
    status: str = ""
    progress: float = 0.0


class EventBus:
    """
    Simple thread-safe publish/subscribe event bus.
    Handlers are called synchronously in the publishing thread.
    For UI updates, handlers should schedule work on the Qt main thread.
    """

    def __init__(self) -> None:
        self._subscribers: Dict[Type[Event], List[Callable[[Event], None]]] = {}
        self._lock = threading.RLock()

    def subscribe(self, event_type: Type[Event], handler: Callable[[Event], None]) -> None:
        with self._lock:
            self._subscribers.setdefault(event_type, []).append(handler)

    def unsubscribe(self, event_type: Type[Event], handler: Callable[[Event], None]) -> None:
        with self._lock:
            handlers = self._subscribers.get(event_type, [])
            if handler in handlers:
                handlers.remove(handler)

    def publish(self, event: Event) -> None:
        with self._lock:
            # Exact type handlers
            handlers = list(self._subscribers.get(type(event), []))
            # Also deliver to Event base subscribers
            if type(event) is not Event:
                handlers.extend(self._subscribers.get(Event, []))

        for handler in handlers:
            try:
                handler(event)
            except Exception as exc:  # pragma: no cover
                # Never let a handler crash the publisher
                import logging
                logging.getLogger(__name__).exception("Event handler error: %s", exc)


_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    global _bus
    if _bus is None:
        _bus = EventBus()
    return _bus
