"""TLS / Certificate inspector – async."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)

from app.services.tls import TLSInspector
from app.core.logging import get_logger

logger = get_logger(__name__)


class TLSWorker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, host: str, port: int) -> None:
        super().__init__()
        self.host, self.port = host, port

    def run(self) -> None:
        try:
            self.finished_ok.emit(TLSInspector().inspect(self.host, self.port))
        except Exception as exc:
            self.failed.emit(str(exc))


class TLSView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel("TLS / Certificate")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
        layout.addWidget(title)

        row = QHBoxLayout()
        row.addWidget(QLabel("Host"))
        self.host = QLineEdit("google.com")
        row.addWidget(self.host)
        row.addWidget(QLabel("Port"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(443)
        row.addWidget(self.port)
        self.btn = QPushButton("Inspect")
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self._run)
        row.addWidget(self.btn)
        layout.addLayout(row)

        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent;")
        layout.addWidget(self.meta)

        self.out = QTextEdit()
        self.out.setReadOnly(True)
        layout.addWidget(self.out)

    def _run(self) -> None:
        host = self.host.text().strip()
        if not host:
            return
        self.btn.setEnabled(False)
        self.meta.setText("Connecting…")
        self._worker = TLSWorker(host, self.port.value())
        self._worker.finished_ok.connect(self._done)
        self._worker.failed.connect(lambda m: (self.btn.setEnabled(True), self.meta.setText(m)))
        self._worker.start()

    def _done(self, info) -> None:
        self.btn.setEnabled(True)
        if not info.ok:
            self.meta.setText(f"Failed: {info.error}")
            self.out.setPlainText(info.error)
            return
        days = info.days_remaining
        day_s = f"{days} days" if days is not None else "?"
        color = "#f38ba8" if days is not None and days < 14 else ("#f9e2af" if days is not None and days < 30 else "#a6e3a1")
        self.meta.setText(f'<span style="color:{color}">Expires in {day_s}</span>  ·  {info.tls_version}  ·  {info.cipher}')
        lines = [
            f"Host          : {info.host}:{info.port}",
            f"Subject       : {info.subject}",
            f"Issuer        : {info.issuer}",
            f"Serial        : {info.serial}",
            f"Not before    : {info.not_before}",
            f"Not after     : {info.not_after}",
            f"Days left     : {day_s}",
            f"TLS version   : {info.tls_version}",
            f"Cipher        : {info.cipher}",
            f"SHA-256       : {info.fingerprint_sha256}",
            f"SAN           : {', '.join(info.san[:20])}",
        ]
        self.out.setPlainText("\n".join(lines))
