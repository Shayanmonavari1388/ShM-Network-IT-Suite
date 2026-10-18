"""HTTP Client view – async requests."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox, QTextEdit,
    QVBoxLayout, QWidget, QCheckBox, QSpinBox,
)

from app.services.http import HttpClient
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class HttpWorker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, method, url, headers, body, timeout, verify) -> None:
        super().__init__()
        self.method, self.url, self.headers, self.body = method, url, headers, body
        self.timeout, self.verify = timeout, verify

    def run(self) -> None:
        try:
            r = HttpClient().request(
                self.method, self.url, headers=self.headers,
                body=self.body or None, timeout=self.timeout, verify_tls=self.verify,
            )
            self.finished_ok.emit(r)
        except Exception as exc:
            self.failed.emit(str(exc))


class HttpView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        title = QLabel(tr("title.http"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
        layout.addWidget(title)

        row = QHBoxLayout()
        self.method = QComboBox()
        self.method.addItems(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
        self.method.setFixedWidth(100)
        row.addWidget(self.method)
        self.url = QLineEdit("https://httpbin.org/get")
        row.addWidget(self.url, 1)
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.clicked.connect(self._send)
        row.addWidget(self.send_btn)
        layout.addLayout(row)

        opts = QHBoxLayout()
        opts.addWidget(QLabel("Timeout"))
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 120)
        self.timeout.setValue(15)
        opts.addWidget(self.timeout)
        self.verify = QCheckBox("Verify TLS")
        self.verify.setChecked(True)
        opts.addWidget(self.verify)
        opts.addStretch()
        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent;")
        opts.addWidget(self.meta)
        layout.addLayout(opts)

        layout.addWidget(QLabel("Headers (Key: Value per line)"))
        self.headers = QTextEdit()
        self.headers.setMaximumHeight(80)
        self.headers.setPlaceholderText("Accept: application/json\nUser-Agent: ShM-Suite")
        layout.addWidget(self.headers)

        layout.addWidget(QLabel("Body"))
        self.body = QTextEdit()
        self.body.setMaximumHeight(100)
        self.body.setPlaceholderText('{"key": "value"}')
        layout.addWidget(self.body)

        layout.addWidget(QLabel("Response"))
        self.response = QTextEdit()
        self.response.setReadOnly(True)
        layout.addWidget(self.response)

    def _parse_headers(self) -> dict:
        h = {}
        for line in self.headers.toPlainText().splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                h[k.strip()] = v.strip()
        return h

    def _send(self) -> None:
        url = self.url.text().strip()
        if not url:
            return
        self.send_btn.setEnabled(False)
        self.meta.setText("Sending…")
        self._worker = HttpWorker(
            self.method.currentText(), url, self._parse_headers(),
            self.body.toPlainText(), float(self.timeout.value()), self.verify.isChecked(),
        )
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(lambda m: (self.send_btn.setEnabled(True), self.meta.setText(m)))
        self._worker.start()

    def _on_done(self, r) -> None:
        self.send_btn.setEnabled(True)
        color = "#a6e3a1" if r.ok else "#f38ba8"
        self.meta.setText(
            f'<span style="color:{color}">{r.status_code} {r.reason}</span>  ·  '
            f'{r.elapsed_ms} ms  ·  {r.body_bytes} bytes'
        )
        if r.error:
            self.response.setPlainText(f"ERROR: {r.error}")
            return
        lines = [f"URL: {r.url}", f"Status: {r.status_code} {r.reason}", f"Time: {r.elapsed_ms} ms", ""]
        lines.append("── Headers ──")
        for k, v in r.headers.items():
            lines.append(f"{k}: {v}")
        if r.redirect_chain:
            lines.append("")
            lines.append("── Redirects ──")
            lines.extend(r.redirect_chain)
        lines.append("")
        lines.append("── Body ──")
        lines.append(r.body[:100000])
        self.response.setPlainText("\n".join(lines))
