"""Phase 1 core unit tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.core.config import load_config, get_config
from app.core.events import EventBus, HostDiscovered, get_event_bus
from app.core.task_engine import TaskEngine, TaskStatus
from app.core.exceptions import AppError, ErrorCode
from app.core.version import __version__


def test_config_loads():
    cfg = load_config()
    assert cfg.app_name
    assert cfg.version == __version__


def test_event_bus():
    bus = EventBus()
    received = []

    def handler(evt):
        received.append(evt)

    bus.subscribe(HostDiscovered, handler)
    bus.publish(HostDiscovered(ip="192.168.1.1", source="test"))
    assert len(received) == 1
    assert received[0].ip == "192.168.1.1"


def test_task_engine_simple():
    engine = TaskEngine()

    def work(task):
        task.progress = 1.0
        return 42

    task = engine.submit("test", work)
    # Wait a bit
    import time
    time.sleep(0.5)
    t = engine.get(task.id)
    assert t is not None
    assert t.status in (TaskStatus.COMPLETED, TaskStatus.RUNNING)
    if t.status == TaskStatus.COMPLETED:
        assert t.result == 42


def test_app_error():
    err = AppError(code=ErrorCode.NETWORK_ERROR, message="timeout")
    assert "NETWORK_ERROR" in str(err)
    d = err.to_dict()
    assert d["code"] == "NETWORK_ERROR"
