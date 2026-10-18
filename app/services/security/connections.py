"""Active connections and listening ports with process mapping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import psutil

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ListeningPort:
    port: int
    protocol: str  # tcp / udp
    address: str
    pid: Optional[int] = None
    process_name: str = ""
    status: str = "LISTEN"


@dataclass
class NetConnection:
    protocol: str
    local_addr: str
    local_port: int
    remote_addr: str
    remote_port: int
    status: str
    pid: Optional[int] = None
    process_name: str = ""


class ConnectionService:
    def _pid_name_map(self) -> Dict[int, str]:
        names: Dict[int, str] = {}
        for p in psutil.process_iter(["pid", "name"]):
            try:
                names[p.info["pid"]] = p.info["name"] or ""
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        return names

    def listening_ports(self) -> List[ListeningPort]:
        names = self._pid_name_map()
        seen = set()
        result: List[ListeningPort] = []
        try:
            conns = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, PermissionError) as exc:
            logger.warning("net_connections access denied: %s", exc)
            conns = []

        for c in conns:
            if c.status != "LISTEN" and not (c.status == "NONE" and c.type == 2):  # UDP often NONE
                # include UDP bound sockets
                if c.type != 2:  # not UDP
                    continue
            laddr = c.laddr
            if not laddr:
                continue
            port = laddr.port
            addr = laddr.ip
            proto = "udp" if c.type == 2 else "tcp"
            key = (proto, addr, port)
            if key in seen:
                continue
            seen.add(key)
            # For TCP only want LISTEN
            if proto == "tcp" and c.status != "LISTEN":
                continue
            pid = c.pid
            result.append(
                ListeningPort(
                    port=port,
                    protocol=proto,
                    address=addr,
                    pid=pid,
                    process_name=names.get(pid, "") if pid else "",
                    status=c.status or "LISTEN",
                )
            )
        result.sort(key=lambda x: (x.protocol, x.port))
        return result

    def active_connections(self, established_only: bool = True) -> List[NetConnection]:
        names = self._pid_name_map()
        result: List[NetConnection] = []
        try:
            conns = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, PermissionError):
            return result

        for c in conns:
            if established_only and c.status != "ESTABLISHED":
                continue
            if not c.laddr:
                continue
            raddr = c.raddr
            proto = "udp" if c.type == 2 else "tcp"
            pid = c.pid
            result.append(
                NetConnection(
                    protocol=proto,
                    local_addr=c.laddr.ip,
                    local_port=c.laddr.port,
                    remote_addr=raddr.ip if raddr else "",
                    remote_port=raddr.port if raddr else 0,
                    status=c.status or "",
                    pid=pid,
                    process_name=names.get(pid, "") if pid else "",
                )
            )
        result.sort(key=lambda x: (x.protocol, x.local_port, x.remote_addr))
        return result
