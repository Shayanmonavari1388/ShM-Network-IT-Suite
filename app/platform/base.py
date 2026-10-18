"""Abstract Platform Adapter."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class InterfaceInfo:
    name: str
    description: str = ""
    mac: Optional[str] = None
    ipv4: List[str] = field(default_factory=list)
    ipv6: List[str] = field(default_factory=list)
    gateway: Optional[str] = None
    dns: List[str] = field(default_factory=list)
    mtu: Optional[int] = None
    speed: Optional[str] = None
    status: str = "unknown"
    is_up: bool = False
    is_loopback: bool = False


@dataclass
class SystemInfo:
    hostname: str = ""
    os_name: str = ""
    os_version: str = ""
    architecture: str = ""
    cpu_count: int = 0
    boot_time: Optional[float] = None


class PlatformAdapter(ABC):
    """OS-specific operations."""

    @abstractmethod
    def get_interfaces(self) -> List[InterfaceInfo]:
        ...

    @abstractmethod
    def get_system_info(self) -> SystemInfo:
        ...

    @abstractmethod
    def get_default_gateway(self) -> Optional[str]:
        ...

    @abstractmethod
    def get_dns_servers(self) -> List[str]:
        ...

    @abstractmethod
    def ping(self, target: str, count: int = 4, timeout: float = 5.0) -> dict:
        """Return dict with success, packets_sent, packets_received, rtt_min/avg/max, loss."""
        ...

    @abstractmethod
    def traceroute(self, target: str, max_hops: int = 30, timeout: float = 3.0) -> dict:
        """Return dict with hops list and success flag."""
        ...
