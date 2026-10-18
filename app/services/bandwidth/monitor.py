"""Per-NIC bandwidth rates via psutil."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import psutil


@dataclass
class NicBandwidth:
    name: str
    sent_mb_s: float = 0.0
    recv_mb_s: float = 0.0
    bytes_sent: int = 0
    bytes_recv: int = 0


class BandwidthMonitor:
    def __init__(self) -> None:
        self._prev: Optional[Dict] = None
        self._prev_t: Optional[float] = None

    def sample(self) -> List[NicBandwidth]:
        now = time.time()
        cur = psutil.net_io_counters(pernic=True)
        result: List[NicBandwidth] = []
        for name, io in cur.items():
            sent_r = recv_r = 0.0
            if self._prev and name in self._prev and self._prev_t:
                dt = max(now - self._prev_t, 0.001)
                prev = self._prev[name]
                sent_r = max(0, (io.bytes_sent - prev.bytes_sent) / dt / (1024 * 1024))
                recv_r = max(0, (io.bytes_recv - prev.bytes_recv) / dt / (1024 * 1024))
            result.append(
                NicBandwidth(
                    name=name,
                    sent_mb_s=round(sent_r, 3),
                    recv_mb_s=round(recv_r, 3),
                    bytes_sent=io.bytes_sent,
                    bytes_recv=io.bytes_recv,
                )
            )
        self._prev = cur
        self._prev_t = now
        result.sort(key=lambda x: x.recv_mb_s + x.sent_mb_s, reverse=True)
        return result
