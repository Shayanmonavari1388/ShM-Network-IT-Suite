"""Host reachability alerts – real ping checks only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class HostAlert:
    ip: str
    severity: str  # info | warning | critical
    message: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HostAlertEngine:
    def check_hosts(self, hosts: list, timeout: float = 1.0) -> List[HostAlert]:
        """Ping each host; emit alerts for offline."""
        from app.services.network.diagnostics import DiagnosticsService

        diag = DiagnosticsService()
        alerts: List[HostAlert] = []
        for h in hosts:
            ip = h["ip"] if isinstance(h, dict) else getattr(h, "ip", "")
            if not ip:
                continue
            try:
                r = diag.ping(ip, count=1, timeout=timeout)
                loss = r.get("packet_loss", 100) if isinstance(r, dict) else 100
                if loss >= 100:
                    alerts.append(HostAlert(ip=ip, severity="critical", message=f"{ip} unreachable"))
                elif loss > 0:
                    alerts.append(HostAlert(ip=ip, severity="warning", message=f"{ip} packet loss {loss}%"))
            except Exception as exc:
                alerts.append(HostAlert(ip=ip, severity="warning", message=f"{ip} check failed: {exc}"))
        return alerts
