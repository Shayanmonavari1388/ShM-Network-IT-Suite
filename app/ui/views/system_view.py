"""System overview: disks, startup, summary."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QHeaderView, QTabWidget, QTextEdit,
)

from app.services.system import SystemInfoService
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class SystemView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._svc = SystemInfoService()
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("System")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        header.addWidget(title)
        header.addStretch()
        btn = QPushButton(tr("btn.refresh"))
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(self.refresh)
        header.addWidget(btn)
        layout.addLayout(header)

        tabs = QTabWidget()
        tabs.addTab(self._build_summary_tab(), "Summary")
        tabs.addTab(self._build_disks_tab(), "Disks")
        tabs.addTab(self._build_startup_tab(), "Startup")
        layout.addWidget(tabs)
        self._tabs = tabs
        self.refresh()

    def _build_summary_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.summary_text = QTextEdit()
        self.summary_text.setReadOnly(True)
        lay.addWidget(self.summary_text)
        return w

    def _build_disks_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.disk_table = QTableWidget(0, 6)
        self.disk_table.setHorizontalHeaderLabels(
            ["Device", "Mount", "FS", "Total GB", "Used GB", "Use %"]
        )
        self.disk_table.horizontalHeader().setStretchLastSection(True)
        self.disk_table.setAlternatingRowColors(True)
        self.disk_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.disk_table.verticalHeader().setVisible(False)
        self.disk_table.setShowGrid(False)
        lay.addWidget(self.disk_table)
        return w

    def _build_startup_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.startup_table = QTableWidget(0, 3)
        self.startup_table.setHorizontalHeaderLabels(["Name", "Command", "Location"])
        self.startup_table.horizontalHeader().setStretchLastSection(True)
        self.startup_table.setAlternatingRowColors(True)
        self.startup_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.startup_table.verticalHeader().setVisible(False)
        self.startup_table.setShowGrid(False)
        lay.addWidget(self.startup_table)
        return w

    def refresh(self) -> None:
        try:
            summary = self._svc.get_summary()
            boot = datetime.fromtimestamp(summary["boot_time"]).strftime("%Y-%m-%d %H:%M:%S")
            lines = [
                f"Hostname     : {summary['hostname']}",
                f"OS           : {summary['os']}",
                f"Architecture : {summary['arch']}",
                f"CPU cores    : {summary['cpu_count']}",
                f"CPU freq     : {summary['cpu_freq_mhz']} MHz" if summary.get("cpu_freq_mhz") else "CPU freq     : —",
                f"RAM          : {summary['ram_percent']}% of {summary['ram_total_gb']} GB",
                f"Boot time    : {boot}",
                f"Python       : {summary['python']}",
                f"Logged users : {', '.join(self._svc.get_users()) or '—'}",
            ]
            self.summary_text.setPlainText("\n".join(lines))

            disks = self._svc.get_disks()
            self.disk_table.setRowCount(0)
            for d in disks:
                row = self.disk_table.rowCount()
                self.disk_table.insertRow(row)
                vals = [d.device, d.mountpoint, d.fstype, f"{d.total_gb}", f"{d.used_gb}", f"{d.percent}"]
                for c, v in enumerate(vals):
                    item = QTableWidgetItem(v)
                    if c == 5 and d.percent > 90:
                        item.setForeground(QColor("#f38ba8"))
                    self.disk_table.setItem(row, c, item)

            startups = self._svc.get_startup_items()
            self.startup_table.setRowCount(0)
            for s in startups:
                row = self.startup_table.rowCount()
                self.startup_table.insertRow(row)
                for c, v in enumerate([s.name, s.command[:80], s.location]):
                    self.startup_table.setItem(row, c, QTableWidgetItem(v))
        except Exception as exc:
            logger.exception("System view refresh: %s", exp if False else exc)
            self.summary_text.setPlainText(f"Error: {exc}")
