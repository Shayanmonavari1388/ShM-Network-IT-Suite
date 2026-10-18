"""Professional Dark / Light theme – polished IT Suite look."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication


DARK_STYLESHEET = """
/* Base */
QWidget {
    background-color: #0f0f14;
    color: #e2e8f0;
    font-family: "Segoe UI", "Tahoma", "IRANSans", sans-serif;
    font-size: 13px;
}
QMainWindow { background-color: #0f0f14; }
QLabel {
    background: transparent;
    border: none;
    color: #cdd6f4;
}
QFormLayout QLabel, QGroupBox QLabel, QFrame QLabel {
    background-color: transparent;
    border: none;
    padding: 0px;
    margin: 0px;
    color: #94a3b8;
}
QWidget#sidePanel QLabel {
    background: transparent;
    border: none;
}

/* Header / Toolbar */
QToolBar QWidget { background: transparent; border: none; }
QToolBar {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #151520, stop:1 #1a1a28);
    border: none;
    border-bottom: 1px solid #2a2a3c;
    spacing: 8px;
    padding: 6px 12px;
    min-height: 48px;
}
QToolBar QLabel {
    color: #7dd3fc;
    font-weight: 700;
    font-size: 14px;
    padding-left: 4px;
}
QToolBar QLineEdit {
    background-color: #12121a;
    border: 1px solid #2a2a3c;
    border-radius: 8px;
    padding: 8px 14px;
    min-width: 280px;
    color: #e2e8f0;
}
QToolBar QLineEdit:focus {
    border: 1px solid #38bdf8;
    background-color: #151520;
}

/* Sidebar */
QTreeWidget {
    background-color: #13131c;
    border: none;
    border-right: 1px solid #2a2a3c;
    outline: none;
    padding: 10px 6px;
    font-size: 13px;
}
QTreeWidget::item {
    height: 34px;
    padding-left: 10px;
    border-radius: 8px;
    margin: 2px 6px;
    color: #cbd5e1;
}
QTreeWidget::item:hover {
    background-color: #1e1e2e;
}
QTreeWidget::item:selected {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #0ea5e9, stop:1 #38bdf8);
    color: #0f0f14;
    font-weight: 700;
}
QTreeWidget::branch { background: transparent; }

/* Cards / GroupBox */
QGroupBox {
    background-color: #161622;
    border: 1px solid #2a2a3c;
    border-radius: 12px;
    margin-top: 16px;
    padding: 18px 14px 14px 14px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 16px;
    padding: 0 10px;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.8px;
}

/* Tables */
QTableWidget {
    background-color: #12121a;
    border: 1px solid #2a2a3c;
    border-radius: 10px;
    gridline-color: #1e1e2e;
    outline: none;
}
QTableWidget::item { padding: 8px 12px; }
QTableWidget::item:selected {
    background-color: #1e3a5f;
    color: #e0f2fe;
}
QHeaderView::section {
    background-color: #161622;
    color: #94a3b8;
    padding: 10px 12px;
    border: none;
    border-bottom: 1px solid #2a2a3c;
    font-weight: 700;
    font-size: 11px;
}
QTableWidget::item:alternate { background-color: #15151f; }

/* Inputs */
QLineEdit, QSpinBox, QComboBox {
    background-color: #12121a;
    border: 1px solid #2a2a3c;
    border-radius: 8px;
    padding: 8px 14px;
    color: #e2e8f0;
    selection-background-color: #0ea5e9;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #38bdf8;
}
QComboBox::drop-down {
    border: none;
    width: 28px;
}
QComboBox QAbstractItemView {
    background-color: #161622;
    border: 1px solid #2a2a3c;
    selection-background-color: #0ea5e9;
    selection-color: #0f0f14;
    padding: 4px;
}
QTextEdit, QPlainTextEdit {
    background-color: #12121a;
    border: 1px solid #2a2a3c;
    border-radius: 10px;
    padding: 12px;
    color: #e2e8f0;
    font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
    font-size: 12px;
}

/* Buttons */
QPushButton {
    background-color: #1e1e2e;
    border: 1px solid #3a3a4c;
    border-radius: 8px;
    padding: 9px 20px;
    color: #e2e8f0;
    font-weight: 600;
    min-height: 18px;
}
QPushButton:hover {
    background-color: #2a2a3c;
    border-color: #4a4a5c;
}
QPushButton:pressed {
    background-color: #0ea5e9;
    color: #0f0f14;
}
QPushButton:disabled {
    background-color: #15151f;
    color: #4a5568;
    border-color: #2a2a3c;
}
QPushButton#primaryBtn {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #0ea5e9, stop:1 #38bdf8);
    color: #0f0f14;
    border: none;
    font-weight: 700;
}
QPushButton#primaryBtn:hover {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #38bdf8, stop:1 #7dd3fc);
}
QPushButton#primaryBtn:pressed {
    background-color: #0284c7;
}
QPushButton#dangerBtn {
    background-color: #f43f5e;
    color: #fff;
    border: none;
}
QPushButton#dangerBtn:hover { background-color: #fb7185; }

/* Progress */
QProgressBar {
    background: #1e1e2e;
    border: none;
    border-radius: 6px;
    height: 10px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #0ea5e9, stop:1 #22d3ee);
    border-radius: 6px;
}

/* Status Bar */
QStatusBar {
    background-color: #13131c;
    border-top: 1px solid #2a2a3c;
    color: #94a3b8;
    font-size: 12px;
    padding: 4px 10px;
}
QStatusBar QLabel {
    background: transparent;
    border: none;
    padding: 0 12px;
    color: #94a3b8;
}

/* Menu */
QMenuBar {
    background-color: #13131c;
    border-bottom: 1px solid #2a2a3c;
    padding: 2px;
}
QMenuBar::item {
    padding: 7px 14px;
    border-radius: 6px;
}
QMenuBar::item:selected { background-color: #1e1e2e; }
QMenu {
    background-color: #161622;
    border: 1px solid #2a2a3c;
    border-radius: 10px;
    padding: 8px;
}
QMenu::item {
    padding: 9px 28px 9px 16px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #0ea5e9;
    color: #0f0f14;
}
QMenu::separator {
    height: 1px;
    background: #2a2a3c;
    margin: 6px 12px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: #0f0f14;
    width: 11px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #3a3a4c;
    border-radius: 5px;
    min-height: 36px;
}
QScrollBar::handle:vertical:hover { background: #5a5a6c; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #0f0f14;
    height: 11px;
}
QScrollBar::handle:horizontal {
    background: #3a3a4c;
    border-radius: 5px;
    min-width: 36px;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #2a2a3c;
    border-radius: 10px;
    background: #12121a;
    top: -1px;
}
QTabBar::tab {
    background: #161622;
    color: #94a3b8;
    padding: 10px 22px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 3px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background: #1e1e2e;
    color: #7dd3fc;
}
QTabBar::tab:hover:!selected { background: #1a1a28; }

/* List */
QListWidget {
    background-color: #12121a;
    border: 1px solid #2a2a3c;
    border-radius: 10px;
    outline: none;
}
QListWidget::item {
    padding: 11px 14px;
    border-radius: 6px;
    margin: 2px 4px;
}
QListWidget::item:selected {
    background-color: #0ea5e9;
    color: #0f0f14;
}
QListWidget::item:hover:!selected { background-color: #1e1e2e; }

/* Splitter / CheckBox */
QSplitter::handle {
    background-color: #2a2a3c;
    width: 2px;
}
QSplitter::handle:hover { background-color: #0ea5e9; }
QCheckBox { spacing: 8px; color: #cbd5e1; }
QCheckBox::indicator {
    width: 18px; height: 18px;
    border-radius: 4px;
    border: 1px solid #3a3a4c;
    background: #12121a;
}
QCheckBox::indicator:checked {
    background: #0ea5e9;
    border-color: #0ea5e9;
}

/* Named labels */
QLabel#pageTitle {
    font-size: 22px;
    font-weight: 800;
    color: #f1f5f9;
    padding: 4px 0;
}
QLabel#sectionTitle {
    font-size: 11px;
    font-weight: 700;
    color: #94a3b8;
    letter-spacing: 1px;
}
QLabel#metricValue {
    font-size: 24px;
    font-weight: 800;
    color: #7dd3fc;
}
QLabel#successLabel { color: #4ade80; }
QLabel#warningLabel { color: #fbbf24; }
QLabel#errorLabel { color: #f43f5e; }

/* MessageBox */
QMessageBox {
    background-color: #161622;
}
QMessageBox QLabel { color: #e2e8f0; }
"""

LIGHT_STYLESHEET = """
QWidget {
    background-color: #f8fafc;
    color: #0f172a;
    font-family: "Segoe UI", "Tahoma", "IRANSans", sans-serif;
    font-size: 13px;
}
QMainWindow { background-color: #f8fafc; }
QLabel { background: transparent; background-color: transparent; border: none; padding: 0; margin: 0; }
QFormLayout QLabel, QGroupBox QLabel {
    background: transparent; color: #64748b;
}
QToolBar {
    background: #ffffff;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    spacing: 8px;
    padding: 6px 12px;
    min-height: 48px;
}
QToolBar QLabel { color: #0284c7; font-weight: 700; font-size: 14px; }
QToolBar QLineEdit {
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 8px 14px;
    min-width: 280px;
}
QToolBar QLineEdit:focus { border: 1px solid #0ea5e9; }
QTreeWidget {
    background: #ffffff;
    border: none;
    border-right: 1px solid #e2e8f0;
    outline: none;
    padding: 10px 6px;
}
QTreeWidget::item {
    height: 34px;
    padding-left: 10px;
    border-radius: 8px;
    margin: 2px 6px;
}
QTreeWidget::item:hover { background: #f1f5f9; }
QTreeWidget::item:selected {
    background: #0ea5e9;
    color: white;
    font-weight: 700;
}
QGroupBox {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    margin-top: 16px;
    padding: 18px 14px 14px 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 16px;
    padding: 0 10px;
    color: #64748b;
    font-size: 11px;
    font-weight: 600;
}
QTableWidget {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
QTableWidget::item:selected { background: #0ea5e9; color: white; }
QHeaderView::section {
    background: #f8fafc;
    color: #64748b;
    padding: 10px 12px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    font-weight: 700;
}
QLineEdit, QSpinBox, QComboBox {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 8px 14px;
}
QLineEdit:focus, QSpinBox:focus { border: 1px solid #0ea5e9; }
QTextEdit, QPlainTextEdit {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 12px;
    font-family: "Cascadia Code", "Consolas", monospace;
}
QPushButton {
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 9px 20px;
    font-weight: 600;
}
QPushButton:hover { background: #e2e8f0; }
QPushButton:pressed { background: #0ea5e9; color: white; }
QPushButton#primaryBtn {
    background: #0ea5e9;
    color: white;
    border: none;
    font-weight: 700;
}
QPushButton#primaryBtn:hover { background: #0284c7; }
QStatusBar {
    background: #ffffff;
    border-top: 1px solid #e2e8f0;
    color: #64748b;
}
QMenuBar { background: #ffffff; border-bottom: 1px solid #e2e8f0; }
QMenuBar::item:selected { background: #f1f5f9; }
QMenu {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
QMenu::item:selected { background: #0ea5e9; color: white; }
QTabBar::tab {
    background: #f1f5f9;
    color: #64748b;
    padding: 10px 22px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}
QTabBar::tab:selected { background: #ffffff; color: #0284c7; font-weight: 700; }
QProgressBar {
    background: #e2e8f0;
    border: none;
    border-radius: 6px;
    height: 10px;
}
QProgressBar::chunk {
    background: #0ea5e9;
    border-radius: 6px;
}
QLabel#pageTitle {
    font-size: 22px;
    font-weight: 800;
    color: #0f172a;
}
QCheckBox::indicator {
    width: 18px; height: 18px;
    border-radius: 4px;
    border: 1px solid #cbd5e1;
    background: #fff;
}
QCheckBox::indicator:checked {
    background: #0ea5e9;
    border-color: #0ea5e9;
}
"""


class ThemeManager:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self._current = "dark"

    def apply(self, theme: str = "dark") -> None:
        self._current = theme if theme in ("dark", "light") else "dark"
        sheet = DARK_STYLESHEET if self._current == "dark" else LIGHT_STYLESHEET
        self.app.setStyleSheet(sheet)

    @property
    def current(self) -> str:
        return self._current


def apply_theme(app: QApplication, theme: str = "dark") -> ThemeManager:
    mgr = ThemeManager(app)
    mgr.apply(theme if theme in ("dark", "light") else "dark")
    return mgr
