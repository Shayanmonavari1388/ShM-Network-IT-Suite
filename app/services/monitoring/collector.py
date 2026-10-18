"""Real-time metrics collector with in-memory history ring buffer."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional

import psutil

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class MetricSample:
    timestamp: float
    cpu_percent: float = 0.0
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    disk_read_mb_s: float = 0.0
    disk_write_mb_s: float = 0.0
    net_sent_mb_s: float = 0.0
    net_recv_mb_s: float = 0.0


@dataclass
class MetricsSnapshot:
    cpu_percent: float = 0.0
    cpu_per_core: List[float] = field(default_factory=list)
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    swap_percent: float = 0.0
    disk_read_mb_s: float = 0.0
    disk_write_mb_s: float = 0.0
    net_sent_mb_s: float = 0.0
    net_recv_mb_s: float = 0.0
    process_count: int = 0
    boot_time: float = 0.0
    timestamp: float = 0.0


class MetricsCollector:
    """
    Collects system metrics. Call sample() periodically (e.g. every 1s from UI timer).
    Keeps a ring buffer of history for charts.
    """

    def __init__(self, history_size: int = 120) -> None:
        self.history: Deque[MetricSample] = deque(maxlen=history_size)
        self._prev_disk: Optional[psutil._common.sdiskio] = None
        self._prev_net: Optional[psutil._common.snetio] = None
        self._prev_time: Optional[float] = None
        # prime cpu
        psutil.cpu_percent(interval=None)

    def sample(self) -> MetricsSnapshot:
        now = time.time()
        cpu = psutil.cpu_percent(interval=None)
        per_core = psutil.cpu_percent(interval=None, percpu=True)
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()

        # disk I/O rates
        disk_read = disk_write = 0.0
        try:
            dio = psutil.disk_io_counters()
            if dio and self._prev_disk and self._prev_time:
                dt = max(now - self._prev_time, 0.001)
                disk_read = max(0, (dio.read_bytes - self._prev_disk.read_bytes) / dt / (1024 * 1024))
                disk_write = max(0, (dio.write_bytes - self._prev_disk.write_bytes) / dt / (1024 * 1024))
            self._prev_disk = dio
        except Exception:
            pass

        # network rates
        net_sent = net_recv = 0.0
        try:
            nio = psutil.net_io_counters()
            if nio and self._prev_net and self._prev_time:
                dt = max(now - self._prev_time, 0.001)
                net_sent = max(0, (nio.bytes_sent - self._prev_net.bytes_sent) / dt / (1024 * 1024))
                net_recv = max(0, (nio.bytes_recv - self._prev_net.bytes_recv) / dt / (1024 * 1024))
            self._prev_net = nio
        except Exception:
            pass

        self._prev_time = now

        snap = MetricsSnapshot(
            cpu_percent=cpu,
            cpu_per_core=per_core or [],
            ram_percent=mem.percent,
            ram_used_gb=round(mem.used / (1024**3), 2),
            ram_total_gb=round(mem.total / (1024**3), 2),
            swap_percent=swap.percent,
            disk_read_mb_s=round(disk_read, 2),
            disk_write_mb_s=round(disk_write, 2),
            net_sent_mb_s=round(net_sent, 2),
            net_recv_mb_s=round(net_recv, 2),
            process_count=len(psutil.pids()),
            boot_time=psutil.boot_time(),
            timestamp=now,
        )

        self.history.append(
            MetricSample(
                timestamp=now,
                cpu_percent=cpu,
                ram_percent=mem.percent,
                ram_used_gb=snap.ram_used_gb,
                disk_read_mb_s=snap.disk_read_mb_s,
                disk_write_mb_s=snap.disk_write_mb_s,
                net_sent_mb_s=snap.net_sent_mb_s,
                net_recv_mb_s=snap.net_recv_mb_s,
            )
        )
        return snap

    def history_series(self, key: str) -> List[float]:
        """Return list of values for a MetricSample field name."""
        return [getattr(s, key) for s in self.history]
