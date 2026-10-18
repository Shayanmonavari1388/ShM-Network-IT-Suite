"""Network Discovery view – ARP + Ping Sweep."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView, QProgressBar,
    QSpinBox, QMessageBox,
)

from app.services.discovery import DiscoveryService, DiscoveredHost
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class SweepWorker(QThread):
    progress = Signal(float, str)
    finished_ok = Signal(list)
    failed = Signal(str)

    def __init__(self, cidr: str, timeout: float, workers: int) -> None:
        super().__init__()
        self.cidr = cidr
        self.timeout = timeout
        self.workers = workers
        self._cancel = False
        self._svc = DiscoveryService()

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            hosts = self._svc.ping_sweep(
                self.cidr,
                timeout=self.timeout,
                max_workers=self.workers,
                progress_cb=lambda p, ip: self.progress.emit(p, ip),
                cancel_check=lambda: self._cancel,
            )
            self.finished_ok.emit(hosts)
        except Exception as exc:
            self.failed.emit(str(exc))


class DiscoveryView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._svc = DiscoveryService()
        self._worker: SweepWorker | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel(tr("title.discovery"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        layout.addWidget(title)

        # ARP row
        arp_row = QHBoxLayout()
        arp_btn = QPushButton("Load ARP Table")
        arp_btn.setObjectName("primaryBtn")
        arp_btn.clicked.connect(self._load_arp)
        arp_row.addWidget(arp_btn)
        local_btn = QPushButton("Discover Local (ARP + Gateway)")
        local_btn.clicked.connect(self._discover_local)
        arp_row.addWidget(local_btn)
        arp_row.addStretch()
        layout.addLayout(arp_row)

        # Sweep row
        sweep = QHBoxLayout()
        sweep.addWidget(QLabel("CIDR"))
        self.cidr_edit = QLineEdit("192.168.1.0/24")
        self.cidr_edit.setFixedWidth(160)
        sweep.addWidget(self.cidr_edit)
        sweep.addWidget(QLabel("Timeout(s)"))
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(1, 5)
        self.timeout_spin.setValue(1)
        self.timeout_spin.setFixedWidth(50)
        sweep.addWidget(self.timeout_spin)
        self.sweep_btn = QPushButton("Ping Sweep")
        self.sweep_btn.setObjectName("primaryBtn")
        self.sweep_btn.clicked.connect(self._start_sweep)
        sweep.addWidget(self.sweep_btn)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel_sweep)
        sweep.addWidget(self.cancel_btn)
        sweep.addStretch()
        layout.addLayout(sweep)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        layout.addWidget(self.progress)

        self.status = QLabel("")
        self.status.setStyleSheet("color: #a6adc8; font-size: 12px;")
        layout.addWidget(self.status)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["IP", "Status", "MAC", "Vendor", "Hostname", "Latency (ms)", "Source"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.setColumnWidth(0, 130)
        self.table.setColumnWidth(2, 140)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)

    def _fill_table(self, hosts: list) -> None:
        self.table.setRowCount(0)
        for h in hosts:
            row = self.table.rowCount()
            self.table.insertRow(row)
            # OUI if known
            vendor = getattr(h, "vendor", None) or ""
            if not vendor and h.mac:
                try:
                    from app.services.oui import OuiLookup
                    vendor = OuiLookup().lookup(h.mac)
                except Exception:
                    vendor = ""
            vals = [
                h.ip,
                h.status,
                h.mac or "—",
                vendor or "—",
                h.hostname or "—",
                f"{h.latency_ms:.1f}" if h.latency_ms is not None else "—",
                h.source,
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if c == 1 and h.status == "online":
                    item.setForeground(QColor("#a6e3a1"))
                self.table.setItem(row, c, item)
        self.status.setText(f"{len(hosts)} host(s)")

    def _load_arp(self) -> None:
        try:
            hosts = self._svc.get_arp_table()
            self._fill_table(hosts)
            self.status.setText(f"ARP table: {len(hosts)} entries")
        except Exception as exc:
            QMessageBox.warning(self, "ARP Error", str(exc))

    def _discover_local(self) -> None:
        try:
            hosts = self._svc.discover_local()
            self._fill_table(hosts)
        except Exception as exp:
            QMessageBox.warning(self, "Discovery Error", str(exp))

    def _start_sweep(self) -> None:
        cidr = self.cidr_edit.text().strip()
        if not cidr:
            return
        self.sweep_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress.setValue(0)
        self.status.setText(f"Scanning {cidr} …")
        self._worker = SweepWorker(cidr, float(self.timeout_spin.value()), 48)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _cancel_sweep(self) -> None:
        if self._worker:
            self._worker.cancel()
        self.status.setText("Cancelling…")

    def _on_progress(self, pct: float, ip: str) -> None:
        self.progress.setValue(int(pct * 100))
        self.status.setText(f"Scanning… {ip}")

    def _on_done(self, hosts: list) -> None:
        self.sweep_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress.setValue(100)
        self._fill_table(hosts)
        self.status.setText(f"Sweep complete – {len(hosts)} online host(s)")

    def _on_fail(self, msg: str) -> None:
        self.sweep_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.status.setText(f"Error: {msg}")
        QMessageBox.warning(self, "Sweep Failed", msg)
