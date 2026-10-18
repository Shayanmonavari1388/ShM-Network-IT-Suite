"""Continuous metric threshold alerts – real samples from MetricsCollector only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from app.core.logging import get_logger
from app.services.monitoring.collector import MetricsCollector

logger = get_logger(__name__)


@dataclass
class MetricThresholds:
    cpu_percent: float = 90.0
    ram_percent: float = 90.0
    swap_percent: float = 80.0


@dataclass
class MetricAlert:
    time: str
    severity: str
    metric: str
    value: float
    threshold: float
    message: str


class ContinuousAlertEngine:
    def __init__(self, thresholds: Optional[MetricThresholds] = None) -> None:
        self.thresholds = thresholds or MetricThresholds()
        self._collector = MetricsCollector(history_size=30)
        self.history: List[MetricAlert] = []

    def tick(self) -> List[MetricAlert]:
        """One real sample; returns new alerts only."""
        s = self._collector.sample()
        new: List[MetricAlert] = []
        now = datetime.now(timezone.utc).isoformat()
        checks = [
            ("cpu", s.cpu_percent, self.thresholds.cpu_percent, "CPU above threshold"),
            ("ram", s.ram_percent, self.thresholds.ram_percent, "RAM above threshold"),
            ("swap", getattr(s, "swap_percent", 0) or 0, self.thresholds.swap_percent, "Swap above threshold"),
        ]
        for name, val, thr, msg in checks:
            if val >= thr:
                a = MetricAlert(
                    time=now,
                    severity="critical" if val >= thr + 5 else "warning",
                    metric=name,
                    value=float(val),
                    threshold=float(thr),
                    message=f"{msg}: {val:.1f}% ≥ {thr:.1f}%",
                )
                new.append(a)
                self.history.append(a)
                if len(self.history) > 200:
                    self.history = self.history[-200:]
        return new
