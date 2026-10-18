"""Services view – non-blocking."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QLineEdit, QComboBox,
)

from app.services.system import ServiceManager
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class ServicesWorker(QThread):
    finished_ok = Signal(list)
    failed = Signal(str)

    def run(self) -> None:
        try:
            self.finished_ok.emit(ServiceManager().list_services())
        except Exception as exc:
            self.failed.emit(str(exc))


class ServicesView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker: ServicesWorker | None = None
        self._all = []
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel(tr("title.services"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
        layout.addWidget(title)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Filter"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("name…")
        self.filter_edit.setFixedWidth(180)
        self.filter_edit.textChanged.connect(self._apply_filter)
        bar.addWidget(self.filter_edit)
        bar.addWidget(QLabel("Status"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["all", "running", "stopped"])
        self.status_combo.currentTextChanged.connect(self._apply_filter)
        bar.addWidget(self.status_combo)
        self.btn = QPushButton(tr("btn.refresh"))
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self.refresh)
        bar.addWidget(self.btn)
        bar.addStretch()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #6c7086; background: transparent;")
        bar.addWidget(self.count_label)
        layout.addLayout(bar)

        note = QLabel("Read-only listing. Start/Stop requires admin (later phase).")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        layout.addWidget(note)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Name", "Display Name", "Status", "Start Type"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 180)
        self.table.setColumnWidth(1, 240)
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
        self._worker = ServicesWorker()
        self._worker.finished_ok.connect(self._on_data)
        self._worker.failed.connect(lambda m: (self.btn.setEnabled(True), self.count_label.setText(f"Error: {m}")))
        self._worker.start()

    def _on_data(self, services: list) -> None:
        self.btn.setEnabled(True)
        self._all = services
        self._apply_filter()

    def _apply_filter(self) -> None:
        filt = self.filter_edit.text().strip().lower()
        status = self.status_combo.currentText()
        rows = self._all
        if filt:
            rows = [s for s in rows if filt in s.name.lower() or filt in (s.display_name or "").lower()]
        if status != "all":
            rows = [s for s in rows if s.status == status]
        self.table.setRowCount(0)
        for s in rows[:500]:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for c, v in enumerate([s.name, s.display_name, s.status, s.start_type]):
                item = QTableWidgetItem(v)
                if c == 2 and s.status == "running":
                    item.setForeground(QColor("#a6e3a1"))
                elif c == 2 and s.status == "stopped":
                    item.setForeground(QColor("#6c7086"))
                self.table.setItem(row, c, item)
        self.count_label.setText(f"{len(rows)} service(s)")
