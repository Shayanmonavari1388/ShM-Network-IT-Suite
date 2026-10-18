"""Host Inventory – list, export, monitor check."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QMessageBox, QComboBox,
)

from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class _Worker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, fn) -> None:
        super().__init__()
        self._fn = fn

    def run(self) -> None:
        try:
            self.finished_ok.emit(self._fn())
        except Exception as exc:
            self.failed.emit(str(exc))


class InventoryView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        self._rows = []
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel(tr("title.inventory"))
        title.setStyleSheet("font-size: 20px; font-weight: 800; color: #f1f5f9;")
        layout.addWidget(title)

        bar = QHBoxLayout()
        self.btn = QPushButton(tr("btn.refresh"))
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self.refresh)
        bar.addWidget(self.btn)
        self.alert_btn = QPushButton(tr("btn.check"))
        self.alert_btn.clicked.connect(self.check_alerts)
        bar.addWidget(self.alert_btn)
        bar.addWidget(QLabel(tr("label.export")))
        self.fmt = QComboBox()
        self.fmt.addItems(["csv", "json", "markdown"])
        bar.addWidget(self.fmt)
        self.exp_btn = QPushButton(tr("btn.export"))
        self.exp_btn.clicked.connect(self.export)
        bar.addWidget(self.exp_btn)
        bar.addStretch()
        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #94a3b8;")
        bar.addWidget(self.meta)
        layout.addLayout(bar)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [tr("label.ip"), tr("hdr.hostname"), "MAC", tr("hdr.vendor"), tr("hdr.status"), tr("hdr.latency"), tr("hdr.last_seen")]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        def work():
            from app.services.inventory import InventoryService
            return InventoryService().list_hosts()

        self.btn.setEnabled(False)
        self._w = _Worker(work)
        self._w.finished_ok.connect(self._fill)
        self._w.failed.connect(lambda m: (self.btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _fill(self, rows: list) -> None:
        self.btn.setEnabled(True)
        self._rows = rows
        self.table.setRowCount(0)
        for r in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            vals = [
                r.get("ip", ""), r.get("hostname", ""), r.get("mac", ""),
                r.get("vendor", ""), r.get("status", ""),
                str(r.get("latency_ms") or ""), (r.get("last_seen") or "")[:19],
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if c == 4:
                    st = str(v).lower()
                    if st == "online":
                        item.setForeground(QColor("#4ade80"))
                    elif st == "offline":
                        item.setForeground(QColor("#f43f5e"))
                self.table.setItem(row, c, item)
        self.meta.setText(f"{len(rows)} host(s)")

    def export(self) -> None:
        if not self._rows:
            QMessageBox.information(self, "Export", "No data")
            return
        from app.services.export import DataExporter
        exp = DataExporter()
        fmt = self.fmt.currentText()
        if fmt == "csv":
            path = exp.export_csv("inventory", self._rows)
        elif fmt == "json":
            path = exp.export_json("inventory", self._rows)
        else:
            path = exp.export_markdown("inventory", "Host Inventory", self._rows)
        QMessageBox.information(self, "Export", f"Saved:\n{path}")

    def check_alerts(self) -> None:
        if not self._rows:
            return
        self.alert_btn.setEnabled(False)
        self.meta.setText("Checking…")

        def work():
            from app.services.alerts import HostAlertEngine
            return HostAlertEngine().check_hosts(self._rows[:30])  # limit for responsiveness

        self._w = _Worker(work)
        self._w.finished_ok.connect(self._on_alerts)
        self._w.failed.connect(lambda m: (self.alert_btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _on_alerts(self, alerts: list) -> None:
        self.alert_btn.setEnabled(True)
        if not alerts:
            self.meta.setText("All checked hosts reachable")
            return
        msg = "\n".join(f"[{a.severity}] {a.message}" for a in alerts[:20])
        self.meta.setText(f"{len(alerts)} alert(s)")
        QMessageBox.warning(self, "Reachability", msg)
