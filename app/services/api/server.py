"""Minimal local HTTP API (stdlib) for status/health – bind localhost only."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

from app.core.logging import get_logger
from app.core.version import __version__

logger = get_logger(__name__)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quieter
        logger.debug("API %s", fmt % args)

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path in ("/", "/health"):
            self._json(200, {"status": "ok", "app": "Sh.M Network & IT Suite", "version": __version__})
        elif self.path == "/api/v1/system":
            try:
                from app.services.system import SystemInfoService
                self._json(200, SystemInfoService().get_summary())
            except Exception as exc:
                self._json(500, {"error": str(exc)})
        else:
            self._json(404, {"error": "not found"})


class LocalAPIServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 8765) -> None:
        # Never bind all interfaces – local control plane only
        self.host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
        self.port = port
        self._httpd: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> str:
        if self.running:
            return f"Already running on http://{self.host}:{self.port}"
        self._httpd = HTTPServer((self.host, self.port), _Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        msg = f"API listening on http://{self.host}:{self.port}"
        logger.info(msg)
        return msg

    def stop(self) -> str:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd = None
            self._thread = None
            return "API stopped"
        return "API was not running"
