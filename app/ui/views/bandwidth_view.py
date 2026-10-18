"""Per-NIC live bandwidth."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.services.bandwidth import BandwidthMonitor
from app.ui.i18n import tr


class BandwidthView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._mon = BandwidthMonitor()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._build()
        self._timer.start(1000)

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        title = QLabel(tr("title.bandwidth"))
        title.setStyleSheet("font-size: 20px; font-weight: 800; color: #f1f5f9;")
        layout.addWidget(title)
        bar = QHBoxLayout()
        self.live = QLabel("● LIVE")
        self.live.setStyleSheet("color: #4ade80; font-weight: 700;")
        bar.addWidget(self.live)
        pause = QPushButton(tr("btn.pause"))
        pause.clicked.connect(self._toggle)
        bar.addWidget(pause)
        bar.addStretch()
        layout.addLayout(bar)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([tr("hdr.interface"), "↓ MB/s", "↑ MB/s", "Total RX", "Total TX"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)
        self._pause_btn = pause
        self._tick()

    def _toggle(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.live.setText("● PAUSED")
            self.live.setStyleSheet("color: #fbbf24; font-weight: 700;")
            self._pause_btn.setText(tr("btn.resume"))
        else:
            self._timer.start(1000)
            self.live.setText("● LIVE")
            self.live.setStyleSheet("color: #4ade80; font-weight: 700;")
            self._pause_btn.setText(tr("btn.pause"))

    def _tick(self) -> None:
        try:
            rows = self._mon.sample()
            self.table.setRowCount(0)
            for r in rows[:20]:
                row = self.table.rowCount()
                self.table.insertRow(row)
                for c, v in enumerate([
                    r.name, f"{r.recv_mb_s:.3f}", f"{r.sent_mb_s:.3f}",
                    str(r.bytes_recv), str(r.bytes_sent),
                ]):
                    self.table.setItem(row, c, QTableWidgetItem(str(v)))
        except Exception:
            pass
