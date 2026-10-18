"""Scope / Permission engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Set

from app.core.exceptions import AppError, ErrorCode


class ScopeLevel(str, Enum):
    LOCALHOST = "localhost"
    PRIVATE_LAB = "private_lab"
    AUTHORIZED_TARGET = "authorized_target"
    INTERNET = "internet"


@dataclass
class Scope:
    """Defines what actions are allowed against which targets."""

    level: ScopeLevel = ScopeLevel.LOCALHOST
    allowed_targets: List[str] = field(default_factory=list)  # IPs, CIDRs, hostnames
    allowed_actions: Set[str] = field(default_factory=lambda: {"ping", "traceroute", "interfaces", "discovery", "port_scan", "nmap", "dns", "wifi", "*"})
    allowed_ports: Optional[List[int]] = None
    allowed_protocols: Set[str] = field(default_factory=lambda: {"icmp", "tcp", "udp"})
    max_rate: int = 100  # packets / second
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    require_confirmation: bool = True


class ScopeEngine:
    """Checks whether an action is permitted under current scope."""

    def __init__(self) -> None:
        self._current = Scope()

    @property
    def current(self) -> Scope:
        return self._current

    def set_scope(self, scope: Scope) -> None:
        self._current = scope

    def check(self, action: str, target: str) -> None:
        """Raise AppError if action is not allowed."""
        scope = self._current

        if action not in scope.allowed_actions and "*" not in scope.allowed_actions:
            raise AppError(
                code=ErrorCode.SCOPE_VIOLATION,
                message=f"Action '{action}' is not permitted under current scope",
                source="ScopeEngine",
            )

        # LOCALHOST level: loopback + private RFC1918 for lab/IT diagnostics.
        # Dangerous internet-wide scans are blocked unless scope is raised.
        if scope.level == ScopeLevel.LOCALHOST:
            t = (target or "").strip().lower()
            private_ok = (
                t in ("127.0.0.1", "::1", "localhost")
                or t.startswith("127.")
                or t.startswith("10.")
                or t.startswith("192.168.")
                or t.startswith("172.16.") or t.startswith("172.17.") or t.startswith("172.18.")
                or t.startswith("172.19.") or t.startswith("172.2") or t.startswith("172.30.") or t.startswith("172.31.")
            )
            if not private_ok and action in ("port_scan", "nmap", "ping_sweep"):
                raise AppError(
                    code=ErrorCode.SCOPE_VIOLATION,
                    message=f"Target '{target}' outside private/lab scope for action '{action}'",
                    source="ScopeEngine",
                )

        # Time window
        now = datetime.utcnow()
        if scope.start_time and now < scope.start_time:
            raise AppError(code=ErrorCode.SCOPE_VIOLATION, message="Scope not yet active")
        if scope.end_time and now > scope.end_time:
            raise AppError(code=ErrorCode.SCOPE_VIOLATION, message="Scope has expired")
