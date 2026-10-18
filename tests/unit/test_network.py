"""Network services tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.core.config import load_config
from app.core.logging import setup_logging
from app.platform import get_platform_adapter
from app.services.network.interfaces import InterfaceService
from app.services.network.diagnostics import DiagnosticsService


def setup_module():
    load_config()
    setup_logging(console=False)


def test_interfaces():
    svc = InterfaceService()
    ifaces = svc.list_interfaces()
    assert isinstance(ifaces, list)
    # At least loopback should exist on any system
    assert len(ifaces) >= 1


def test_ping_localhost():
    svc = DiagnosticsService()
    result = svc.ping("127.0.0.1", count=2, timeout=3.0)
    assert "success" in result
    assert result["packets_sent"] == 2
    # Localhost almost always succeeds
    # (may fail in some restricted containers)
    assert "packet_loss" in result
