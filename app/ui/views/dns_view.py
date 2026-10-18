"""DNS Toolkit view."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox,
    QTextEdit, QVBoxLayout, QWidget, QTableWidget, QTableWidgetItem,
    QHeaderView,
)

from app.services.dns import DNSService, RECORD_TYPES
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)


class DNSWorker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, name: str, rtype: str, server: str | None) -> None:
        super().__init__()
        self.name = name
        self.rtype = rtype
        self.server = server or None
        self._svc = DNSService()

    def run(self) -> None:
        try:
            result = self._svc.lookup(self.name, self.rtype, server=self.server)
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class DNSView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._worker: DNSWorker | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel("DNS Toolkit")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4;")
        layout.addWidget(title)

        form = QHBoxLayout()
        form.addWidget(QLabel(tr("label.query")))
        self.query_edit = QLineEdit("google.com")
        self.query_edit.setMinimumWidth(200)
        form.addWidget(self.query_edit)

        form.addWidget(QLabel("Type"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(RECORD_TYPES)
        form.addWidget(self.type_combo)

        form.addWidget(QLabel(tr("label.server")))
        self.server_edit = QLineEdit()
        self.server_edit.setPlaceholderText("system default")
        self.server_edit.setFixedWidth(140)
        form.addWidget(self.server_edit)

        self.lookup_btn = QPushButton(tr("btn.lookup"))
        self.lookup_btn.setObjectName("primaryBtn")
        self.lookup_btn.clicked.connect(self._lookup)
        form.addWidget(self.lookup_btn)

        ptr_btn = QPushButton(tr("btn.reverse"))
        ptr_btn.clicked.connect(self._reverse)
        form.addWidget(ptr_btn)
        whois_btn = QPushButton("WHOIS")
        whois_btn.clicked.connect(self._whois)
        form.addWidget(whois_btn)
        form.addStretch()
        layout.addLayout(form)

        # Compare servers
        cmp = QHBoxLayout()
        cmp.addWidget(QLabel("Compare servers"))
        self.cmp_servers = QLineEdit("8.8.8.8, 1.1.1.1, 9.9.9.9")
        cmp.addWidget(self.cmp_servers)
        cmp_btn = QPushButton(tr("btn.compare"))
        cmp_btn.clicked.connect(self._compare)
        cmp.addWidget(cmp_btn)
        layout.addLayout(cmp)

        self.summary = QLabel("")
        self.summary.setStyleSheet(
            "font-size: 13px; color: #a6adc8; padding: 8px 12px;"
            "background: #1e1e2e; border-radius: 8px; border: 1px solid #313244;"
        )
        layout.addWidget(self.summary)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output)

    def _lookup(self) -> None:
        name = self.query_edit.text().strip()
        if not name:
            return
        rtype = self.type_combo.currentText()
        server = self.server_edit.text().strip() or None
        self.lookup_btn.setEnabled(False)
        self.summary.setText(f"Querying {name} ({rtype})…")
        self._worker = DNSWorker(name, rtype, server)
        self._worker.finished_ok.connect(self._on_result)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _reverse(self) -> None:
        ip = self.query_edit.text().strip()
        if not ip:
            return
        self.type_combo.setCurrentText("PTR")
        self._lookup()

    def _on_result(self, result) -> None:
        self.lookup_btn.setEnabled(True)
        if result.success:
            self.summary.setText(
                f"SUCCESS  ·  {result.record_type}  ·  "
                f"{len(result.answers)} answer(s)  ·  "
                f"latency={result.latency_ms} ms  ·  server={result.server or 'system'}"
            )
            self.output.setPlainText("\n".join(result.answers) if result.answers else "(empty)")
        else:
            self.summary.setText(f"FAILED  ·  {result.error}")
            self.output.setPlainText(result.error or "")

    def _on_fail(self, msg: str) -> None:
        self.lookup_btn.setEnabled(True)
        self.summary.setText(f"ERROR  ·  {msg}")

    def _compare(self) -> None:
        name = self.query_edit.text().strip()
        servers = [s.strip() for s in self.cmp_servers.text().split(",") if s.strip()]
        if not name or not servers:
            return
        svc = DNSService()
        rtype = self.type_combo.currentText()
        results = svc.compare_servers(name, rtype, servers)
        lines = [f"Compare {name} ({rtype})", ""]
        for r in results:
            status = "OK" if r.success else "FAIL"
            lines.append(
                f"  [{status}]  {r.server or '?':15}  "
                f"latency={r.latency_ms or '—'} ms  "
                f"answers={len(r.answers)}  "
                f"{r.error or ''}"
            )
            if r.answers:
                for a in r.answers[:3]:
                    lines.append(f"           → {a}")
        self.output.setPlainText("\n".join(lines))
        self.summary.setText(f"Compared {len(servers)} servers")

    def _whois(self) -> None:
        name = self.query_edit.text().strip()
        if not name:
            return
        self.lookup_btn.setEnabled(False)
        self.summary.setText(f"WHOIS {name}…")

        class _W(QThread):
            finished_ok = Signal(object)
            failed = Signal(str)

            def __init__(self, n):
                super().__init__()
                self.n = n

            def run(self):
                try:
                    from app.services.whois import WhoisClient
                    self.finished_ok.emit(WhoisClient().query(self.n))
                except Exception as e:
                    self.failed.emit(str(e))

        self._worker = _W(name)
        self._worker.finished_ok.connect(self._on_whois)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _on_whois(self, r) -> None:
        self.lookup_btn.setEnabled(True)
        if r.ok:
            self.summary.setText(f"WHOIS via {r.server}")
            self.output.setPlainText(r.text)
        else:
            self.summary.setText(f"WHOIS failed · {r.error}")
            self.output.setPlainText(r.error or "")
