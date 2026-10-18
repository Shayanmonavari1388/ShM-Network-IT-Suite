"""IP / Subnet Calculator view."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
    QTabWidget, QTextEdit, QVBoxLayout, QWidget, QFormLayout,
    QGroupBox, QMessageBox,
)

from app.services.calculator import IPv4Calculator, IPv6Calculator
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class CalculatorView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)

        title = QLabel(tr("title.calculator"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        layout.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._build_ipv4_tab(), "IPv4")
        tabs.addTab(self._build_ipv6_tab(), "IPv6")
        tabs.addTab(self._build_vlsm_tab(), "VLSM")
        layout.addWidget(tabs)

    def _build_ipv4_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        form = QHBoxLayout()
        form.addWidget(QLabel("CIDR / IP"))
        self.v4_input = QLineEdit("192.168.1.0/24")
        self.v4_input.setPlaceholderText("192.168.1.0/24  or  10.0.0.1")
        form.addWidget(self.v4_input)
        form.addWidget(QLabel("Mask (optional)"))
        self.v4_mask = QLineEdit()
        self.v4_mask.setPlaceholderText("255.255.255.0")
        form.addWidget(self.v4_mask)
        btn = QPushButton("Calculate")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(self._calc_v4)
        form.addWidget(btn)
        lay.addLayout(form)

        self.v4_out = QTextEdit()
        self.v4_out.setReadOnly(True)
        lay.addWidget(self.v4_out)
        return w

    def _build_ipv6_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        form = QHBoxLayout()
        form.addWidget(QLabel("IPv6 / CIDR"))
        self.v6_input = QLineEdit("2001:db8::1/64")
        form.addWidget(self.v6_input)
        btn = QPushButton("Calculate")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(self._calc_v6)
        form.addWidget(btn)
        lay.addLayout(form)

        self.v6_out = QTextEdit()
        self.v6_out.setReadOnly(True)
        lay.addWidget(self.v6_out)
        return w

    def _build_vlsm_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        form = QHBoxLayout()
        form.addWidget(QLabel("Base network"))
        self.vlsm_base = QLineEdit("192.168.0.0/24")
        form.addWidget(self.vlsm_base)
        form.addWidget(QLabel("Hosts needed (comma-separated)"))
        self.vlsm_hosts = QLineEdit("50, 20, 10, 5")
        form.addWidget(self.vlsm_hosts)
        btn = QPushButton("Allocate VLSM")
        btn.setObjectName("primaryBtn")
        btn.clicked.connect(self._calc_vlsm)
        form.addWidget(btn)
        lay.addLayout(form)

        self.vlsm_out = QTextEdit()
        self.vlsm_out.setReadOnly(True)
        lay.addWidget(self.vlsm_out)
        return w

    def _calc_v4(self) -> None:
        try:
            mask = self.v4_mask.text().strip() or None
            info = IPv4Calculator.parse(self.v4_input.text().strip(), mask)
            lines = [
                f"CIDR            : {info.cidr}",
                f"Network         : {info.network}",
                f"Broadcast       : {info.broadcast}",
                f"Netmask         : {info.netmask}",
                f"Wildcard        : {info.wildcard}",
                f"Prefix          : /{info.prefix}",
                f"Host range      : {info.host_min}  –  {info.host_max}",
                f"Usable hosts    : {info.num_hosts}",
                f"Total addresses : {info.num_addresses}",
                f"Class           : {info.class_letter}",
                f"Private         : {info.is_private}",
                f"Loopback        : {info.is_loopback}",
                f"Multicast       : {info.is_multicast}",
                f"Binary network  : {info.binary_network}",
                f"Binary netmask  : {info.binary_netmask}",
                f"Hex network     : {info.hex_network}",
            ]
            self.v4_out.setPlainText("\n".join(lines))
        except Exception as exc:
            self.v4_out.setPlainText(f"Error: {exc}")

    def _calc_v6(self) -> None:
        try:
            info = IPv6Calculator.parse(self.v6_input.text().strip())
            lines = [
                f"Address         : {info.address}",
                f"Compressed      : {info.compressed}",
                f"Exploded        : {info.exploded}",
                f"Network         : {info.network}/{info.prefix}",
                f"CIDR            : {info.cidr}",
                f"Type            : {info.address_type}",
                f"Link-Local      : {info.is_link_local}",
                f"ULA / Private   : {info.is_private}",
                f"Global          : {info.is_global}",
                f"Loopback        : {info.is_loopback}",
                f"Multicast       : {info.is_multicast}",
            ]
            self.v6_out.setPlainText("\n".join(lines))
        except Exception as exc:
            self.v6_out.setPlainText(f"Error: {exc}")

    def _calc_vlsm(self) -> None:
        try:
            base = self.vlsm_base.text().strip()
            reqs = [int(x.strip()) for x in self.vlsm_hosts.text().split(",") if x.strip()]
            results = IPv4Calculator.vlsm(base, reqs)
            lines = [f"VLSM allocation from {base}", ""]
            for i, r in enumerate(results, 1):
                lines += [
                    f"── Subnet {i}  (need {r.requested_hosts} hosts) ──",
                    f"  Network    : {r.network}/{r.allocated_prefix}",
                    f"  Netmask    : {r.netmask}",
                    f"  Host range : {r.host_min} – {r.host_max}",
                    f"  Broadcast  : {r.broadcast}",
                    f"  Usable     : {r.num_hosts}  (wasted {r.wasted})",
                    "",
                ]
            self.vlsm_out.setPlainText("\n".join(lines))
        except Exception as exc:
            self.vlsm_out.setPlainText(f"Error: {exc}")
