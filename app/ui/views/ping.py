"""Ping tool view – clean professional layout."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.services.network.diagnostics import DiagnosticsService
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class PingWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(self, target: str, count: int) -> None:
        super().__init__()
        self.target = target
        self.count = count
        self._svc = DiagnosticsService()

    def run(self) -> None:
        try:
            result = self._svc.ping(self.target, count=self.count)
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class PingView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker: PingWorker | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        title = QLabel(tr("title.ping"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        layout.addWidget(title)

        form = QHBoxLayout()
        form.setSpacing(10)

        form.addWidget(QLabel("Target"))
        self.target_edit = QLineEdit("127.0.0.1")
        self.target_edit.setPlaceholderText("IP address or hostname")
        self.target_edit.setMinimumWidth(220)
        form.addWidget(self.target_edit)

        form.addWidget(QLabel("Count"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 50)
        self.count_spin.setValue(4)
        self.count_spin.setFixedWidth(70)
        form.addWidget(self.count_spin)

        self.start_btn = QPushButton("Start Ping")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self._start_ping)
        form.addWidget(self.start_btn)

        self.stop_btn = QPushButton(tr("btn.stop"))
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_ping)
        form.addWidget(self.stop_btn)

        form.addStretch()
        layout.addLayout(form)

        self.summary = QLabel("")
        self.summary.setStyleSheet(
            "font-size: 13px; color: #a6adc8; padding: 8px 12px;"
            "background: #1e1e2e; border-radius: 8px; border: 1px solid #313244;"
        )
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Ping results will appear here...")
        layout.addWidget(self.output)

    def _start_ping(self) -> None:
        target = self.target_edit.text().strip()
        if not target:
            return
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.output.clear()
        self.summary.setText(f"Pinging {target} ...")
        self.output.append(f"$ ping {target}  (count={self.count_spin.value()})\n")

        self._worker = PingWorker(target, self.count_spin.value())
        self._worker.finished_ok.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _stop_ping(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait(1000)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.summary.setText("Cancelled")

    def _on_finished(self, result: dict) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

        ok = result.get("success", False)
        loss = result.get("packet_loss", 100)
        color = "#a6e3a1" if ok else "#f38ba8"
        self.summary.setText(
            f"<span style='color:{color};font-weight:600'>"
            f"{'SUCCESS' if ok else 'FAILED'}</span>  ·  "
            f"sent={result.get('packets_sent')}  recv={result.get('packets_received')}  "
            f"loss={loss}%  ·  "
            f"RTT min/avg/max = {result.get('rtt_min')} / {result.get('rtt_avg')} / {result.get('rtt_max')} ms"
        )

        lines = [
            f"Target           : {result.get('target')}",
            f"Packets sent     : {result.get('packets_sent')}",
            f"Packets received : {result.get('packets_received')}",
            f"Packet loss      : {loss} %",
            f"RTT min / avg / max : {result.get('rtt_min')} / {result.get('rtt_avg')} / {result.get('rtt_max')} ms",
            f"Success          : {ok}",
            "",
            "--- Raw output ---",
            result.get("raw", ""),
        ]
        self.output.setPlainText("\n".join(str(x) for x in lines))
        logger.info("Ping finished: %s success=%s", result.get("target"), ok)

    def _on_failed(self, msg: str) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.summary.setText(f"<span style='color:#f38ba8'>ERROR</span>  ·  {msg}")
        self.output.append(f"Error: {msg}")
