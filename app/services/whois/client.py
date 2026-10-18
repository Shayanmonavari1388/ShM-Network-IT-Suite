"""WHOIS over TCP 43. No third-party API."""

from __future__ import annotations

import socket
from dataclasses import dataclass


@dataclass
class WhoisResult:
    query: str
    server: str = ""
    text: str = ""
    error: str = ""
    ok: bool = False


_TLD_SERVERS = {
    "com": "whois.verisign-grs.com",
    "net": "whois.verisign-grs.com",
    "org": "whois.pir.org",
    "io": "whois.nic.io",
    "dev": "whois.nic.google",
    "ir": "whois.nic.ir",
}


class WhoisClient:
    def query(self, name: str, timeout: float = 10.0) -> WhoisResult:
        name = (name or "").strip().lower()
        out = WhoisResult(query=name)
        if not name:
            out.error = "empty"
            return out
        # IP vs domain
        if all(c.isdigit() or c == "." for c in name):
            server = "whois.arin.net"
        else:
            tld = name.rsplit(".", 1)[-1]
            server = _TLD_SERVERS.get(tld, "whois.iana.org")
        out.server = server
        try:
            raw = self._ask(server, name, timeout)
            # follow referral once
            ref = None
            for line in raw.splitlines():
                low = line.lower().strip()
                if low.startswith("whois server:"):
                    ref = line.split(":", 1)[1].strip()
                    break
                if low.startswith("registrar whois server:"):
                    ref = line.split(":", 1)[1].strip()
                    break
            if ref and ref != server:
                out.server = ref
                raw = self._ask(ref, name, timeout)
            out.text = raw
            out.ok = bool(raw.strip())
        except Exception as exc:
            out.error = str(exc)
        return out

    def _ask(self, server: str, query: str, timeout: float) -> str:
        with socket.create_connection((server, 43), timeout=timeout) as s:
            s.sendall((query + "\r\n").encode())
            chunks = []
            while True:
                buf = s.recv(4096)
                if not buf:
                    break
                chunks.append(buf)
        return b"".join(chunks).decode("utf-8", errors="replace")
