"""Application settings – theme, language (real translations)."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
    QCheckBox, QMessageBox, QSpinBox, QApplication,
)

from app.core.config import get_config, load_config
from app.core.logging import get_logger
from app.ui.theme import apply_theme
from app.ui.i18n import get_translator, tr

logger = get_logger(__name__)


def _lab(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet(
        "background: transparent; border: none; color: #94a3b8; font-size: 12px;"
    )
    return lab


class SettingsView(QWidget):
    def __init__(self, main_window=None) -> None:
        super().__init__()
        self._main = main_window
        self._build()
        self._load()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        self.title = QLabel(tr("settings.title"))
        self.title.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;"
        )
        layout.addWidget(self.title)

        row1 = QHBoxLayout()
        self.theme_lab = _lab(tr("settings.theme"))
        self.theme_lab.setFixedWidth(160)
        row1.addWidget(self.theme_lab)
        self.theme = QComboBox()
        self.theme.addItem(tr("theme.dark"), "dark")
        self.theme.addItem(tr("theme.light"), "light")
        row1.addWidget(self.theme, 1)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.lang_lab = _lab(tr("settings.language"))
        self.lang_lab.setFixedWidth(160)
        row2.addWidget(self.lang_lab)
        self.language = QComboBox()
        self.language.addItem("English", "en")
        self.language.addItem("فارسی", "fa")
        row2.addWidget(self.language, 1)
        layout.addLayout(row2)

        self.confirm_scans = QCheckBox(tr("settings.confirm_scans"))
        self.confirm_scans.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self.confirm_scans)

        row3 = QHBoxLayout()
        self.timeout_lab = _lab(tr("settings.timeout"))
        self.timeout_lab.setFixedWidth(160)
        row3.addWidget(self.timeout_lab)
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 60)
        row3.addWidget(self.timeout, 1)
        layout.addLayout(row3)

        row = QHBoxLayout()
        self.save_btn = QPushButton(tr("settings.save"))
        self.save_btn.setObjectName("primaryBtn")
        self.save_btn.clicked.connect(self._save)
        row.addWidget(self.save_btn)
        row.addStretch()
        layout.addLayout(row)

        note = QLabel(
            "Language updates menu and chrome labels immediately.\n"
            "Layout stays left-to-right for IT tooling readability."
        )
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

    def _load(self) -> None:
        cfg = get_config()
        try:
            theme = cfg.raw.get("ui", {}).get("theme", "dark")
            lang = cfg.raw.get("ui", {}).get("language", "en")
            confirm = cfg.raw.get("security", {}).get("require_confirmation_for_scans", True)
            timeout = cfg.raw.get("network", {}).get("default_timeout", 5)
        except Exception:
            theme, lang, confirm, timeout = "dark", "en", True, 5
        idx = self.theme.findData(str(theme))
        if idx >= 0:
            self.theme.setCurrentIndex(idx)
        idx = self.language.findData(str(lang))
        if idx >= 0:
            self.language.setCurrentIndex(idx)
        self.confirm_scans.setChecked(bool(confirm))
        self.timeout.setValue(int(float(timeout)))

    def _save(self) -> None:
        cfg = get_config()
        path = Path(cfg.root_dir) / "config.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data.setdefault("ui", {})["theme"] = self.theme.currentData()
            data.setdefault("ui", {})["language"] = self.language.currentData()
            data.setdefault("security", {})["require_confirmation_for_scans"] = self.confirm_scans.isChecked()
            data.setdefault("network", {})["default_timeout"] = float(self.timeout.value())
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            load_config()

            lang = self.language.currentData()
            get_translator().set_language(lang)

            app = QApplication.instance()
            if app:
                apply_theme(app, self.theme.currentData() or "dark")

            if self._main and hasattr(self._main, "retranslate_ui"):
                self._main.retranslate_ui()
            # refresh this page labels
            self.title.setText(tr("settings.title"))
            self.theme_lab.setText(tr("settings.theme"))
            self.lang_lab.setText(tr("settings.language"))
            self.confirm_scans.setText(tr("settings.confirm_scans"))
            self.timeout_lab.setText(tr("settings.timeout"))
            self.save_btn.setText(tr("settings.save"))

            QMessageBox.information(self, tr("settings.title"), tr("settings.saved"))
        except Exception as exc:
            QMessageBox.warning(self, "Settings", f"Failed: {exc}")
