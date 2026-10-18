"""Authorized TCP port scan UI – confirmation + async + cancel."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QCheckBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QProgressBar,
    QMessageBox, QComboBox,
)

from app.services.ports import PortScanner, COMMON_PORTS
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


def _parse_ports(text: str, profile: str) -> list[int]:
    if profile == "common":
        return list(COMMON_PORTS)
    if profile == "top100":
        # extended common set
        extra = list(range(1, 1025))
        return sorted(set(COMMON_PORTS + extra))[:100] if False else list(range(1, 101))  # noqa - use 1-100 for top100 simple
    # custom
    ports = []
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
            ports.extend(range(min(lo, hi), max(lo, hi) + 1))
        else:
            ports.append(int(part))
    return ports


class ScanWorker(QThread):
    progress = Signal(float, int)
    finished_ok = Signal(list)
    failed = Signal(str)

    def __init__(self, host: str, ports: list, timeout: float, workers: int, rate: int, banners: bool) -> None:
        super().__init__()
        self.host = host
        self.ports = ports
        self.timeout = timeout
        self.workers = workers
        self.rate = rate
        self.banners = banners
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            scanner = PortScanner()
            results = scanner.scan(
                self.host,
                self.ports,
                timeout=self.timeout,
                max_workers=self.workers,
                rate_per_sec=self.rate,
                grab_banners=self.banners,
                progress_cb=lambda p, port: self.progress.emit(p, port),
                cancel_check=lambda: self._cancel,
            )
            self.finished_ok.emit(results)
        except Exception as exc:
            self.failed.emit(str(exc))


class PortScanView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker: ScanWorker | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel(tr("title.portscan"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
        layout.addWidget(title)

        warn = QLabel(
            "⚠ Only scan systems you own or are explicitly authorized to test. "
            "Unauthorized scanning may be illegal."
        )
        warn.setStyleSheet(
            "color: #f9e2af; background: #1e1e2e; border: 1px solid #45475a; "
            "border-radius: 8px; padding: 10px; font-size: 12px;"
        )
        warn.setWordWrap(True)
        layout.addWidget(warn)

        form = QHBoxLayout()
        form.addWidget(QLabel("Target"))
        self.host_edit = QLineEdit("127.0.0.1")
        self.host_edit.setFixedWidth(160)
        form.addWidget(self.host_edit)

        form.addWidget(QLabel("Profile"))
        self.profile = QComboBox()
        self.profile.addItems(["common", "custom", "1-100"])
        form.addWidget(self.profile)

        form.addWidget(QLabel("Ports"))
        self.ports_edit = QLineEdit("22,80,443,3389,8080")
        self.ports_edit.setMinimumWidth(160)
        form.addWidget(self.ports_edit)

        form.addWidget(QLabel("Timeout"))
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 10)
        self.timeout.setValue(1)
        form.addWidget(self.timeout)

        self.banner_cb = QCheckBox("Banners")
        form.addWidget(self.banner_cb)
        layout.addLayout(form)

        row = QHBoxLayout()
        self.start_btn = QPushButton("Start Scan")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self._start)
        row.addWidget(self.start_btn)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel)
        row.addWidget(self.cancel_btn)
        row.addStretch()
        self.status = QLabel("")
        self.status.setStyleSheet("color: #a6adc8; background: transparent;")
        row.addWidget(self.status)
        layout.addLayout(row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Port", "State", "Service", "Latency ms", "Banner", "Host"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)

    def _ports_list(self) -> list[int]:
        prof = self.profile.currentText()
        if prof == "common":
            return list(COMMON_PORTS)
        if prof == "1-100":
            return list(range(1, 101))
        return _parse_ports(self.ports_edit.text(), "custom")

    def _start(self) -> None:
        host = self.host_edit.text().strip()
        if not host:
            return
        ports = self._ports_list()
        if not ports:
            QMessageBox.warning(self, "Ports", "No valid ports.")
            return
        if len(ports) > 2000:
            QMessageBox.warning(self, "Limit", "Max 2000 ports per scan in this version.")
            return

        # Authorization confirmation
        reply = QMessageBox.question(
            self,
            "Authorization required",
            f"You are about to TCP-scan:\n\n  Host: {host}\n  Ports: {len(ports)}\n\n"
            "Confirm you are authorized to test this target.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress.setValue(0)
        self.table.setRowCount(0)
        self.status.setText(f"Scanning {host}…")

        self._worker = ScanWorker(
            host, ports,
            timeout=float(self.timeout.value()),
            workers=48,
            rate=150,
            banners=self.banner_cb.isChecked(),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _cancel(self) -> None:
        if self._worker:
            self._worker.cancel()
        self.status.setText("Cancelling…")

    def _on_progress(self, pct: float, port: int) -> None:
        self.progress.setValue(int(pct * 100))
        self.status.setText(f"Scanning… port {port}")

    def _on_done(self, results: list) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress.setValue(100)
        open_ports = [r for r in results if r.state == "open"]
        self.table.setRowCount(0)
        # show open first
        ordered = open_ports + [r for r in results if r.state != "open"]
        for r in ordered[:500]:
            if r.state != "open" and self.table.rowCount() > len(open_ports) + 20:
                break  # don't flood table with closed
            row = self.table.rowCount()
            self.table.insertRow(row)
            vals = [str(r.port), r.state, r.service, str(r.latency_ms or ""), r.banner[:60], r.host]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if c == 1 and r.state == "open":
                    item.setForeground(QColor("#a6e3a1"))
                self.table.setItem(row, c, item)
        self.status.setText(f"Done – {len(open_ports)} open / {len(results)} probed")

    def _on_fail(self, msg: str) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.status.setText(f"Error: {msg}")
