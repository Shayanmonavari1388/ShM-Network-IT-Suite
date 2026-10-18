"""Developer tools – offline, instant."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QComboBox, QTextEdit, QVBoxLayout, QWidget, QTabWidget,
)

from app.services.devtools import DevTools
from app.ui.i18n import tr


class DevToolsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._dt = DevTools()
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        title = QLabel(tr("title.devtools"))
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent;")
        layout.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._json_tab(), "JSON")
        tabs.addTab(self._codec_tab(), "Base64 / URL")
        tabs.addTab(self._hash_tab(), "Hash / UUID")
        layout.addWidget(tabs)

    def _json_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.json_in = QTextEdit()
        self.json_in.setPlaceholderText('{"a":1}')
        lay.addWidget(self.json_in)
        row = QHBoxLayout()
        b1 = QPushButton("Format")
        b1.setObjectName("primaryBtn")
        b1.clicked.connect(self._json_fmt)
        b2 = QPushButton("Validate")
        b2.clicked.connect(self._json_val)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch()
        lay.addLayout(row)
        self.json_out = QTextEdit()
        self.json_out.setReadOnly(True)
        lay.addWidget(self.json_out)
        return w

    def _codec_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.codec_in = QTextEdit()
        lay.addWidget(self.codec_in)
        row = QHBoxLayout()
        for label, slot in [
            ("B64 Encode", self._b64e), ("B64 Decode", self._b64d),
            ("URL Encode", self._urle), ("URL Decode", self._urld), ("Parse URL", self._urlp),
        ]:
            b = QPushButton(label)
            b.clicked.connect(slot)
            row.addWidget(b)
        lay.addLayout(row)
        self.codec_out = QTextEdit()
        self.codec_out.setReadOnly(True)
        lay.addWidget(self.codec_out)
        return w

    def _hash_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.hash_in = QTextEdit()
        lay.addWidget(self.hash_in)
        row = QHBoxLayout()
        self.algo = QComboBox()
        self.algo.addItems(["md5", "sha1", "sha256", "sha512"])
        self.algo.setCurrentText("sha256")
        row.addWidget(self.algo)
        b = QPushButton("Hash")
        b.setObjectName("primaryBtn")
        b.clicked.connect(self._hash)
        row.addWidget(b)
        b2 = QPushButton("UUID4")
        b2.clicked.connect(self._uuid)
        row.addWidget(b2)
        b3 = QPushButton("Timestamp")
        b3.clicked.connect(self._ts)
        row.addWidget(b3)
        row.addStretch()
        lay.addLayout(row)
        self.hash_out = QTextEdit()
        self.hash_out.setReadOnly(True)
        lay.addWidget(self.hash_out)
        return w

    def _json_fmt(self) -> None:
        try:
            self.json_out.setPlainText(self._dt.json_format(self.json_in.toPlainText()))
        except Exception as e:
            self.json_out.setPlainText(f"Error: {e}")

    def _json_val(self) -> None:
        ok, msg = self._dt.json_validate(self.json_in.toPlainText())
        self.json_out.setPlainText(("OK: " if ok else "FAIL: ") + msg)

    def _b64e(self) -> None:
        try:
            self.codec_out.setPlainText(self._dt.base64_encode(self.codec_in.toPlainText()))
        except Exception as e:
            self.codec_out.setPlainText(str(e))

    def _b64d(self) -> None:
        try:
            self.codec_out.setPlainText(self._dt.base64_decode(self.codec_in.toPlainText().strip()))
        except Exception as e:
            self.codec_out.setPlainText(str(e))

    def _urle(self) -> None:
        self.codec_out.setPlainText(self._dt.url_encode(self.codec_in.toPlainText()))

    def _urld(self) -> None:
        self.codec_out.setPlainText(self._dt.url_decode(self.codec_in.toPlainText()))

    def _urlp(self) -> None:
        d = self._dt.url_parse(self.codec_in.toPlainText().strip())
        self.codec_out.setPlainText("\n".join(f"{k}: {v}" for k, v in d.items()))

    def _hash(self) -> None:
        try:
            self.hash_out.setPlainText(self._dt.hash_text(self.hash_in.toPlainText(), self.algo.currentText()))
        except Exception as e:
            self.hash_out.setPlainText(str(e))

    def _uuid(self) -> None:
        self.hash_out.setPlainText(self._dt.uuid4())

    def _ts(self) -> None:
        d = self._dt.timestamp_now()
        self.hash_out.setPlainText("\n".join(f"{k}: {v}" for k, v in d.items()))
