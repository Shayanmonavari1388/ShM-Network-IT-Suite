"""Live TCP/UDP flows via psutil."""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import psutil

from app.core.config import get_config
from app.core.logging import get_logger

logger = get_logger(__name__)

PORT_PROTO = {
    20: "ftp-data", 21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns",
    80: "http", 110: "pop3", 143: "imap", 443: "https", 445: "smb", 465: "smtps",
    587: "submission", 993: "imaps", 995: "pop3s", 1433: "mssql", 3306: "mysql",
    3389: "rdp", 5432: "postgres", 5900: "vnc", 6379: "redis", 8080: "http-alt",
    8443: "https-alt", 27017: "mongodb",
}


@dataclass
class FlowRow:
    proto: str
    status: str
    laddr: str
    raddr: str
    pid: int = 0
    process: str = ""
    service: str = ""


@dataclass
class FlowSnapshot:
    time: str
    rows: List[FlowRow] = field(default_factory=list)
    by_status: Dict[str, int] = field(default_factory=dict)
    by_service: Dict[str, int] = field(default_factory=dict)
    nic_bytes: Dict[str, Tuple[int, int]] = field(default_factory=dict)  # name -> (rx_delta, tx_delta)
    duration_sec: float = 0.0
    path: str = ""


class FlowAnalyzer:
    def _pid_map(self) -> Dict[int, str]:
        out: Dict[int, str] = {}
        for p in psutil.process_iter(["pid", "name"]):
            try:
                out[p.info["pid"]] = p.info["name"] or ""
            except (psutil.Error, TypeError):
                pass
        return out

    def snapshot(self, sample_sec: float = 1.0, established_only: bool = False) -> FlowSnapshot:
        snap = FlowSnapshot(time=datetime.now(timezone.utc).isoformat())
        before = psutil.net_io_counters(pernic=True)
        t0 = time.perf_counter()
        if sample_sec > 0:
            time.sleep(min(sample_sec, 5.0))
        snap.duration_sec = round(time.perf_counter() - t0, 2)
        after = psutil.net_io_counters(pernic=True)
        for name, a in after.items():
            b = before.get(name)
            if b:
                snap.nic_bytes[name] = (a.bytes_recv - b.bytes_recv, a.bytes_sent - b.bytes_sent)

        pmap = self._pid_map()
        status_c: Counter = Counter()
        svc_c: Counter = Counter()
        try:
            conns = psutil.net_connections(kind="inet")
        except psutil.Error as exc:
            logger.warning("net_connections: %s", exc)
            conns = []

        for c in conns:
            st = c.status or ""
            if established_only and st != "ESTABLISHED":
                continue
            status_c[st or "NONE"] += 1
            proto = "tcp" if c.type == 1 else "udp"  # SOCK_STREAM=1
            lip = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else ""
            rip = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else ""
            port = 0
            if c.raddr:
                port = c.raddr.port
            elif c.laddr:
                port = c.laddr.port
            svc = PORT_PROTO.get(port, "")
            if svc:
                svc_c[svc] += 1
            pid = c.pid or 0
            snap.rows.append(FlowRow(
                proto=proto,
                status=st,
                laddr=lip,
                raddr=rip,
                pid=pid,
                process=pmap.get(pid, ""),
                service=svc,
            ))
        snap.by_status = dict(status_c)
        snap.by_service = dict(svc_c)
        return snap

    def export(self, snap: FlowSnapshot) -> Path:
        cfg = get_config()
        out_dir = Path(cfg.root_dir) / "reports" / "captures"
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = out_dir / f"flows_{ts}.txt"
        lines = [
            f"# Flow snapshot {snap.time}",
            f"# duration={snap.duration_sec}s rows={len(snap.rows)}",
            f"# status={snap.by_status}",
            f"# services={snap.by_service}",
            "",
            "=== NIC deltas (bytes) ===",
        ]
        for n, (rx, tx) in snap.nic_bytes.items():
            lines.append(f"{n}: RX+{rx} TX+{tx}")
        lines.append("")
        lines.append(f"{'PROTO':6} {'STATUS':12} {'LOCAL':28} {'REMOTE':28} {'PID':7} PROCESS  SERVICE")
        for r in snap.rows[:500]:
            lines.append(
                f"{r.proto:6} {r.status:12} {r.laddr:28} {r.raddr:28} {r.pid:7} {r.process}  {r.service}"
            )
        path.write_text("\n".join(lines), encoding="utf-8")
        snap.path = str(path)
        return path
