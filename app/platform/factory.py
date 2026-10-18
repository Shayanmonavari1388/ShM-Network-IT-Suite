"""Platform adapter factory."""

from __future__ import annotations

import platform
from typing import Optional

from .base import PlatformAdapter
from .linux import LinuxAdapter
from .windows import WindowsAdapter
from app.core.logging import get_logger

logger = get_logger(__name__)

_adapter: Optional[PlatformAdapter] = None


def get_platform_adapter() -> PlatformAdapter:
    global _adapter
    if _adapter is not None:
        return _adapter

    system = platform.system().lower()
    if system == "windows":
        _adapter = WindowsAdapter()
        logger.info("Using Windows platform adapter")
    elif system == "linux":
        _adapter = LinuxAdapter()
        logger.info("Using Linux platform adapter")
    else:
        # macOS / other → linux-style adapter
        logger.warning("Unsupported platform %s – using Linux adapter as fallback", system)
        _adapter = LinuxAdapter()
    return _adapter
