"""Process list view – non-blocking refresh."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QComboBox, QLineEdit,
)

from app.services.system import ProcessService
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class ProcessWorker(QThread):
    finished_ok = Signal(list)
    failed = Signal(str)

    def __init__(self, sort_by: str) -> None:
        super().__init__()
        self.sort_by = sort_by

    def run(self) -> None:
        try:
            procs = ProcessService().list_processes(sort_by=self.sort_by)
            self.finished_ok.emit(procs)
        except Exception as exc:
            self.failed.emit(str(exc))


class ProcessesView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker: ProcessWorker | None = None
        self._all = []
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel(tr("title.processes"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
        layout.addWidget(title)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Sort"))
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["cpu", "memory", "name", "pid"])
        bar.addWidget(self.sort_combo)
        bar.addWidget(QLabel("Filter"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("name contains…")
        self.filter_edit.setFixedWidth(180)
        self.filter_edit.textChanged.connect(self._apply_filter)
        bar.addWidget(self.filter_edit)
        self.btn = QPushButton(tr("btn.refresh"))
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self.refresh)
        bar.addWidget(self.btn)
        bar.addStretch()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #6c7086; background: transparent;")
        bar.addWidget(self.count_label)
        layout.addLayout(bar)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["PID", "Name", "CPU %", "Mem %", "RSS (MB)", "User", "Status"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 70)
        self.table.setColumnWidth(1, 160)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)

    def refresh(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.btn.setEnabled(False)
        self.count_label.setText("Loading…")
        self._worker = ProcessWorker(self.sort_combo.currentText())
        self._worker.finished_ok.connect(self._on_data)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _on_data(self, procs: list) -> None:
        self.btn.setEnabled(True)
        self._all = procs
        self._apply_filter()

    def _on_fail(self, msg: str) -> None:
        self.btn.setEnabled(True)
        self.count_label.setText(f"Error: {msg}")

    def _apply_filter(self) -> None:
        filt = self.filter_edit.text().strip().lower()
        rows = self._all
        if filt:
            rows = [p for p in rows if filt in p.name.lower()]
        self.table.setRowCount(0)
        for p in rows[:200]:
            row = self.table.rowCount()
            self.table.insertRow(row)
            vals = [
                str(p.pid), p.name, f"{p.cpu_percent:.1f}",
                f"{p.memory_percent:.1f}", f"{p.memory_rss_mb:.1f}",
                p.username, p.status,
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if c == 2 and p.cpu_percent > 50:
                    item.setForeground(QColor("#f38ba8"))
                self.table.setItem(row, c, item)
        self.count_label.setText(f"showing {min(len(rows), 200)} / {len(rows)}")
