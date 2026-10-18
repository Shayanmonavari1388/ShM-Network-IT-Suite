"""Banner grab and service guess – passive, no exploit payloads."""

from __future__ import annotations

import socket
from typing import Optional

# Well-known port → service name
PORT_MAP = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 80: "http",
    110: "pop3", 111: "rpcbind", 135: "msrpc", 139: "netbios-ssn", 143: "imap",
    443: "https", 445: "microsoft-ds", 993: "imaps", 995: "pop3s",
    1433: "mssql", 1521: "oracle", 3306: "mysql", 3389: "rdp",
    5432: "postgresql", 5900: "vnc", 6379: "redis", 8080: "http-proxy",
    8443: "https-alt", 27017: "mongodb",
}


def guess_service(port: int, banner: str = "") -> str:
    if banner:
        b = banner.lower()
        if "ssh" in b:
            return "ssh"
        if "http" in b or b.startswith("http/"):
            return "http"
        if "smtp" in b or "esmtp" in b:
            return "smtp"
        if "ftp" in b:
            return "ftp"
        if "mysql" in b:
            return "mysql"
        if "redis" in b:
            return "redis"
    return PORT_MAP.get(port, "")


def grab_banner(sock: socket.socket, timeout: float = 1.5) -> str:
    """
    Read initial data if the service sends a banner.
    For HTTP, send a minimal HEAD probe (safe, non-destructive).
    """
    sock.settimeout(timeout)
    data = b""
    try:
        # Some services banner immediately
        try:
            data = sock.recv(256)
        except socket.timeout:
            data = b""
        if not data:
            # light HTTP probe
            try:
                sock.sendall(b"HEAD / HTTP/1.0\r\nHost: localhost\r\n\r\n")
                data = sock.recv(512)
            except Exception:
                pass
    except Exception:
        return ""
    try:
        return data.decode("utf-8", errors="replace").strip()
    except Exception:
        return repr(data[:100])
