"""TCP connect port scanner – rate-limited, cancellable, authorized targets only."""

from __future__ import annotations

import socket
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence

from app.core.logging import get_logger

logger = get_logger(__name__)

# Common ports for quick profiles
COMMON_PORTS: List[int] = [
    20, 21, 22, 23, 25, 53, 67, 68, 69, 80, 88, 110, 111, 123, 135, 137, 138, 139,
    143, 161, 162, 389, 443, 445, 465, 514, 515, 587, 636, 993, 995,
    1433, 1521, 1723, 2049, 3306, 3389, 5432, 5900, 5985, 5986, 6379,
    8000, 8080, 8443, 8888, 9200, 27017,
]


@dataclass
class PortResult:
    host: str
    port: int
    state: str  # open / closed / filtered / error
    protocol: str = "tcp"
    service: str = ""
    banner: str = ""
    latency_ms: Optional[float] = None


class PortScanner:
    """
    TCP connect scan only (no SYN/raw sockets – works without admin).
    Caller MUST enforce scope / authorization in UI.
    """

    def scan(
        self,
        host: str,
        ports: Sequence[int],
        timeout: float = 1.0,
        max_workers: int = 64,
        rate_per_sec: int = 200,
        grab_banners: bool = False,
        progress_cb: Optional[Callable[[float, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> List[PortResult]:
        host = host.strip()
        ports = list(dict.fromkeys(int(p) for p in ports if 1 <= int(p) <= 65535))
        if not host or not ports:
            return []

        results: List[PortResult] = []
        total = len(ports)
        done = 0
        min_interval = 1.0 / max(rate_per_sec, 1)
        last_launch = 0.0

        def _one(port: int) -> PortResult:
            return self._probe(host, port, timeout, grab_banners)

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {}
            for port in ports:
                if cancel_check and cancel_check():
                    break
                # simple rate limit on submission
                now = time.perf_counter()
                wait = min_interval - (now - last_launch)
                if wait > 0:
                    time.sleep(wait)
                last_launch = time.perf_counter()
                futures[pool.submit(_one, port)] = port

            for fut in as_completed(futures):
                done += 1
                if progress_cb:
                    progress_cb(done / total, futures[fut])
                if cancel_check and cancel_check():
                    break
                try:
                    results.append(fut.result())
                except Exception as exc:
                    results.append(
                        PortResult(host=host, port=futures[fut], state="error", service=str(exc)[:80])
                    )

        results.sort(key=lambda r: r.port)
        return results

    def _probe(self, host: str, port: int, timeout: float, grab: bool) -> PortResult:
        from .banner import grab_banner, guess_service

        t0 = time.perf_counter()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            code = sock.connect_ex((host, port))
            latency = (time.perf_counter() - t0) * 1000
            if code == 0:
                banner = ""
                if grab:
                    try:
                        banner = grab_banner(sock, timeout=min(timeout, 1.5))
                    except Exception:
                        banner = ""
                sock.close()
                return PortResult(
                    host=host,
                    port=port,
                    state="open",
                    service=guess_service(port, banner),
                    banner=banner[:200],
                    latency_ms=round(latency, 2),
                )
            sock.close()
            return PortResult(host=host, port=port, state="closed", latency_ms=round(latency, 2))
        except socket.timeout:
            return PortResult(host=host, port=port, state="filtered")
        except OSError as exc:
            return PortResult(host=host, port=port, state="error", service=str(exc)[:60])
        finally:
            try:
                sock.close()
            except Exception:
                pass
