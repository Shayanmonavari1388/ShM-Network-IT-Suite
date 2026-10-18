"""Network tools: ARP table, Public IP, DNS cache – real data only."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class _Worker(QThread):
    ok = Signal(object)
    fail = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def run(self):
        try:
            self.ok.emit(self._fn())
        except Exception as e:
            self.fail.emit(str(e))


class NetToolsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        title = QLabel(tr("title.nettools") if False else "Network Tools")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        lay.addWidget(title)

        tabs = QTabWidget()
        # Public IP
        pub = QWidget()
        pl = QVBoxLayout(pub)
        row = QHBoxLayout()
        self.btn_ip = QPushButton(tr("btn.refresh"))
        self.btn_ip.setObjectName("primaryBtn")
        self.btn_ip.clicked.connect(self._load_ip)
        row.addWidget(self.btn_ip)
        row.addStretch()
        pl.addLayout(row)
        self.ip_out = QTextEdit()
        self.ip_out.setReadOnly(True)
        pl.addWidget(self.ip_out)
        tabs.addTab(pub, "Public IP")

        # ARP
        arp_w = QWidget()
        al = QVBoxLayout(arp_w)
        row2 = QHBoxLayout()
        self.btn_arp = QPushButton(tr("btn.refresh"))
        self.btn_arp.setObjectName("primaryBtn")
        self.btn_arp.clicked.connect(self._load_arp)
        row2.addWidget(self.btn_arp)
        self.arp_meta = QLabel("")
        self.arp_meta.setStyleSheet("color: #a6adc8;")
        row2.addWidget(self.arp_meta)
        row2.addStretch()
        al.addLayout(row2)
        self.arp_table = QTableWidget(0, 4)
        self.arp_table.setHorizontalHeaderLabels(["IP", "MAC", "Type", "Vendor (OUI)"])
        self.arp_table.horizontalHeader().setStretchLastSection(True)
        self.arp_table.setAlternatingRowColors(True)
        self.arp_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.arp_table.verticalHeader().setVisible(False)
        al.addWidget(self.arp_table)
        note = QLabel("Vendor only shown when MAC prefix is in local OUI table; unknown = empty.")
        note.setStyleSheet("color: #6c7086; font-size: 11px;")
        al.addWidget(note)
        tabs.addTab(arp_w, "ARP Table")

        # DNS cache
        dns_w = QWidget()
        dl = QVBoxLayout(dns_w)
        row3 = QHBoxLayout()
        self.btn_dns = QPushButton("Show DNS Cache")
        self.btn_dns.clicked.connect(self._load_dns)
        self.btn_flush = QPushButton("Flush DNS")
        self.btn_flush.clicked.connect(self._flush_dns)
        row3.addWidget(self.btn_dns)
        row3.addWidget(self.btn_flush)
        row3.addStretch()
        dl.addLayout(row3)
        self.dns_out = QTextEdit()
        self.dns_out.setReadOnly(True)
        dl.addWidget(self.dns_out)
        tabs.addTab(dns_w, "DNS Cache")

        lay.addWidget(tabs)

    def _load_ip(self) -> None:
        self.btn_ip.setEnabled(False)
        self.ip_out.setPlainText("Looking up…")

        def work():
            from app.services.network import PublicIPService
            return PublicIPService().lookup()

        self._w = _Worker(work)
        self._w.ok.connect(self._ip_done)
        self._w.fail.connect(lambda m: (self.btn_ip.setEnabled(True), self.ip_out.setPlainText(m)))
        self._w.start()

    def _ip_done(self, r) -> None:
        self.btn_ip.setEnabled(True)
        if r.success:
            self.ip_out.setPlainText(
                f"Public IP: {r.ip}\nSource: {r.source}\nLatency: {r.latency_ms} ms"
            )
        else:
            self.ip_out.setPlainText(f"Failed.\n{r.error}")

    def _load_arp(self) -> None:
        self.btn_arp.setEnabled(False)

        def work():
            from app.services.network import ArpService
            return ArpService().list_entries()

        self._w = _Worker(work)
        self._w.ok.connect(self._arp_done)
        self._w.fail.connect(lambda m: (self.btn_arp.setEnabled(True), self.arp_meta.setText(m)))
        self._w.start()

    def _arp_done(self, entries) -> None:
        self.btn_arp.setEnabled(True)
        self.arp_table.setRowCount(0)
        for e in entries:
            row = self.arp_table.rowCount()
            self.arp_table.insertRow(row)
            for c, v in enumerate([e.ip, e.mac, e.type, e.vendor or ""]):
                self.arp_table.setItem(row, c, QTableWidgetItem(str(v)))
        self.arp_meta.setText(f"{len(entries)} entries from OS ARP table")

    def _load_dns(self) -> None:
        from app.services.network import DnsCacheService
        self.dns_out.setPlainText(DnsCacheService().dump())

    def _flush_dns(self) -> None:
        from app.services.network import DnsCacheService
        self.dns_out.setPlainText(DnsCacheService().flush())
