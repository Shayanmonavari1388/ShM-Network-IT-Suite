"""SSH, Nmap, Packet Capture views – all async + authorization."""
from __future__ import annotations


from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QTextEdit,
    QVBoxLayout, QWidget, QComboBox, QCheckBox, QMessageBox, QFormLayout, QTableWidget, QTableWidgetItem,
)

from app.core.logging import get_logger
from app.ui.i18n import tr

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
            try:
                self.failed.emit(str(exc))
            except Exception:
                pass


def _title(t: str) -> QLabel:
    lab = QLabel(t)
    lab.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
    return lab


class SSHView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("SSH Session"))

        form = QFormLayout()
        self.host = QLineEdit("127.0.0.1")
        self.port = QSpinBox(); self.port.setRange(1, 65535); self.port.setValue(22)
        self.user = QLineEdit("root")
        self.password = QLineEdit(); self.password.setEchoMode(QLineEdit.Password)
        self.key_path = QLineEdit(); self.key_path.setPlaceholderText("Optional path to private key")
        self.command = QLineEdit("uname -a")
        self.device_preset = QComboBox()
        self.device_preset.addItem("(custom command)", "")
        for label, cmd in [
            ("Linux: uname -a", "uname -a"),
            ("Linux: ip -br a", "ip -br a"),
            ("Linux: ss -tlnp", "ss -tlnp"),
            ("Cisco IOS: show version", "show version"),
            ("Cisco IOS: show ip interface brief", "show ip interface brief"),
            ("Cisco IOS: show running-config", "show running-config"),
            ("MikroTik: /system resource print", "/system resource print"),
            ("MikroTik: /ip address print", "/ip address print"),
        ]:
            self.device_preset.addItem(label, cmd)
        self.device_preset.currentIndexChanged.connect(
            lambda _i: self.command.setText(self.device_preset.currentData() or self.command.text())
        )
        self.allow_unknown = QCheckBox("Allow unknown host key (lab only)")
        form.addRow("Host", self.host)
        form.addRow("Port", self.port)
        form.addRow("Username", self.user)
        form.addRow("Password", self.password)
        form.addRow("Key file", self.key_path)
        form.addRow("Preset", self.device_preset)
        form.addRow("Command", self.command)
        form.addRow("", self.allow_unknown)
        lay.addLayout(form)

        row = QHBoxLayout()
        self.test_btn = QPushButton(tr("btn.connect"))
        self.test_btn.clicked.connect(self._test)
        row.addWidget(self.test_btn)
        self.exec_btn = QPushButton(tr("btn.run_cmd"))
        self.exec_btn.setObjectName("primaryBtn")
        self.exec_btn.clicked.connect(self._exec)
        row.addWidget(self.exec_btn)
        row.addStretch()
        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent;")
        row.addWidget(self.meta)
        lay.addLayout(row)

        self.out = QTextEdit(); self.out.setReadOnly(True)
        lay.addWidget(self.out)
        note = QLabel("Requires paramiko. Unknown host keys are REJECTED by default. Only enable «Allow unknown host key» in a lab. Use only on systems you are authorized to access.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        note.setWordWrap(True)
        lay.addWidget(note)

        from app.services.ssh import SSHService
        if not SSHService.available():
            self.meta.setText("paramiko not installed – pip install paramiko")

    def _test(self) -> None:
        self.test_btn.setEnabled(False)
        self.meta.setText("Connecting…")
        host, port = self.host.text().strip(), self.port.value()
        user, pw, key = self.user.text(), self.password.text(), self.key_path.text().strip()
        allow = self.allow_unknown.isChecked()

        def work():
            from app.services.ssh import SSHService
            return SSHService().test_connect(host, port, user, pw, key, allow_unknown_host=allow)

        self._w = _Worker(work)
        self._w.finished_ok.connect(lambda r: (
            self.test_btn.setEnabled(True),
            self.meta.setText("Connected" if r.connected else "Failed"),
            self.out.setPlainText(f"connected={r.connected}\nbanner={r.banner}\nerror={r.error}"),
        ))
        self._w.failed.connect(lambda m: (self.test_btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _exec(self) -> None:
        reply = QMessageBox.question(
            self, "Authorization",
            f"Run SSH command on {self.host.text()}?\n\n{self.command.text()}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self.exec_btn.setEnabled(False)
        self.meta.setText("Running…")
        host, port = self.host.text().strip(), self.port.value()
        user, pw, key = self.user.text(), self.password.text(), self.key_path.text().strip()
        cmd = self.command.text()
        allow = self.allow_unknown.isChecked()

        def work():
            from app.services.ssh import SSHService
            return SSHService().exec_command(host, cmd, port, user, pw, key, allow_unknown_host=allow)

        self._w = _Worker(work)
        self._w.finished_ok.connect(self._on_exec)
        self._w.failed.connect(lambda m: (self.exec_btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _on_exec(self, r) -> None:
        self.exec_btn.setEnabled(True)
        self.password.clear()
        self.meta.setText(f"{'OK' if r.success else 'FAIL'} exit={r.exit_code} {r.elapsed_ms}ms")
        body = []
        if r.error:
            body.append(f"ERROR: {r.error}")
        if r.stdout:
            body.append("── stdout ──\n" + r.stdout)
        if r.stderr:
            body.append("── stderr ──\n" + r.stderr)
        self.out.setPlainText("\n\n".join(body))


class NmapView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        lay.addWidget(_title("Network Scanner (Nmap / Built-in)"))

        row = QHBoxLayout()
        for lab, w in [
            (tr("label.target"), None),
        ]:
            pass
        tl = QLabel(tr("label.target"))
        tl.setStyleSheet("background: transparent; border: none;")
        row.addWidget(tl)
        self.target = QLineEdit("127.0.0.1")
        row.addWidget(self.target, 2)
        pl = QLabel("Profile")
        pl.setStyleSheet("background: transparent; border: none;")
        row.addWidget(pl)
        self.profile = QComboBox()
        self.profile.addItems([
            "tcp_connect", "ping_sweep", "version_light",
            "web_ports", "smb_check", "udp_common", "syn_stealth", "custom_ports",
        ])
        row.addWidget(self.profile)
        pol = QLabel("Ports")
        pol.setStyleSheet("background: transparent; border: none;")
        row.addWidget(pol)
        self.ports = QLineEdit("22,80,443,3389,8080")
        row.addWidget(self.ports, 1)
        self.btn = QPushButton(tr("btn.run"))
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self._run)
        row.addWidget(self.btn)
        lay.addLayout(row)

        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent; border: none;")
        lay.addWidget(self.meta)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Host", "Status", "Open Ports", "Details"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        lay.addWidget(self.table, 2)

        self.out = QTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumHeight(140)
        lay.addWidget(self.out)

        note = QLabel(
            "TCP connect scan. Use only on systems you are allowed to test. "
            "Built-in TCP scanner always works. System nmap is used automatically only if already installed."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        lay.addWidget(note)

        from app.services.nmap import NmapAdapter
        n = NmapAdapter()
        eng = "external nmap" if n.has_external_nmap() else "built-in TCP"
        self.meta.setText(f"{n.version()}  ·  engine={eng}")

    def _run(self) -> None:
        target = self.target.text().strip()
        if not target:
            return
        reply = QMessageBox.question(
            self, "Authorization required",
            f"Scan target:\n\n  {target}\n  profile={self.profile.currentText()}\n\n"
            "Confirm you are authorized to test this host/network.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self.btn.setEnabled(False)
        self.meta.setText("Scanning…")
        self.table.setRowCount(0)
        profile, ports = self.profile.currentText(), self.ports.text()

        def work():
            from app.services.nmap import NmapAdapter
            return NmapAdapter().run(target, profile=profile, ports=ports)

        self._w = _Worker(work)
        self._w.finished_ok.connect(self._done)
        self._w.failed.connect(lambda m: (self.btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _done(self, r) -> None:
        self.btn.setEnabled(True)
        eng = getattr(r, "engine", "") or "unknown"
        label = "external nmap" if eng == "nmap" else "BUILT-IN"
        self.meta.setText(
            f"{'OK' if r.success else 'FAIL'} · {label} · hosts={len(r.hosts)}"
            + (f" · {r.error}" if r.error else "")
        )
        self.table.setRowCount(0)
        for h in r.hosts:
            row = self.table.rowCount()
            self.table.insertRow(row)
            ports = ", ".join(h.ports) if h.ports else ""
            for c, v in enumerate([h.address, h.status, ports, h.hostname or ""]):
                self.table.setItem(row, c, QTableWidgetItem(str(v)))
        raw = (r.raw or "")[:4000]
        cmd = getattr(r, "command", "")
        self.out.setPlainText(f"cmd: {cmd}\n\n{raw}\n\n{r.error or ''}".strip())


class PcapView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("Packet Capture"))

        row = QHBoxLayout()
        self.refresh_if = QPushButton(tr("btn.refresh"))
        self.refresh_if.clicked.connect(self._list_if)
        row.addWidget(self.refresh_if)
        row.addWidget(QLabel("Iface #"))
        self.iface = QLineEdit("1")
        self.iface.setFixedWidth(60)
        row.addWidget(self.iface)
        row.addWidget(QLabel("Seconds"))
        self.secs = QSpinBox(); self.secs.setRange(1, 60); self.secs.setValue(5)
        row.addWidget(self.secs)
        row.addWidget(QLabel("Max pkts"))
        self.pkts = QSpinBox(); self.pkts.setRange(10, 5000); self.pkts.setValue(200)
        row.addWidget(self.pkts)
        self.cap_btn = QPushButton(tr("btn.capture"))
        self.cap_btn.setObjectName("primaryBtn")
        self.cap_btn.clicked.connect(self._capture)
        row.addWidget(self.cap_btn)
        lay.addLayout(row)

        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent;")
        lay.addWidget(self.meta)
        self.out = QTextEdit(); self.out.setReadOnly(True)
        lay.addWidget(self.out)
        note = QLabel("Built-in traffic/connection snapshot always works (no Wireshark needed). Optional tshark only if you already have it.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        note.setWordWrap(True)
        lay.addWidget(note)

        from app.services.pcap import PcapService
        p = PcapService()
        self.meta.setText(p.version())

    def _list_if(self) -> None:
        self.refresh_if.setEnabled(False)

        def work():
            from app.services.pcap import PcapService
            return PcapService().list_interfaces()

        self._w = _Worker(work)
        self._w.finished_ok.connect(lambda ifs: (
            self.refresh_if.setEnabled(True),
            self.out.setPlainText("\n".join(ifs) or "(none – install tshark or run as admin)"),
        ))
        self._w.failed.connect(lambda m: (self.refresh_if.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _capture(self) -> None:
        reply = QMessageBox.question(
            self, "Capture",
            "Start a short packet capture on the selected interface?\nMay require Administrator.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self.cap_btn.setEnabled(False)
        self.meta.setText("Capturing…")
        iface, secs, pkts = self.iface.text().strip(), self.secs.value(), self.pkts.value()

        def work():
            from app.services.pcap import PcapService
            return PcapService().capture(interface=iface, duration_sec=secs, max_packets=pkts)

        self._w = _Worker(work)
        self._w.finished_ok.connect(self._cap_done)
        self._w.failed.connect(lambda m: (self.cap_btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _cap_done(self, r) -> None:
        self.cap_btn.setEnabled(True)
        self.meta.setText("Saved" if r.success else f"Failed: {r.error[:80]}")
        self.out.setPlainText(
            f"success={r.success}\npath={r.path}\ntool={r.tool}\n\n{r.summary}\n\n{r.error}"
        )
