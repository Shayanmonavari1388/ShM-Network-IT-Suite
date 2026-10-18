"""Baseline, bulk check, SNMP."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from app.ui.i18n import tr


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


def _L(t: str) -> QLabel:
    lab = QLabel(t)
    lab.setStyleSheet("background: transparent; border: none; color: #cdd6f4;")
    return lab


class ITToolkitView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        title = _L("IT Security Toolkit")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;")
        root.addWidget(title)
        sub = _L("Baseline · Bulk host check · SNMP — real OS/network data for your infrastructure")
        sub.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        root.addWidget(sub)

        tabs = QTabWidget()

        # Baseline
        b = QWidget()
        bl = QVBoxLayout(b)
        row = QHBoxLayout()
        self.base_btn = QPushButton("Run local security baseline")
        self.base_btn.setObjectName("primaryBtn")
        self.base_btn.clicked.connect(self._baseline)
        row.addWidget(self.base_btn)
        row.addStretch()
        bl.addLayout(row)
        self.base_table = QTableWidget(0, 3)
        self.base_table.setHorizontalHeaderLabels(["Severity", "Finding", "Detail"])
        self.base_table.horizontalHeader().setStretchLastSection(True)
        self.base_table.setAlternatingRowColors(True)
        self.base_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.base_table.verticalHeader().setVisible(False)
        self.base_table.setShowGrid(False)
        bl.addWidget(self.base_table)
        self.base_out = QTextEdit()
        self.base_out.setReadOnly(True)
        self.base_out.setMaximumHeight(160)
        bl.addWidget(self.base_out)
        tabs.addTab(b, "Local baseline")

        # Bulk
        k = QWidget()
        kl = QVBoxLayout(k)
        kl.addWidget(_L("Hosts (one per line)"))
        self.hosts = QTextEdit()
        self.hosts.setPlaceholderText("192.168.1.1\n192.168.1.10\nserver.local")
        self.hosts.setMaximumHeight(100)
        kl.addWidget(self.hosts)
        row2 = QHBoxLayout()
        row2.addWidget(_L("Ports"))
        self.ports = QLineEdit("22,80,443,445,3389")
        row2.addWidget(self.ports, 1)
        self.bulk_btn = QPushButton(tr("btn.run"))
        self.bulk_btn.setObjectName("primaryBtn")
        self.bulk_btn.clicked.connect(self._bulk)
        row2.addWidget(self.bulk_btn)
        kl.addLayout(row2)
        self.bulk_table = QTableWidget(0, 5)
        self.bulk_table.setHorizontalHeaderLabels(["Host", "Ping", "ms", "Open ports", "Error"])
        self.bulk_table.horizontalHeader().setStretchLastSection(True)
        self.bulk_table.setAlternatingRowColors(True)
        self.bulk_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.bulk_table.verticalHeader().setVisible(False)
        kl.addWidget(self.bulk_table)
        tabs.addTab(k, "Bulk host check")

        # SNMP
        s = QWidget()
        sl = QVBoxLayout(s)
        form = QFormLayout()
        self.snmp_host = QLineEdit("192.168.1.1")
        self.snmp_comm = QLineEdit("public")
        form.addRow(_L("Host"), self.snmp_host)
        form.addRow(_L("Community"), self.snmp_comm)
        sl.addLayout(form)
        self.snmp_btn = QPushButton("SNMP GET sysDescr / sysName / sysUpTime")
        self.snmp_btn.setObjectName("primaryBtn")
        self.snmp_btn.clicked.connect(self._snmp)
        sl.addWidget(self.snmp_btn)
        self.snmp_out = QTextEdit()
        self.snmp_out.setReadOnly(True)
        sl.addWidget(self.snmp_out)
        note = _L("Built-in SNMPv2c (UDP/161). No extra install. Empty result = device did not answer.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        sl.addWidget(note)
        tabs.addTab(s, "SNMP")

        root.addWidget(tabs)

    def _baseline(self) -> None:
        self.base_btn.setEnabled(False)

        def work():
            from app.services.security.baseline import SecurityBaseline
            return SecurityBaseline().run()

        self._w = _Worker(work)
        self._w.ok.connect(self._base_done)
        self._w.fail.connect(lambda m: (self.base_btn.setEnabled(True), self.base_out.setPlainText(m)))
        self._w.start()

    def _base_done(self, rep) -> None:
        self.base_btn.setEnabled(True)
        self.base_table.setRowCount(0)
        colors = {"critical": "#f38ba8", "high": "#fab387", "medium": "#f9e2af", "low": "#89b4fa", "info": "#a6e3a1"}
        for f in rep.findings:
            row = self.base_table.rowCount()
            self.base_table.insertRow(row)
            for c, v in enumerate([f.severity, f.title, f.detail]):
                it = QTableWidgetItem(str(v))
                if c == 0:
                    it.setForeground(QColor(colors.get(f.severity, "#cdd6f4")))
                self.base_table.setItem(row, c, it)
        # sections summary
        lines = [f"Findings: {len(rep.findings)}"]
        for k, v in list(rep.sections.items())[:6]:
            preview = str(v)[:300].replace("\n", " | ")
            lines.append(f"\n## {k}\n{preview}")
        self.base_out.setPlainText("\n".join(lines))

    def _bulk(self) -> None:
        hosts = [h.strip() for h in self.hosts.toPlainText().splitlines() if h.strip()]
        if not hosts:
            return
        ports = []
        for p in self.ports.text().split(","):
            p = p.strip()
            if p.isdigit():
                ports.append(int(p))
        self.bulk_btn.setEnabled(False)

        def work():
            from app.services.network.bulk import BulkHostChecker
            return BulkHostChecker().check_many(hosts, ports=ports or None)

        self._w = _Worker(work)
        self._w.ok.connect(self._bulk_done)
        self._w.fail.connect(lambda m: (self.bulk_btn.setEnabled(True),))
        self._w.start()

    def _bulk_done(self, results) -> None:
        self.bulk_btn.setEnabled(True)
        self.bulk_table.setRowCount(0)
        for r in results:
            row = self.bulk_table.rowCount()
            self.bulk_table.insertRow(row)
            vals = [
                r.host,
                "up" if r.ping_ok else ("down" if r.ping_ok is False else "?"),
                f"{r.ping_ms:.1f}" if r.ping_ms is not None else "",
                ",".join(str(p) for p in r.ports_open),
                r.error,
            ]
            for c, v in enumerate(vals):
                self.bulk_table.setItem(row, c, QTableWidgetItem(str(v)))

    def _snmp(self) -> None:
        host = self.snmp_host.text().strip()
        comm = self.snmp_comm.text().strip() or "public"
        self.snmp_btn.setEnabled(False)

        def work():
            from app.services.network.snmp_tool import SnmpTool
            return SnmpTool().get_sys(host, comm)

        self._w = _Worker(work)
        self._w.ok.connect(self._snmp_done)
        self._w.fail.connect(lambda m: (self.snmp_btn.setEnabled(True), self.snmp_out.setPlainText(m)))
        self._w.start()

    def _snmp_done(self, r) -> None:
        self.snmp_btn.setEnabled(True)
        if r.success:
            self.snmp_out.setPlainText("\n".join(r.values))
        else:
            self.snmp_out.setPlainText(f"engine={r.engine}\n{r.error}")
