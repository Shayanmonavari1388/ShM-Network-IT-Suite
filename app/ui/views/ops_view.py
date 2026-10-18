"""Docker, remote, reports, automation, API lab."""
from __future__ import annotations

from app.ui.i18n import tr



from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget, QComboBox,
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
            try:
                self.failed.emit(str(exc))
            except Exception:
                pass


def _title(t: str) -> QLabel:
    lab = QLabel(t)
    lab.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
    return lab


class DockerView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("Docker"))
        row = QHBoxLayout()
        self.btn = QPushButton(tr("btn.refresh"))
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self.refresh)
        row.addWidget(self.btn)
        row.addStretch()
        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent;")
        row.addWidget(self.meta)
        lay.addLayout(row)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Image", "Status", "Ports"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        lay.addWidget(self.table)
        note = QLabel("Requires Docker or Podman CLI on PATH. Read-only listing.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        lay.addWidget(note)

    def refresh(self) -> None:
        self.btn.setEnabled(False)
        self.meta.setText("Loading…")

        def work():
            from app.services.docker import DockerService
            d = DockerService()
            return d.available(), d.version(), d.list_containers()

        self._w = _Worker(work)
        self._w.finished_ok.connect(self._done)
        self._w.failed.connect(lambda m: (self.btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _done(self, data) -> None:
        self.btn.setEnabled(True)
        avail, ver, items = data
        self.meta.setText(f"{'Docker available' if avail else 'Not found'} · {ver} · {len(items)} containers")
        self.table.setRowCount(0)
        for c in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for i, v in enumerate([c.id, c.name, c.image, c.status, c.ports]):
                self.table.setItem(row, i, QTableWidgetItem(str(v)))


class RemoteView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("Remote Access"))
        row = QHBoxLayout()
        row.addWidget(QLabel("Host"))
        self.host = QLineEdit("127.0.0.1")
        row.addWidget(self.host)
        row.addWidget(QLabel("Port"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(3389)
        row.addWidget(self.port)
        self.check_btn = QPushButton("Check Port")
        self.check_btn.clicked.connect(self._check)
        row.addWidget(self.check_btn)
        self.rdp_btn = QPushButton("Launch RDP")
        self.rdp_btn.setObjectName("primaryBtn")
        self.rdp_btn.clicked.connect(self._rdp)
        row.addWidget(self.rdp_btn)
        lay.addLayout(row)
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out)
        note = QLabel("RDP uses mstsc (Windows). SSH full session requires external client; port check is built-in.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        note.setWordWrap(True)
        lay.addWidget(note)

    def _check(self) -> None:
        self.check_btn.setEnabled(False)

        def work():
            from app.services.remote import RemoteService
            return RemoteService().check_port(self.host.text().strip(), self.port.value())

        self._w = _Worker(work)
        self._w.finished_ok.connect(lambda r: (
            self.check_btn.setEnabled(True),
            self.out.setPlainText(f"Host={r.host}:{r.port}\nOpen={r.open}\nLatency={r.latency_ms} ms\n{r.error}"),
        ))
        self._w.failed.connect(lambda m: (self.check_btn.setEnabled(True), self.out.setPlainText(m)))
        self._w.start()

    def _rdp(self) -> None:
        from app.services.remote import RemoteService
        msg = RemoteService().launch_rdp(self.host.text().strip(), self.port.value())
        self.out.setPlainText(msg)


class ReportsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("Reports"))
        row = QHBoxLayout()
        self.btn_snap = QPushButton("System snapshot (MD)")
        self.btn_snap.clicked.connect(self._snapshot)
        self.btn_full = QPushButton("Full report (MD + HTML)")
        self.btn_full.setObjectName("primaryBtn")
        self.btn_full.clicked.connect(self._full)
        row.addWidget(self.btn_snap)
        row.addWidget(self.btn_full)
        row.addStretch()
        lay.addLayout(row)
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out)
        note = QLabel("Reports contain only live collected data. Empty sections mean nothing was available.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        note.setWordWrap(True)
        lay.addWidget(note)

    def _snapshot(self) -> None:
        self.btn_snap.setEnabled(False)
        self.out.setPlainText("Generating snapshot…")

        def work():
            from app.services.reports import ReportExporter
            return str(ReportExporter().export_system_snapshot())

        self._w = _Worker(work)
        self._w.finished_ok.connect(lambda p: (self.btn_snap.setEnabled(True), self.out.setPlainText(f"Written:\n{p}")))
        self._w.failed.connect(lambda m: (self.btn_snap.setEnabled(True), self.out.setPlainText(m)))
        self._w.start()

    def _full(self) -> None:
        self.btn_full.setEnabled(False)
        self.out.setPlainText("Collecting live data for full report…")

        def work():
            from app.services.reports.full_report import FullReportBuilder
            paths = FullReportBuilder().export_all()
            return paths

        self._w = _Worker(work)
        self._w.finished_ok.connect(self._full_done)
        self._w.failed.connect(lambda m: (self.btn_full.setEnabled(True), self.out.setPlainText(m)))
        self._w.start()

    def _full_done(self, paths) -> None:
        self.btn_full.setEnabled(True)
        md = paths.get("markdown")
        html = paths.get("html")
        data = paths.get("data") or {}
        nfind = len(data.get("findings") or [])
        self.out.setPlainText(
            f"Full report written.\n\nMarkdown: {md}\nHTML: {html}\n\nFindings: {nfind}\n"
            f"Sections: {', '.join((data.get('sections') or {}).keys())}"
        )


class AutomationView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        from app.services.automation import AutomationService
        self._svc = AutomationService()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("Automation"))
        row = QHBoxLayout()
        self.combo = QComboBox()
        for j in self._svc.list_jobs():
            self.combo.addItem(j.name, j.id)
        row.addWidget(self.combo, 1)
        self.btn = QPushButton("Run Job")
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self._run)
        row.addWidget(self.btn)
        lay.addLayout(row)
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out)
        note = QLabel("Only predefined safe jobs. No arbitrary shell execution.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent;")
        lay.addWidget(note)

    def _run(self) -> None:
        job_id = self.combo.currentData()
        self.btn.setEnabled(False)
        self.out.setPlainText("Running…")

        def work():
            return self._svc.run(job_id)

        self._w = _Worker(work)
        self._w.finished_ok.connect(lambda r: (self.btn.setEnabled(True), self.out.setPlainText(r)))
        self._w.failed.connect(lambda m: (self.btn.setEnabled(True), self.out.setPlainText(m)))
        self._w.start()


class APILabView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        from app.services.api import LocalAPIServer
        self._api = LocalAPIServer()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(_title("Local API & Lab"))
        row = QHBoxLayout()
        self.start_btn = QPushButton("Start API (127.0.0.1:8765)")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self._start)
        row.addWidget(self.start_btn)
        self.stop_btn = QPushButton("Stop API")
        self.stop_btn.clicked.connect(self._stop)
        row.addWidget(self.stop_btn)
        row.addStretch()
        lay.addLayout(row)
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out)
        # lab scenarios
        lab_path = Path(__file__).resolve().parents[3] / "modules" / "lab" / "scenarios.md"
        if lab_path.exists():
            self.out.setPlainText(lab_path.read_text(encoding="utf-8"))
        else:
            self.out.setPlainText("Lab scenarios file missing.")

    def _start(self) -> None:
        msg = self._api.start()
        self.out.setPlainText(
            self.out.toPlainText() + f"\n\n{msg}\nEndpoints:\n  GET /health\n  GET /api/v1/system\n"
        )

    def _stop(self) -> None:
        self.out.setPlainText(self.out.toPlainText() + f"\n{self._api.stop()}\n")