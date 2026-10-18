"""Ping and port probe a list of hosts."""

from __future__ import annotations

import concurrent.futures
import socket
import time
from dataclasses import dataclass, field
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class HostCheck:
    host: str
    ping_ok: Optional[bool] = None
    ping_ms: Optional[float] = None
    ports_open: List[int] = field(default_factory=list)
    ports_closed: List[int] = field(default_factory=list)
    error: str = ""


class BulkHostChecker:
    def check_many(
        self,
        hosts: List[str],
        ports: Optional[List[int]] = None,
        timeout: float = 1.5,
        max_workers: int = 32,
    ) -> List[HostCheck]:
        ports = ports or [22, 80, 443, 3389, 445]
        results: List[HostCheck] = []

        def one(host: str) -> HostCheck:
            hc = HostCheck(host=host.strip())
            if not hc.host:
                return hc
            # ping via ICMP is OS-specific; use TCP fallback to 80/443 or simple connect timing
            try:
                from app.services.network.diagnostics import DiagnosticsService
                pr = DiagnosticsService().ping(hc.host, count=1, timeout=timeout)
                if isinstance(pr, dict):
                    loss = pr.get("packet_loss", 100)
                    hc.ping_ok = loss < 100
                    hc.ping_ms = pr.get("rtt_avg")
                else:
                    # object style
                    hc.ping_ok = getattr(pr, "success", None) or (getattr(pr, "packet_loss", 100) < 100)
                    hc.ping_ms = getattr(pr, "rtt_avg", None)
            except Exception as exc:
                hc.error = str(exc)[:80]
            for p in ports:
                try:
                    t0 = time.perf_counter()
                    with socket.create_connection((hc.host, p), timeout=timeout):
                        hc.ports_open.append(p)
                except OSError:
                    hc.ports_closed.append(p)
            return hc

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
            futs = [ex.submit(one, h) for h in hosts if h.strip()]
            for f in concurrent.futures.as_completed(futs):
                try:
                    results.append(f.result())
                except Exception as exc:
                    results.append(HostCheck(host="?", error=str(exc)))
        results.sort(key=lambda x: x.host)
        return results
