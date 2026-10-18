"""Standardized application error model."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class ErrorCode(str, Enum):
    """Machine-readable error codes."""

    UNKNOWN = "UNKNOWN"
    CONFIG_ERROR = "CONFIG_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    SCOPE_VIOLATION = "SCOPE_VIOLATION"
    TIMEOUT = "TIMEOUT"
    CANCELLED = "CANCELLED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    PLATFORM_ERROR = "PLATFORM_ERROR"
    EXTERNAL_TOOL_ERROR = "EXTERNAL_TOOL_ERROR"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"


@dataclass
class AppError(Exception):
    """
    Standardized application error.

    User-facing message is always safe.
    Technical details are only shown in Developer Mode.
    """

    code: ErrorCode
    message: str
    technical_details: Optional[str] = None
    severity: str = "error"  # info | warning | error | critical
    recoverable: bool = True
    source: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    context: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"[{self.code.value}] {self.message}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "technical_details": self.technical_details,
            "severity": self.severity,
            "recoverable": self.recoverable,
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "context": self.context,
        }
