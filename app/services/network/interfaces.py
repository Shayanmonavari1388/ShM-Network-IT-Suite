"""Network interface service."""

from __future__ import annotations

from typing import List

from app.platform import get_platform_adapter
from app.platform.base import InterfaceInfo
from app.core.logging import get_logger

logger = get_logger(__name__)


class InterfaceService:
    """Provides current network interface information."""

    def __init__(self) -> None:
        self._adapter = get_platform_adapter()

    def list_interfaces(self) -> List[InterfaceInfo]:
        interfaces = self._adapter.get_interfaces()
        logger.debug("Listed %d interfaces", len(interfaces))
        return interfaces

    def get_primary_ipv4(self) -> str | None:
        for iface in self.list_interfaces():
            if iface.is_loopback or not iface.is_up:
                continue
            for ip in iface.ipv4:
                if not ip.startswith("127."):
                    return ip
        return None

    def get_primary_ipv6(self) -> str | None:
        for iface in self.list_interfaces():
            if iface.is_loopback or not iface.is_up:
                continue
            for ip in iface.ipv6:
                if not ip.lower().startswith("fe80"):
                    return ip
        return None
