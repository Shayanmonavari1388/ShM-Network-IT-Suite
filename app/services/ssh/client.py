"""SSH via paramiko – password or key. Safe host-key policy by default."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    import paramiko
    HAS_PARAMIKO = True
except ImportError:
    HAS_PARAMIKO = False
    paramiko = None  # type: ignore


@dataclass
class SSHResult:
    success: bool = False
    stdout: str = ""
    stderr: str = ""
    exit_code: Optional[int] = None
    error: str = ""
    elapsed_ms: float = 0.0


@dataclass
class SSHSessionInfo:
    host: str
    port: int = 22
    username: str = ""
    connected: bool = False
    banner: str = ""
    error: str = ""


def _make_client(allow_unknown_host: bool):
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    try:
        client.load_host_keys(str(Path.home() / ".ssh" / "known_hosts"))
    except Exception:
        pass
    if allow_unknown_host:
        client.set_missing_host_key_policy(paramiko.WarningPolicy())
    else:
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
    return client


class SSHService:
    @staticmethod
    def available() -> bool:
        return HAS_PARAMIKO

    def test_connect(
        self,
        host: str,
        port: int = 22,
        username: str = "",
        password: str = "",
        key_path: str = "",
        timeout: float = 10.0,
        allow_unknown_host: bool = False,
    ) -> SSHSessionInfo:
        info = SSHSessionInfo(host=host, port=port, username=username)
        if not HAS_PARAMIKO:
            info.error = "paramiko not installed. Run: pip install paramiko"
            return info
        client = _make_client(allow_unknown_host)
        try:
            kwargs = {
                "hostname": host,
                "port": port,
                "username": username or None,
                "timeout": timeout,
                "allow_agent": False,
                "look_for_keys": False,
            }
            if key_path:
                kwargs["key_filename"] = key_path
            elif password:
                kwargs["password"] = password
            client.connect(**kwargs)
            transport = client.get_transport()
            info.banner = (transport.get_banner() or b"").decode("utf-8", errors="replace") if transport else ""
            info.connected = True
            client.close()
        except Exception as exc:
            info.error = str(exc)
            info.connected = False
            logger.debug("SSH connect %s failed", host)
        return info

    def exec_command(
        self,
        host: str,
        command: str,
        port: int = 22,
        username: str = "",
        password: str = "",
        key_path: str = "",
        timeout: float = 30.0,
        allow_unknown_host: bool = False,
    ) -> SSHResult:
        result = SSHResult()
        if not HAS_PARAMIKO:
            result.error = "paramiko not installed. Run: pip install paramiko"
            return result
        if not command.strip():
            result.error = "Empty command"
            return result

        t0 = time.perf_counter()
        client = _make_client(allow_unknown_host)
        try:
            kwargs = {
                "hostname": host,
                "port": port,
                "username": username or None,
                "timeout": min(timeout, 15.0),
                "allow_agent": False,
                "look_for_keys": False,
            }
            if key_path:
                kwargs["key_filename"] = key_path
            elif password:
                kwargs["password"] = password
            client.connect(**kwargs)
            _stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
            result.stdout = stdout.read().decode("utf-8", errors="replace")
            result.stderr = stderr.read().decode("utf-8", errors="replace")
            result.exit_code = stdout.channel.recv_exit_status()
            result.success = result.exit_code == 0
            client.close()
        except Exception as exc:
            result.error = str(exc)
            result.success = False
            logger.debug("SSH exec on %s failed", host)
        result.elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return result


    def admin_snapshot(
        self,
        host: str,
        port: int = 22,
        username: str = "",
        password: str = "",
        key_path: str = "",
        allow_unknown_host: bool = False,
    ) -> SSHResult:
        """Run a batch of read-only admin commands; real stdout only."""
        cmds = [
            "uname -a",
            "hostnamectl 2>/dev/null || hostname",
            "uptime",
            "free -h 2>/dev/null || true",
            "df -h",
            "ip -br a 2>/dev/null || ifconfig 2>/dev/null || true",
            "ss -tlnp 2>/dev/null | head -40 || netstat -tlnp 2>/dev/null | head -40 || true",
        ]
        script = " && echo '---' && ".join(cmds)
        return self.exec_command(
            host=host,
            command=script,
            port=port,
            username=username,
            password=password,
            key_path=key_path,
            timeout=60.0,
            allow_unknown_host=allow_unknown_host,
        )

    def service_status(
        self,
        host: str,
        service: str,
        port: int = 22,
        username: str = "",
        password: str = "",
        key_path: str = "",
        allow_unknown_host: bool = False,
    ) -> SSHResult:
        svc = "".join(c for c in service if c.isalnum() or c in "._-@")
        return self.exec_command(
            host=host,
            command=f"systemctl status {svc} --no-pager -l 2>&1 | head -40",
            port=port,
            username=username,
            password=password,
            key_path=key_path,
            timeout=30.0,
            allow_unknown_host=allow_unknown_host,
        )
