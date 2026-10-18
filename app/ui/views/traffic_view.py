"""Live flows, conversations, PCAP dissector tab."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget, QLineEdit, QTabWidget,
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


class TrafficAnalyzerView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._live_tick)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)

        title = QLabel("Traffic Analyzer (built-in)")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;")
        lay.addWidget(title)
        note = QLabel(
            "Flows · Conversations · Endpoints · Dissector uses scapy when available (many protocols), else built-in parsers. "
            "More protocols added phase-by-phase."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        lay.addWidget(note)

        row = QHBoxLayout()
        self.sample = QSpinBox(); self.sample.setRange(0, 5); self.sample.setValue(1); self.sample.setSuffix(" s")
        self.filter = QLineEdit(); self.filter.setPlaceholderText("Display filter: ip / port / process / service…")
        self.btn = QPushButton(tr("btn.refresh"))
        self.btn.setObjectName("primaryBtn")
        self.btn.clicked.connect(self._once)
        self.live = QPushButton("Live")
        self.live.clicked.connect(self._toggle_live)
        row.addWidget(self.sample)
        row.addWidget(self.filter, 1)
        row.addWidget(self.btn)
        row.addWidget(self.live)
        lay.addLayout(row)

        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #a6adc8; background: transparent; border: none;")
        lay.addWidget(self.meta)

        tabs = QTabWidget()
        self.flow_table = QTableWidget(0, 7)
        self.flow_table.setHorizontalHeaderLabels(["Proto", "Status", "Local", "Remote", "PID", "Process", "Service"])
        self.flow_table.horizontalHeader().setStretchLastSection(True)
        self.flow_table.setAlternatingRowColors(True)
        self.flow_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.flow_table.verticalHeader().setVisible(False)
        tabs.addTab(self.flow_table, "Packets/Flows")

        self.conv_table = QTableWidget(0, 4)
        self.conv_table.setHorizontalHeaderLabels(["A", "B", "Proto", "Count"])
        self.conv_table.horizontalHeader().setStretchLastSection(True)
        self.conv_table.setAlternatingRowColors(True)
        self.conv_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.conv_table.verticalHeader().setVisible(False)
        tabs.addTab(self.conv_table, "Conversations")

        self.ep_table = QTableWidget(0, 2)
        self.ep_table.setHorizontalHeaderLabels(["Endpoint", "Count"])
        self.ep_table.horizontalHeader().setStretchLastSection(True)
        self.ep_table.setAlternatingRowColors(True)
        self.ep_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.ep_table.verticalHeader().setVisible(False)
        tabs.addTab(self.ep_table, "Endpoints")

        self.hier = QTextEdit(); self.hier.setReadOnly(True)
        tabs.addTab(self.hier, "Protocol hierarchy")

        disc = QWidget()
        dl = QVBoxLayout(disc)
        rowd = QHBoxLayout()
        self.pcap_btn = QPushButton("Open PCAP")
        self.pcap_btn.clicked.connect(self._open_pcap)
        rowd.addWidget(self.pcap_btn)
        rowd.addStretch()
        dl.addLayout(rowd)
        self.pcap_table = QTableWidget(0, 3)
        self.pcap_table.setHorizontalHeaderLabels(["#", "Length", "Summary"])
        self.pcap_table.horizontalHeader().setStretchLastSection(True)
        self.pcap_table.setAlternatingRowColors(True)
        self.pcap_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.pcap_table.verticalHeader().setVisible(False)
        self.pcap_table.itemSelectionChanged.connect(self._pcap_select)
        dl.addWidget(self.pcap_table)
        self.pcap_detail = QTextEdit(); self.pcap_detail.setReadOnly(True)
        dl.addWidget(self.pcap_detail)
        tabs.addTab(disc, "Dissector")
        self._frames = []
        lay.addWidget(tabs)

    def _toggle_live(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.live.setText("Live")
        else:
            self._timer.start(2500)
            self.live.setText("Stop")

    def _live_tick(self) -> None:
        if self._w and self._w.isRunning():
            return
        self._once()

    def _once(self) -> None:
        sec = float(self.sample.value())
        flt = self.filter.text().strip()
        self.btn.setEnabled(False)

        def work():
            from app.services.pcap.wire_suite import WireSuite
            return WireSuite().analyze(sample_sec=sec, display_filter=flt)

        self._w = _Worker(work)
        self._w.ok.connect(self._done)
        self._w.fail.connect(lambda m: (self.btn.setEnabled(True), self.meta.setText(m)))
        self._w.start()

    def _done(self, wa) -> None:
        self.btn.setEnabled(True)
        self.meta.setText(f"flows={len(wa.rows)} conversations={len(wa.conversations)} endpoints={len(wa.endpoints)}")
        self.flow_table.setRowCount(0)
        for r in wa.rows[:500]:
            row = self.flow_table.rowCount()
            self.flow_table.insertRow(row)
            for c, v in enumerate([r.proto, r.status, r.laddr, r.raddr, str(r.pid), r.process, r.service]):
                self.flow_table.setItem(row, c, QTableWidgetItem(v))
        self.conv_table.setRowCount(0)
        for cnv in wa.conversations[:200]:
            row = self.conv_table.rowCount()
            self.conv_table.insertRow(row)
            for c, v in enumerate([cnv.a, cnv.b, cnv.proto, str(cnv.packets)]):
                self.conv_table.setItem(row, c, QTableWidgetItem(v))
        self.ep_table.setRowCount(0)
        for ep in wa.endpoints:
            row = self.ep_table.rowCount()
            self.ep_table.insertRow(row)
            self.ep_table.setItem(row, 0, QTableWidgetItem(ep.addr))
            self.ep_table.setItem(row, 1, QTableWidgetItem(str(ep.count)))
        hier_lines = [f"{k:20} {v}" for k, v in wa.protocol_hierarchy.items()]
        self.hier.setPlainText("\n".join(hier_lines) or "(empty)")

    def _open_pcap(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open PCAP", "", "PCAP (*.pcap *.cap);;All (*.*)")
        if not path:
            return
        from app.services.pcap.dissector import read_pcap
        self._frames = read_pcap(path, max_frames=300)
        self.pcap_table.setRowCount(0)
        for fr in self._frames:
            summary = " | ".join(f"{L.name}: {L.summary}" for L in fr.layers[:3])
            row = self.pcap_table.rowCount()
            self.pcap_table.insertRow(row)
            for c, v in enumerate([str(fr.index), str(fr.length), summary]):
                self.pcap_table.setItem(row, c, QTableWidgetItem(v))
        self.meta.setText(f"Loaded {len(self._frames)} frames from {path}")

    def _pcap_select(self) -> None:
        rows = self.pcap_table.selectionModel().selectedRows()
        if not rows or not self._frames:
            return
        fr = self._frames[rows[0].row()]
        lines = [f"Frame {fr.index} len={fr.length} hex[:64]={fr.raw_hex}", ""]
        for L in fr.layers:
            lines.append(f"=== {L.name} === {L.summary}")
            for k, v in L.fields.items():
                lines.append(f"  {k}: {v}")
            lines.append("")
        self.pcap_detail.setPlainText("\n".join(lines))
