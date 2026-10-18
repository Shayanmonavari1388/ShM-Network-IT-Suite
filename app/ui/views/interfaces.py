"""Network Interfaces + Routes + Hosts – real OS data only."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QLabel,
    QTabWidget,
    QTextEdit,
)

from app.services.network.interfaces import InterfaceService
from app.services.network.routes import RouteService, HostsFileService
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class InterfacesView(QWidget):
    def __init__(self, service: InterfaceService) -> None:
        super().__init__()
        self._service = service
        self._routes = RouteService()
        self._hosts = HostsFileService()
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel(tr("title.interfaces"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        header.addWidget(title)
        header.addStretch()

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #6c7086; font-size: 12px; padding-right: 12px;")
        header.addWidget(self.count_label)

        btn = QPushButton(tr("btn.refresh"))
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(self.refresh)
        header.addWidget(btn)
        layout.addLayout(header)

        tabs = QTabWidget()
        # --- Interfaces tab ---
        iface_w = QWidget()
        iface_l = QVBoxLayout(iface_w)
        iface_l.setContentsMargins(0, 8, 0, 0)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Status", "MAC", "IPv4", "IPv6", "MTU", "Speed", "Flags"]
        )
        hdr = self.table.horizontalHeader()
        hdr.setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        iface_l.addWidget(self.table)
        tabs.addTab(iface_w, "Adapters")

        # --- Routes tab ---
        route_w = QWidget()
        route_l = QVBoxLayout(route_w)
        route_l.setContentsMargins(0, 8, 0, 0)
        self.route_table = QTableWidget(0, 5)
        self.route_table.setHorizontalHeaderLabels(
            ["Destination", "Netmask", "Gateway", "Interface", "Metric"]
        )
        self.route_table.horizontalHeader().setStretchLastSection(True)
        self.route_table.setAlternatingRowColors(True)
        self.route_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.route_table.verticalHeader().setVisible(False)
        route_l.addWidget(self.route_table)
        self.route_meta = QLabel("")
        self.route_meta.setStyleSheet("color: #6c7086; font-size: 11px;")
        route_l.addWidget(self.route_meta)
        tabs.addTab(route_w, "Routes")

        # --- Hosts file tab ---
        hosts_w = QWidget()
        hosts_l = QVBoxLayout(hosts_w)
        hosts_l.setContentsMargins(0, 8, 0, 0)
        self.hosts_path = QLabel("")
        self.hosts_path.setStyleSheet("color: #a6adc8; font-size: 11px;")
        hosts_l.addWidget(self.hosts_path)
        self.hosts_box = QTextEdit()
        self.hosts_box.setReadOnly(True)
        hosts_l.addWidget(self.hosts_box)
        tabs.addTab(hosts_w, "Hosts file")

        layout.addWidget(tabs)
        self.refresh()

    def refresh(self) -> None:
        try:
            interfaces = self._service.list_interfaces()
            self.table.setRowCount(0)
            up = 0
            for iface in interfaces:
                row = self.table.rowCount()
                self.table.insertRow(row)
                if iface.is_up:
                    up += 1
                status = iface.status
                items = [
                    iface.name,
                    status,
                    iface.mac or "—",
                    ", ".join(iface.ipv4) if iface.ipv4 else "—",
                    ", ".join(iface.ipv6[:1]) if iface.ipv6 else "—",
                    str(iface.mtu or "—"),
                    iface.speed or "—",
                    ("loopback · " if iface.is_loopback else "") + ("up" if iface.is_up else "down"),
                ]
                for col, text in enumerate(items):
                    cell = QTableWidgetItem(str(text))
                    if col == 1:
                        cell.setForeground(QColor("#a6e3a1") if status == "up" else QColor("#6c7086"))
                    self.table.setItem(row, col, cell)
            self.count_label.setText(f"{up} up  ·  {len(interfaces)} total")
        except Exception as exc:
            logger.exception("Failed to refresh interfaces: %s", exc)
            self.count_label.setText("Error loading interfaces")

        # Routes – real route print
        try:
            routes = self._routes.list_routes()
            self.route_table.setRowCount(0)
            for r in routes:
                row = self.route_table.rowCount()
                self.route_table.insertRow(row)
                for c, v in enumerate([r.destination, r.mask, r.gateway, r.interface, r.metric]):
                    self.route_table.setItem(row, c, QTableWidgetItem(str(v)))
            self.route_meta.setText(f"{len(routes)} route(s) from OS" if routes else "No routes returned by OS")
        except Exception as exc:
            self.route_meta.setText(f"Routes error: {exc}")

        # Hosts file
        try:
            path = self._hosts.path()
            self.hosts_path.setText(str(path))
            entries = self._hosts.read_entries()
            if entries:
                self.hosts_box.setPlainText("\n".join(entries))
            else:
                self.hosts_box.setPlainText("(no active host entries or file unreadable)")
        except Exception as exc:
            self.hosts_box.setPlainText(str(exc))
