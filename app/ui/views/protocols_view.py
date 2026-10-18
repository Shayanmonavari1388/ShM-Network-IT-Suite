"""TLS version/cipher checks and SSH banner."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from app.ui.i18n import tr

_SEV = {"critical": "#f38ba8", "high": "#fab387", "medium": "#f9e2af", "low": "#89b4fa", "info": "#a6e3a1"}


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


class ProtocolsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        title = _L("Security Protocols")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;")
        lay.addWidget(title)
        note = _L("Live TLS version/cipher/certificate checks and SSH banner review. Real probes only.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        lay.addWidget(note)

        tabs = QTabWidget()

        # TLS
        tls = QWidget()
        tl = QVBoxLayout(tls)
        form = QFormLayout()
        self.tls_host = QLineEdit("google.com")
        self.tls_port = QSpinBox(); self.tls_port.setRange(1, 65535); self.tls_port.setValue(443)
        form.addRow(_L("Host"), self.tls_host)
        form.addRow(_L("Port"), self.tls_port)
        tl.addLayout(form)
        self.tls_btn = QPushButton(tr("btn.run"))
        self.tls_btn.setObjectName("primaryBtn")
        self.tls_btn.clicked.connect(self._run_tls)
        tl.addWidget(self.tls_btn)
        self.tls_meta = _L("")
        tl.addWidget(self.tls_meta)
        self.tls_table = QTableWidget(0, 3)
        self.tls_table.setHorizontalHeaderLabels(["Severity", "Finding", "Detail"])
        self.tls_table.horizontalHeader().setStretchLastSection(True)
        self.tls_table.setAlternatingRowColors(True)
        self.tls_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tls_table.verticalHeader().setVisible(False)
        self.tls_table.setShowGrid(False)
        tl.addWidget(self.tls_table)
        self.tls_out = QTextEdit(); self.tls_out.setReadOnly(True); self.tls_out.setMaximumHeight(140)
        tl.addWidget(self.tls_out)
        tabs.addTab(tls, "TLS / SSL")

        # SSH
        ssh = QWidget()
        sl = QVBoxLayout(ssh)
        form2 = QFormLayout()
        self.ssh_host = QLineEdit("127.0.0.1")
        self.ssh_port = QSpinBox(); self.ssh_port.setRange(1, 65535); self.ssh_port.setValue(22)
        form2.addRow(_L("Host"), self.ssh_host)
        form2.addRow(_L("Port"), self.ssh_port)
        sl.addLayout(form2)
        self.ssh_btn = QPushButton(tr("btn.run"))
        self.ssh_btn.setObjectName("primaryBtn")
        self.ssh_btn.clicked.connect(self._run_ssh)
        sl.addWidget(self.ssh_btn)
        self.ssh_table = QTableWidget(0, 3)
        self.ssh_table.setHorizontalHeaderLabels(["Severity", "Finding", "Detail"])
        self.ssh_table.horizontalHeader().setStretchLastSection(True)
        self.ssh_table.setAlternatingRowColors(True)
        self.ssh_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.ssh_table.verticalHeader().setVisible(False)
        sl.addWidget(self.ssh_table)
        self.ssh_out = QTextEdit(); self.ssh_out.setReadOnly(True)
        sl.addWidget(self.ssh_out)
        tabs.addTab(ssh, "SSH")

        lay.addWidget(tabs)

    def _fill(self, table, findings):
        table.setRowCount(0)
        for f in findings:
            row = table.rowCount()
            table.insertRow(row)
            for c, v in enumerate([f.severity, f.title, f.detail]):
                it = QTableWidgetItem(str(v))
                if c == 0:
                    it.setForeground(QColor(_SEV.get(f.severity, "#cdd6f4")))
                table.setItem(row, c, it)

    def _run_tls(self) -> None:
        host = self.tls_host.text().strip()
        port = self.tls_port.value()
        self.tls_btn.setEnabled(False)
        self.tls_meta.setText("Probing…")

        def work():
            from app.services.security.protocols import ProtocolSecurityAuditor
            return ProtocolSecurityAuditor().audit_tls(host, port)

        self._w = _Worker(work)
        self._w.ok.connect(self._tls_done)
        self._w.fail.connect(lambda m: (self.tls_btn.setEnabled(True), self.tls_meta.setText(m)))
        self._w.start()

    def _tls_done(self, r) -> None:
        self.tls_btn.setEnabled(True)
        self.tls_meta.setText(
            f"{'OK' if r.ok else 'FAIL'} · negotiated={r.tls_version_negotiated or '—'} · "
            f"accepted={r.versions_accepted or '—'} · rejected={r.versions_rejected or '—'}"
        )
        self._fill(self.tls_table, r.findings)
        self.tls_out.setPlainText(
            f"Subject: {r.cert_subject}\nIssuer: {r.cert_issuer}\n"
            f"Days left: {r.days_remaining}\nCipher: {r.cipher}\n"
            f"ALPN: {r.alpn or '—'}\nSHA256: {r.fingerprint_sha256}\n"
            f"Error: {r.error or '—'}"
        )

    def _run_ssh(self) -> None:
        host = self.ssh_host.text().strip()
        port = self.ssh_port.value()
        self.ssh_btn.setEnabled(False)

        def work():
            from app.services.security.protocols import ProtocolSecurityAuditor
            return ProtocolSecurityAuditor().audit_ssh(host, port)

        self._w = _Worker(work)
        self._w.ok.connect(self._ssh_done)
        self._w.fail.connect(lambda m: (self.ssh_btn.setEnabled(True), self.ssh_out.setPlainText(m)))
        self._w.start()

    def _ssh_done(self, r) -> None:
        self.ssh_btn.setEnabled(True)
        self._fill(self.ssh_table, r.findings)
        self.ssh_out.setPlainText(f"Banner: {r.ssh_banner or '—'}\nError: {r.error or '—'}")
