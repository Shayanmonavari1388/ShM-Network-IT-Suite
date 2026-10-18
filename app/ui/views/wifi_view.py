"""Wi-Fi Analyzer view – clean layout, no ugly label backgrounds."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QHeaderView, QFrame, QGridLayout,
)

from app.services.wifi import WiFiService
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class ScanWorker(QThread):
    finished_ok = Signal(list, str)
    failed = Signal(str)

    def run(self) -> None:
        try:
            svc = WiFiService()
            adapters = svc.list_adapters()
            aps, status = svc.scan()
            info = status
            if adapters:
                info = f"{status} | adapters: " + ", ".join(a.name for a in adapters)
            self.finished_ok.emit(aps, info)
        except Exception as exc:
            self.failed.emit(str(exc))


def _kv_row(key: str, value_label: QLabel) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(12)
    k = QLabel(key)
    k.setFixedWidth(80)
    k.setStyleSheet("color: #a6adc8; background: transparent; border: none; font-size: 12px;")
    value_label.setStyleSheet("color: #cdd6f4; background: transparent; border: none; font-size: 13px;")
    row.addWidget(k)
    row.addWidget(value_label, 1)
    return row


class WiFiView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._svc = WiFiService()
        self._worker: ScanWorker | None = None
        self._build()
        self._refresh_current()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        title = QLabel(tr("title.wifi"))
        title.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;"
        )
        layout.addWidget(title)

        # Current connection card
        card = QFrame()
        card.setObjectName("wifiCard")
        card.setStyleSheet(
            "QFrame#wifiCard {"
            "  background-color: #1e1e2e;"
            "  border: 1px solid #313244;"
            "  border-radius: 10px;"
            "}"
        )
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(16, 14, 16, 14)
        card_lay.setSpacing(8)

        card_title = QLabel("Current Connection")
        card_title.setStyleSheet(
            "font-size: 11px; font-weight: 600; color: #a6adc8; letter-spacing: 0.5px;"
            "background: transparent; border: none;"
        )
        card_lay.addWidget(card_title)

        self.cur_ssid = QLabel("—")
        self.cur_bssid = QLabel("—")
        self.cur_signal = QLabel("—")
        self.cur_channel = QLabel("—")
        self.cur_state = QLabel("—")

        card_lay.addLayout(_kv_row("SSID", self.cur_ssid))
        card_lay.addLayout(_kv_row("BSSID", self.cur_bssid))
        card_lay.addLayout(_kv_row("Signal", self.cur_signal))
        card_lay.addLayout(_kv_row("Channel", self.cur_channel))
        card_lay.addLayout(_kv_row("State", self.cur_state))
        layout.addWidget(card)

        # Actions
        row = QHBoxLayout()
        self.scan_btn = QPushButton("Scan Nearby Networks")
        self.scan_btn.setObjectName("primaryBtn")
        self.scan_btn.clicked.connect(self._scan)
        row.addWidget(self.scan_btn)
        refresh_btn = QPushButton("Refresh Current")
        refresh_btn.clicked.connect(self._refresh_current)
        row.addWidget(refresh_btn)
        row.addStretch()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #6c7086; background: transparent; border: none;")
        row.addWidget(self.count_label)
        layout.addLayout(row)

        # Table
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["SSID", "BSSID", "Signal", "Channel", "Band", "Security", "Radio"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.setColumnWidth(0, 160)
        self.table.setColumnWidth(1, 140)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)

        note = QLabel(
            "Uses OS tools only (netsh wlan / nmcli / iw). "
            "On Windows, run as a user with Wi-Fi access. Some policies may block scans."
        )
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        note.setWordWrap(True)
        layout.addWidget(note)

    def _refresh_current(self) -> None:
        try:
            conn = self._svc.current()
            if conn and conn.ssid:
                self.cur_ssid.setText(conn.ssid)
                self.cur_bssid.setText(conn.bssid or "—")
                self.cur_signal.setText(f"{conn.signal}%" if conn.signal is not None else "—")
                self.cur_channel.setText(str(conn.channel) if conn.channel else "—")
                self.cur_state.setText(conn.state or "—")
            else:
                adapters = self._svc.list_adapters()
                if adapters:
                    names = ", ".join(a.name for a in adapters)
                    self.cur_ssid.setText(f"Not associated (adapter: {names})")
                    self.cur_state.setText(adapters[0].state or "disconnected")
                else:
                    self.cur_ssid.setText("No Wi-Fi adapter detected")
                    self.cur_state.setText("—")
                self.cur_bssid.setText("—")
                self.cur_signal.setText("—")
                self.cur_channel.setText("—")
        except Exception as exc:
            logger.debug("Current Wi-Fi refresh: %s", exc)

    def _scan(self) -> None:
        self.scan_btn.setEnabled(False)
        self.count_label.setText("Scanning…")
        self._worker = ScanWorker()
        self._worker.finished_ok.connect(self._on_scan)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _on_scan(self, aps: list, status: str = "") -> None:
        self.scan_btn.setEnabled(True)
        self.table.setRowCount(0)
        for ap in aps:
            row = self.table.rowCount()
            self.table.insertRow(row)
            sig = ""
            if ap.signal is not None:
                sig = f"{ap.signal}%"
            elif ap.signal_dbm is not None:
                sig = f"{ap.signal_dbm} dBm"
            vals = [
                ap.ssid, ap.bssid, sig,
                str(ap.channel) if ap.channel else "—",
                ap.band, ap.security or ap.encryption, ap.radio,
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if c == 2 and ap.signal is not None:
                    if ap.signal >= 70:
                        item.setForeground(QColor("#a6e3a1"))
                    elif ap.signal >= 40:
                        item.setForeground(QColor("#f9e2af"))
                    else:
                        item.setForeground(QColor("#f38ba8"))
                self.table.setItem(row, c, item)
        msg = f"{len(aps)} access point(s)"
        if status:
            msg += f"  ·  {status}"
        self.count_label.setText(msg)

    def _on_fail(self, msg: str) -> None:
        self.scan_btn.setEnabled(True)
        self.count_label.setText(f"Error: {msg}")
