"""Security audit tabs: web, DB probe, wifi posture, paths."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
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


def _lbl(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet("background: transparent; border: none; color: #cdd6f4;")
    return lab


_SEV_COLOR = {
    "critical": "#f38ba8",
    "high": "#fab387",
    "medium": "#f9e2af",
    "low": "#89b4fa",
    "info": "#a6e3a1",
}


class SecAuditView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        title = _lbl("Security Audit")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;")
        lay.addWidget(title)
        note = _lbl("Headers, open ports, wifi encryption from OS scan.")
        note.setWordWrap(True)
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        lay.addWidget(note)

        tabs = QTabWidget()

        web = QWidget()
        wl = QVBoxLayout(web)
        row = QHBoxLayout()
        row.addWidget(_lbl("URL"))
        self.web_url = QLineEdit("https://example.com")
        row.addWidget(self.web_url, 1)
        self.web_btn = QPushButton(tr("btn.run"))
        self.web_btn.setObjectName("primaryBtn")
        self.web_btn.clicked.connect(self._run_web)
        row.addWidget(self.web_btn)
        wl.addLayout(row)
        self.web_table = QTableWidget(0, 3)
        self.web_table.setHorizontalHeaderLabels(["Severity", "Finding", "Detail"])
        self.web_table.horizontalHeader().setStretchLastSection(True)
        self.web_table.setAlternatingRowColors(True)
        self.web_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.web_table.verticalHeader().setVisible(False)
        self.web_table.setShowGrid(False)
        wl.addWidget(self.web_table)
        self.web_meta = _lbl("")
        self.web_meta.setStyleSheet("color: #a6adc8; background: transparent; border: none;")
        wl.addWidget(self.web_meta)
        tabs.addTab(web, "Web headers")

        db = QWidget()
        dl = QVBoxLayout(db)
        form = QFormLayout()
        self.db_host = QLineEdit("127.0.0.1")
        self.db_port = QSpinBox()
        self.db_port.setRange(1, 65535)
        self.db_port.setValue(3306)
        form.addRow(_lbl("Host"), self.db_host)
        form.addRow(_lbl("Port"), self.db_port)
        dl.addLayout(form)
        row2 = QHBoxLayout()
        self.db_btn = QPushButton("Probe port")
        self.db_btn.setObjectName("primaryBtn")
        self.db_btn.clicked.connect(self._run_probe)
        self.db_all = QPushButton("Probe common DB ports")
        self.db_all.clicked.connect(self._run_db_all)
        row2.addWidget(self.db_btn)
        row2.addWidget(self.db_all)
        row2.addStretch()
        dl.addLayout(row2)
        self.db_out = QTextEdit()
        self.db_out.setReadOnly(True)
        dl.addWidget(self.db_out)
        tabs.addTab(db, "DB / service probe")

        pw = QWidget()
        pl = QVBoxLayout(pw)
        row3 = QHBoxLayout()
        self.pw_edit = QLineEdit()
        self.pw_edit.setEchoMode(QLineEdit.Password)
        self.pw_edit.setPlaceholderText("Local check only – never sent online")
        row3.addWidget(self.pw_edit, 1)
        self.pw_btn = QPushButton("Check strength")
        self.pw_btn.clicked.connect(self._run_pw)
        row3.addWidget(self.pw_btn)
        pl.addLayout(row3)
        self.pw_out = QTextEdit()
        self.pw_out.setReadOnly(True)
        pl.addWidget(self.pw_out)
        tabs.addTab(pw, "Password strength")

        wf = QWidget()
        fl = QVBoxLayout(wf)
        row4 = QHBoxLayout()
        self.wf_btn = QPushButton("Scan Wi-Fi & assess risk")
        self.wf_btn.setObjectName("primaryBtn")
        self.wf_btn.clicked.connect(self._run_wifi)
        row4.addWidget(self.wf_btn)
        row4.addStretch()
        fl.addLayout(row4)
        self.wf_table = QTableWidget(0, 4)
        self.wf_table.setHorizontalHeaderLabels(["SSID", "Security", "Risk", "Reason"])
        self.wf_table.horizontalHeader().setStretchLastSection(True)
        self.wf_table.setAlternatingRowColors(True)
        self.wf_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.wf_table.verticalHeader().setVisible(False)
        self.wf_table.setShowGrid(False)
        fl.addWidget(self.wf_table)
        self.wf_meta = _lbl("")
        fl.addWidget(self.wf_meta)

        tabs.addTab(wf, "Wi-Fi posture")

        # Web paths
        wp = QWidget()
        wpl = QVBoxLayout(wp)
        rowp = QHBoxLayout()
        self.path_url = QLineEdit("https://example.com")
        rowp.addWidget(self.path_url, 1)
        self.path_btn = QPushButton(tr("btn.run"))
        self.path_btn.setObjectName("primaryBtn")
        self.path_btn.clicked.connect(self._run_paths)
        rowp.addWidget(self.path_btn)
        wpl.addLayout(rowp)
        self.path_table = QTableWidget(0, 4)
        self.path_table.setHorizontalHeaderLabels(["Path", "Status", "Length", "Error"])
        self.path_table.horizontalHeader().setStretchLastSection(True)
        self.path_table.setAlternatingRowColors(True)
        self.path_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.path_table.verticalHeader().setVisible(False)
        wpl.addWidget(self.path_table)
        tabs.addTab(wp, "Web paths")

        # HTTP methods
        hm = QWidget()
        hml = QVBoxLayout(hm)
        rowm = QHBoxLayout()
        self.meth_url = QLineEdit("https://example.com")
        rowm.addWidget(self.meth_url, 1)
        self.meth_btn = QPushButton(tr("btn.run"))
        self.meth_btn.setObjectName("primaryBtn")
        self.meth_btn.clicked.connect(self._run_methods)
        rowm.addWidget(self.meth_btn)
        hml.addLayout(rowm)
        self.meth_table = QTableWidget(0, 3)
        self.meth_table.setHorizontalHeaderLabels(["Method", "Status", "Allow/Error"])
        self.meth_table.horizontalHeader().setStretchLastSection(True)
        self.meth_table.setAlternatingRowColors(True)
        self.meth_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.meth_table.verticalHeader().setVisible(False)
        hml.addWidget(self.meth_table)
        tabs.addTab(hm, "HTTP methods")

        # Banner grab
        bg = QWidget()
        bgl = QVBoxLayout(bg)
        rowb = QHBoxLayout()
        self.ban_host = QLineEdit("127.0.0.1")
        self.ban_ports = QLineEdit("21,22,25,80,443,3306,3389,8080")
        rowb.addWidget(_lbl("Host"))
        rowb.addWidget(self.ban_host)
        rowb.addWidget(_lbl("Ports"))
        rowb.addWidget(self.ban_ports, 1)
        self.ban_btn = QPushButton(tr("btn.run"))
        self.ban_btn.setObjectName("primaryBtn")
        self.ban_btn.clicked.connect(self._run_banners)
        rowb.addWidget(self.ban_btn)
        bgl.addLayout(rowb)
        self.ban_table = QTableWidget(0, 4)
        self.ban_table.setHorizontalHeaderLabels(["Port", "Open", "Banner", "Error"])
        self.ban_table.horizontalHeader().setStretchLastSection(True)
        self.ban_table.setAlternatingRowColors(True)
        self.ban_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.ban_table.verticalHeader().setVisible(False)
        bgl.addWidget(self.ban_table)
        tabs.addTab(bg, "Banner grab")

        # DNS
        dn = QWidget()
        dnl = QVBoxLayout(dn)
        rowd = QHBoxLayout()
        self.dns_name = QLineEdit("example.com")
        rowd.addWidget(self.dns_name, 1)
        self.dns_btn = QPushButton("Lookup")
        self.dns_btn.clicked.connect(self._run_dns)
        rowd.addWidget(self.dns_btn)
        dnl.addLayout(rowd)
        self.dns_out = QTextEdit()
        self.dns_out.setReadOnly(True)
        dnl.addWidget(self.dns_out)
        tabs.addTab(dn, "DNS assess")

        lay.addWidget(tabs)


    def _fill_findings(self, table: QTableWidget, findings: list) -> None:
        table.setRowCount(0)
        for f in findings:
            row = table.rowCount()
            table.insertRow(row)
            for c, v in enumerate([f.severity, f.title, f.detail]):
                item = QTableWidgetItem(str(v))
                if c == 0:
                    item.setForeground(QColor(_SEV_COLOR.get(f.severity, "#cdd6f4")))
                table.setItem(row, c, item)

    def _run_web(self) -> None:
        url = self.web_url.text().strip()
        if not url:
            return
        self.web_btn.setEnabled(False)
        self.web_meta.setText("Checking…")

        def work():
            from app.services.security.audit import WebSecurityAuditor
            from app.services.http.client import http_security_probe
            audit = WebSecurityAuditor().audit(url)
            probe = http_security_probe(url)
            return audit, probe

        self._w = _Worker(work)
        self._w.ok.connect(self._web_done)
        self._w.fail.connect(lambda m: (self.web_btn.setEnabled(True), self.web_meta.setText(m)))
        self._w.start()

    def _web_done(self, pair) -> None:
        self.web_btn.setEnabled(True)
        r, probe = pair if isinstance(pair, tuple) else (pair, {})
        if r.error and not r.ok:
            self.web_meta.setText(f"Error: {r.error[:120]}")
        else:
            extra = ""
            if isinstance(probe, dict) and probe.get("ok"):
                chain = probe.get("chain") or []
                extra = f" · redirects={len(chain)} · cookies={len(probe.get('cookies') or [])}"
            self.web_meta.setText(f"HTTP {r.status} · {len(r.findings)} finding(s) · {r.url}{extra}")
        self._fill_findings(self.web_table, r.findings)

    def _run_probe(self) -> None:
        host = self.db_host.text().strip()
        port = self.db_port.value()
        self.db_btn.setEnabled(False)

        def work():
            from app.services.security.audit import ServiceProbeService
            return ServiceProbeService().probe(host, port)

        self._w = _Worker(work)
        self._w.ok.connect(self._probe_done)
        self._w.fail.connect(lambda m: (self.db_btn.setEnabled(True), self.db_out.setPlainText(m)))
        self._w.start()

    def _probe_done(self, r) -> None:
        self.db_btn.setEnabled(True)
        self.db_out.setPlainText(
            f"Host: {r.host}:{r.port}\n"
            f"Open: {r.open}\n"
            f"Latency: {r.latency_ms} ms\n"
            f"Banner: {r.banner or '(none)'}\n"
            f"Note: {r.note or '—'}\n"
            f"Error: {r.error or '—'}"
        )

    def _run_db_all(self) -> None:
        host = self.db_host.text().strip()
        self.db_all.setEnabled(False)

        def work():
            from app.services.security.audit import ServiceProbeService
            return ServiceProbeService().probe_common_db(host)

        self._w = _Worker(work)
        self._w.ok.connect(self._db_all_done)
        self._w.fail.connect(lambda m: (self.db_all.setEnabled(True), self.db_out.setPlainText(m)))
        self._w.start()

    def _db_all_done(self, results) -> None:
        self.db_all.setEnabled(True)
        lines = []
        for r in results:
            st = "OPEN" if r.open else "closed"
            lines.append(
                f"{r.port:5d}  {st:6s}  {r.latency_ms:7.1f}ms  {r.note or ''}  {r.banner[:40] if r.banner else ''}"
            )
        self.db_out.setPlainText("\n".join(lines) or "No results")

    def _run_pw(self) -> None:
        from app.services.security.audit import password_strength
        f = password_strength(self.pw_edit.text())
        self.pw_out.setPlainText(f"{f.severity.upper()}: {f.title}\n{f.detail}")

    def _run_wifi(self) -> None:
        self.wf_btn.setEnabled(False)
        self.wf_meta.setText("Scanning…")

        def work():
            from app.services.wifi import WiFiService
            from app.services.security.audit import wifi_risk
            svc = WiFiService()
            result = svc.scan()
            aps = result[0] if isinstance(result, tuple) else result
            rows = []
            for ap in aps:
                level, reason = wifi_risk(getattr(ap, "security", ""), getattr(ap, "encryption", ""))
                rows.append((ap.ssid or "(hidden)", ap.security or "", level, reason))
            return rows

        self._w = _Worker(work)
        self._w.ok.connect(self._wifi_done)
        self._w.fail.connect(lambda m: (self.wf_btn.setEnabled(True), self.wf_meta.setText(m)))
        self._w.start()

    def _wifi_done(self, rows) -> None:
        self.wf_btn.setEnabled(True)
        self.wf_table.setRowCount(0)
        for ssid, sec, level, reason in rows:
            row = self.wf_table.rowCount()
            self.wf_table.insertRow(row)
            for c, v in enumerate([ssid, sec, level, reason]):
                item = QTableWidgetItem(str(v))
                if c == 2:
                    item.setForeground(QColor(_SEV_COLOR.get(level, "#cdd6f4")))
                self.wf_table.setItem(row, c, item)
        self.wf_meta.setText(f"{len(rows)} AP(s) assessed from OS scan (no cracking)")


    def _run_paths(self) -> None:
        url = self.path_url.text().strip()
        if not url:
            return
        self.path_btn.setEnabled(False)

        def work():
            from app.services.security.net_assess import WebPathChecker
            return WebPathChecker().check(url)

        self._w = _Worker(work)
        self._w.ok.connect(self._paths_done)
        self._w.fail.connect(lambda m: (self.path_btn.setEnabled(True),))
        self._w.start()

    def _paths_done(self, hits) -> None:
        self.path_btn.setEnabled(True)
        self.path_table.setRowCount(0)
        for h in hits:
            row = self.path_table.rowCount()
            self.path_table.insertRow(row)
            for c, v in enumerate([h.path, str(h.status or ""), str(h.length or ""), h.error]):
                self.path_table.setItem(row, c, QTableWidgetItem(str(v)))

    def _run_methods(self) -> None:
        url = self.meth_url.text().strip()
        if not url:
            return
        self.meth_btn.setEnabled(False)

        def work():
            from app.services.security.net_assess import HttpMethodProbe
            return HttpMethodProbe().probe(url)

        self._w = _Worker(work)
        self._w.ok.connect(self._meth_done)
        self._w.fail.connect(lambda m: (self.meth_btn.setEnabled(True),))
        self._w.start()

    def _meth_done(self, rows) -> None:
        self.meth_btn.setEnabled(True)
        self.meth_table.setRowCount(0)
        for r in rows:
            row = self.meth_table.rowCount()
            self.meth_table.insertRow(row)
            detail = r.allow or r.error
            for c, v in enumerate([r.method, str(r.status or ""), detail]):
                self.meth_table.setItem(row, c, QTableWidgetItem(str(v)))

    def _run_banners(self) -> None:
        host = self.ban_host.text().strip()
        ports = [int(x) for x in self.ban_ports.text().split(",") if x.strip().isdigit()]
        if not host or not ports:
            return
        self.ban_btn.setEnabled(False)

        def work():
            from app.services.security.net_assess import BannerGrabber
            return BannerGrabber().grab_many(host, ports)

        self._w = _Worker(work)
        self._w.ok.connect(self._ban_done)
        self._w.fail.connect(lambda m: (self.ban_btn.setEnabled(True),))
        self._w.start()

    def _ban_done(self, rows) -> None:
        self.ban_btn.setEnabled(True)
        self.ban_table.setRowCount(0)
        for r in rows:
            row = self.ban_table.rowCount()
            self.ban_table.insertRow(row)
            for c, v in enumerate([str(r.port), "yes" if r.open else "no", r.banner, r.error]):
                self.ban_table.setItem(row, c, QTableWidgetItem(str(v)))

    def _run_dns(self) -> None:
        name = self.dns_name.text().strip()
        if not name:
            return
        self.dns_btn.setEnabled(False)

        def work():
            from app.services.security.net_assess import DnsAssess
            return DnsAssess().lookup_all(name)

        self._w = _Worker(work)
        self._w.ok.connect(self._dns_done)
        self._w.fail.connect(lambda m: (self.dns_btn.setEnabled(True), self.dns_out.setPlainText(m)))
        self._w.start()

    def _dns_done(self, recs) -> None:
        self.dns_btn.setEnabled(True)
        lines = [f"{r.rtype:8}  {r.value}" for r in recs] or ["(no records)"]
        self.dns_out.setPlainText("\n".join(lines))
