from __future__ import annotations
from app.ui.i18n import tr
"""Defensive Security views – all heavy work in background threads."""


from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QTabWidget, QTextEdit, QFrame, QHeaderView,
)

from app.core.logging import get_logger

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


def _title(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
    return lab


class SecurityOverviewView(QWidget):
    """Firewall profiles + Defender status + Run checks."""

    def __init__(self) -> None:
        super().__init__()
        self._workers: list = []
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(_title("Security Overview"))

        bar = QHBoxLayout()
        self.btn = QPushButton("Refresh Status")
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self.refresh)
        bar.addWidget(self.btn)
        self.check_btn = QPushButton("Run Security Checks")
        self.check_btn.clicked.connect(self.run_checks)
        bar.addWidget(self.check_btn)
        bar.addStretch()
        self.status = QLabel("")
        self.status.setStyleSheet("color: #6c7086; background: transparent;")
        bar.addWidget(self.status)
        layout.addLayout(bar)

        self.out = QTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("Firewall & Defender status will appear here…")
        layout.addWidget(self.out)

        self.findings_table = QTableWidget(0, 4)
        self.findings_table.setHorizontalHeaderLabels(["Severity", "Category", "Title", "Detail"])
        self.findings_table.horizontalHeader().setStretchLastSection(True)
        self.findings_table.setAlternatingRowColors(True)
        self.findings_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.findings_table.verticalHeader().setVisible(False)
        self.findings_table.setShowGrid(False)
        layout.addWidget(self.findings_table)

        note = QLabel("Findings are informational (observe / likely). Not automatic vulnerability verdicts.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        layout.addWidget(note)

    def refresh(self) -> None:
        self.btn.setEnabled(False)
        self.status.setText("Loading…")

        def work():
            from app.services.security import FirewallService, DefenderService
            profiles = FirewallService().get_profiles()
            defender = DefenderService().get_status()
            return profiles, defender

        w = _Worker(work)
        self._workers.append(w)
        w.finished_ok.connect(self._on_status)
        w.failed.connect(lambda m: (self.btn.setEnabled(True), self.status.setText(m)))
        w.start()

    def _on_status(self, data) -> None:
        self.btn.setEnabled(True)
        profiles, defender = data
        lines = ["══ Firewall Profiles ══", ""]
        if not profiles:
            lines.append("(no profile data)")
        for p in profiles:
            state = "ON" if p.enabled else "OFF"
            lines.append(f"  {p.name}: {state}  inbound={p.default_inbound}  outbound={p.default_outbound}")
        lines += ["", "══ Defender / AV ══", ""]
        lines.append(f"  Product     : {defender.product_name}")
        lines.append(f"  Available   : {defender.available}")
        lines.append(f"  Enabled     : {defender.enabled}")
        lines.append(f"  Realtime    : {defender.realtime_protection}")
        lines.append(f"  Antivirus   : {defender.antivirus_enabled}")
        lines.append(f"  Signatures  : {defender.signature_version}  age={defender.signature_age_days}")
        lines.append(f"  Last quick  : {defender.last_quick_scan}")
        lines.append(f"  Last full   : {defender.last_full_scan}")
        self.out.setPlainText("\n".join(lines))
        self.status.setText("Ready")

    def run_checks(self) -> None:
        self.check_btn.setEnabled(False)
        self.status.setText("Running checks…")

        def work():
            from app.services.security.alerts import AlertEngine
            return AlertEngine().run_checks()

        w = _Worker(work)
        self._workers.append(w)
        w.finished_ok.connect(self._on_findings)
        w.failed.connect(lambda m: (self.check_btn.setEnabled(True), self.status.setText(m)))
        w.start()

    def _on_findings(self, findings: list) -> None:
        self.check_btn.setEnabled(True)
        self.status.setText(f"{len(findings)} finding(s)")
        self.findings_table.setRowCount(0)
        colors = {
            "high": "#f38ba8", "medium": "#f9e2af", "low": "#89b4fa", "info": "#a6e3a1",
        }
        for f in findings:
            row = self.findings_table.rowCount()
            self.findings_table.insertRow(row)
            for c, v in enumerate([f.severity, f.category, f.title, f.detail[:120]]):
                item = QTableWidgetItem(str(v))
                if c == 0:
                    item.setForeground(QColor(colors.get(f.severity, "#cdd6f4")))
                self.findings_table.setItem(row, c, item)


class FirewallRulesView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(_title("Firewall Rules"))

        bar = QHBoxLayout()
        self.btn = QPushButton("Load Rules")
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self.refresh)
        bar.addWidget(self.btn)
        bar.addStretch()
        self.count = QLabel("")
        self.count.setStyleSheet("color: #6c7086; background: transparent;")
        bar.addWidget(self.count)
        layout.addLayout(bar)

        note = QLabel("Read-only. Loading may take a few seconds on Windows.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        layout.addWidget(note)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Name", "Enabled", "Direction", "Action", "Profile"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)

    def refresh(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.btn.setEnabled(False)
        self.count.setText("Loading rules…")

        def work():
            from app.services.security import FirewallService
            return FirewallService().list_rules(limit=400)

        self._worker = _Worker(work)
        self._worker.finished_ok.connect(self._on_data)
        self._worker.failed.connect(lambda m: (self.btn.setEnabled(True), self.count.setText(m)))
        self._worker.start()

    def _on_data(self, rules: list) -> None:
        self.btn.setEnabled(True)
        self.table.setRowCount(0)
        for r in rules:
            row = self.table.rowCount()
            self.table.insertRow(row)
            vals = [r.name, "Yes" if r.enabled else "No", r.direction, r.action, r.profile]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if c == 3 and r.action.lower() in ("block", "deny"):
                    item.setForeground(QColor("#f38ba8"))
                elif c == 3 and r.action.lower() in ("allow", "permit"):
                    item.setForeground(QColor("#a6e3a1"))
                self.table.setItem(row, c, item)
        self.count.setText(f"{len(rules)} rules")


class PortsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(_title("Listening Ports & Connections"))

        bar = QHBoxLayout()
        self.btn_ports = QPushButton("Refresh Ports")
        self.btn_ports.setObjectName("primaryBtn")
        self.btn_ports.clicked.connect(self.refresh_ports)
        bar.addWidget(self.btn_ports)
        self.btn_conn = QPushButton("Active Connections")
        self.btn_conn.clicked.connect(self.refresh_conn)
        bar.addWidget(self.btn_conn)
        bar.addStretch()
        self.count = QLabel("")
        self.count.setStyleSheet("color: #6c7086; background: transparent;")
        bar.addWidget(self.count)
        layout.addLayout(bar)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Proto", "Local", "Port", "Remote", "Status", "Process"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)

    def refresh_ports(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.btn_ports.setEnabled(False)
        self.count.setText("Loading ports…")

        def work():
            from app.services.security import ConnectionService
            return ("ports", ConnectionService().listening_ports())

        self._worker = _Worker(work)
        self._worker.finished_ok.connect(self._on_data)
        self._worker.failed.connect(lambda m: (self.btn_ports.setEnabled(True), self.count.setText(m)))
        self._worker.start()

    def refresh_conn(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.btn_conn.setEnabled(False)
        self.count.setText("Loading connections…")

        def work():
            from app.services.security import ConnectionService
            return ("conn", ConnectionService().active_connections(established_only=True))

        self._worker = _Worker(work)
        self._worker.finished_ok.connect(self._on_data)
        self._worker.failed.connect(lambda m: (self.btn_conn.setEnabled(True), self.count.setText(m)))
        self._worker.start()

    def _on_data(self, payload) -> None:
        kind, rows = payload
        self.btn_ports.setEnabled(True)
        self.btn_conn.setEnabled(True)
        self.table.setRowCount(0)
        if kind == "ports":
            for p in rows:
                row = self.table.rowCount()
                self.table.insertRow(row)
                vals = [p.protocol, p.address, str(p.port), "", p.status, f"{p.process_name} ({p.pid})" if p.pid else ""]
                for c, v in enumerate(vals):
                    self.table.setItem(row, c, QTableWidgetItem(str(v)))
            self.count.setText(f"{len(rows)} listening")
        else:
            for c in rows[:500]:
                row = self.table.rowCount()
                self.table.insertRow(row)
                vals = [
                    c.protocol, c.local_addr, str(c.local_port),
                    f"{c.remote_addr}:{c.remote_port}" if c.remote_addr else "",
                    c.status, f"{c.process_name} ({c.pid})" if c.pid else "",
                ]
                for i, v in enumerate(vals):
                    self.table.setItem(row, i, QTableWidgetItem(str(v)))
            self.count.setText(f"{len(rows)} established")
