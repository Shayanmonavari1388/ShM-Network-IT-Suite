"""SFTP remote file management via paramiko – real operations only."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from app.core.logging import get_logger
from app.services.ssh.client import HAS_PARAMIKO, _make_client

logger = get_logger(__name__)


@dataclass
class RemoteEntry:
    name: str
    path: str
    is_dir: bool
    size: int = 0
    mode: str = ""
    mtime: float = 0.0


@dataclass
class SftpResult:
    success: bool = False
    entries: List[RemoteEntry] = field(default_factory=list)
    text: str = ""
    error: str = ""
    path: str = ""


class SftpManager:
    def _connect(
        self,
        host: str,
        port: int,
        username: str,
        password: str = "",
        key_path: str = "",
        allow_unknown_host: bool = True,
        timeout: float = 20.0,
    ):
        if not HAS_PARAMIKO:
            raise RuntimeError("paramiko not installed (should be in requirements)")
        client = _make_client(allow_unknown_host)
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
        return client

    def listdir(self, host: str, path: str = ".", **cred) -> SftpResult:
        r = SftpResult(path=path)
        try:
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            path = path or "."
            entries: List[RemoteEntry] = []
            for attr in sftp.listdir_attr(path):
                name = attr.filename
                full = path.rstrip("/") + "/" + name if path not in (".", "") else name
                is_dir = stat.S_ISDIR(attr.st_mode) if attr.st_mode else False
                mode = stat.filemode(attr.st_mode) if attr.st_mode else ""
                entries.append(
                    RemoteEntry(
                        name=name,
                        path=full,
                        is_dir=is_dir,
                        size=attr.st_size or 0,
                        mode=mode,
                        mtime=float(attr.st_mtime or 0),
                    )
                )
            entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
            r.entries = entries
            r.success = True
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
            logger.debug("sftp listdir: %s", exc)
        return r

    def mkdir(self, host: str, path: str, **cred) -> SftpResult:
        r = SftpResult(path=path)
        try:
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            sftp.mkdir(path)
            r.success = True
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
        return r

    def remove(self, host: str, path: str, is_dir: bool = False, **cred) -> SftpResult:
        r = SftpResult(path=path)
        try:
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            if is_dir:
                sftp.rmdir(path)
            else:
                sftp.remove(path)
            r.success = True
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
        return r

    def download(self, host: str, remote: str, local: str, **cred) -> SftpResult:
        r = SftpResult(path=remote)
        try:
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            sftp.get(remote, local)
            r.success = True
            r.text = local
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
        return r

    def upload(self, host: str, local: str, remote: str, **cred) -> SftpResult:
        r = SftpResult(path=remote)
        try:
            if not os.path.isfile(local):
                r.error = f"Local file not found: {local}"
                return r
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            sftp.put(local, remote)
            r.success = True
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
        return r

    def read_text(self, host: str, path: str, max_bytes: int = 512_000, **cred) -> SftpResult:
        r = SftpResult(path=path)
        try:
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            with sftp.open(path, "r") as f:
                data = f.read(max_bytes)
            if isinstance(data, bytes):
                r.text = data.decode("utf-8", errors="replace")
            else:
                r.text = str(data)
            r.success = True
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
        return r

    def write_text(self, host: str, path: str, content: str, **cred) -> SftpResult:
        r = SftpResult(path=path)
        try:
            client = self._connect(host, **{k: cred[k] for k in ("port", "username", "password", "key_path", "allow_unknown_host") if k in cred})
            sftp = client.open_sftp()
            with sftp.open(path, "w") as f:
                f.write(content)
            r.success = True
            sftp.close()
            client.close()
        except Exception as exc:
            r.error = str(exc)
        return r
