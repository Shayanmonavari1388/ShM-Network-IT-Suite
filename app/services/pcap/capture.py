"""Packet / traffic capture – tshark if available, else built-in connection monitor."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import psutil

from app.core.config import get_config
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class CaptureResult:
    success: bool = False
    path: str = ""
    packets: int = 0
    summary: str = ""
    error: str = ""
    available: bool = True
    tool: str = ""
    engine: str = ""  # tshark | builtin


class PcapService:
    def _tool(self) -> Optional[str]:
        return shutil.which("tshark") or shutil.which("dumpcap")

    def available(self) -> bool:
        return True  # built-in always

    def has_external(self) -> bool:
        return self._tool() is not None

    def version(self) -> str:
        tool = self._tool()
        if not tool:
            return "Built-in traffic/connection monitor (no Wireshark required)"
        try:
            out = subprocess.check_output(
                [tool, "-v"], text=True, timeout=10, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            return out.strip().splitlines()[0]
        except Exception as e:
            return str(e)

    def list_interfaces(self) -> List[str]:
        tool = self._tool()
        if tool:
            try:
                out = subprocess.check_output(
                    [tool, "-D"], text=True, timeout=15,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                return [ln.strip() for ln in out.splitlines() if ln.strip()]
            except Exception:
                pass
        # built-in: NIC names from psutil
        return [f"{i+1}. {name}" for i, name in enumerate(psutil.net_if_addrs().keys())]

    def capture(
        self,
        interface: str = "1",
        duration_sec: int = 5,
        max_packets: int = 200,
        filename: str = "capture.pcapng",
    ) -> CaptureResult:
        if self._tool():
            return self._capture_external(interface, duration_sec, max_packets, filename)
        return self._capture_builtin(interface, duration_sec)

    def _capture_external(self, interface, duration_sec, max_packets, filename) -> CaptureResult:
        result = CaptureResult(available=True, tool=self._tool() or "", engine="tshark")
        cfg = get_config()
        out_dir = Path(cfg.root_dir) / "reports" / "captures"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / filename
        tool = result.tool
        try:
            if Path(tool).name.lower().startswith("tshark"):
                cmd = [tool, "-i", str(interface), "-a", f"duration:{max(1, duration_sec)}",
                       "-c", str(max(1, max_packets)), "-w", str(out_path)]
            else:
                cmd = [tool, "-i", str(interface), "-a", f"duration:{max(1, duration_sec)}",
                       "-c", str(max(1, max_packets)), "-w", str(out_path)]
            subprocess.check_call(
                cmd, timeout=duration_sec + 30,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            result.success = True
            result.path = str(out_path)
            result.summary = f"Saved {out_path}"
            result.packets = max_packets
        except Exception as e:
            result.error = str(e)
            # fall back
            return self._capture_builtin(interface, duration_sec)
        return result

    def _capture_builtin(self, interface: str, duration_sec: int) -> CaptureResult:
        """
        Built-in: sample NIC counters + list active connections.
        Not a full PCAP file (OS needs Npcap for that) – real live data nonetheless.
        """
        import time
        result = CaptureResult(available=True, engine="builtin", tool="builtin")
        cfg = get_config()
        out_dir = Path(cfg.root_dir) / "reports" / "captures"
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = out_dir / f"traffic_snapshot_{ts}.txt"

        # Resolve interface name from index
        names = list(psutil.net_if_addrs().keys())
        iface_name = None
        try:
            idx = int(str(interface).split(".")[0].strip()) - 1
            if 0 <= idx < len(names):
                iface_name = names[idx]
        except ValueError:
            iface_name = interface if interface in names else (names[0] if names else None)

        lines = [
            "# Built-in traffic / connection snapshot",
            f"# time={datetime.now(timezone.utc).isoformat()}",
            f"# interface={iface_name}",
            f"# sample_seconds={duration_sec}",
            "",
        ]

        before = psutil.net_io_counters(pernic=True)
        time.sleep(max(1, min(duration_sec, 10)))
        after = psutil.net_io_counters(pernic=True)

        lines.append("=== NIC throughput sample ===")
        for name in names:
            b = before.get(name)
            a = after.get(name)
            if not b or not a:
                continue
            rx = a.bytes_recv - b.bytes_recv
            tx = a.bytes_sent - b.bytes_sent
            mark = " *" if name == iface_name else ""
            lines.append(f"{name}{mark}: RX +{rx} bytes  TX +{tx} bytes")

        lines.append("")
        lines.append("=== Active TCP connections (sample) ===")
        conns = psutil.net_connections(kind="inet")
        established = [c for c in conns if c.status == "ESTABLISHED"]
        listening = [c for c in conns if c.status == "LISTEN"]
        lines.append(f"ESTABLISHED: {len(established)}  LISTEN: {len(listening)}")
        for c in established[:80]:
            laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "?"
            raddr = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "?"
            lines.append(f"  {c.status:12} {laddr:24} -> {raddr}")
        lines.append("")
        lines.append("=== Listening ports ===")
        for c in listening[:40]:
            laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "?"
            lines.append(f"  LISTEN  {laddr}")

        text = "\n".join(lines)
        out_path.write_text(text, encoding="utf-8")
        result.success = True
        result.path = str(out_path)
        # NOT packet count – live connection endpoints observed (honest metric)
        result.packets = 0
        result.summary = (
            "ENGINE=builtin (NOT Wireshark/pcap)\n"
            f"established_connections={len(established)} listening={len(listening)}\n"
            f"saved={out_path}\n\n"
            + text
        )
        return result
