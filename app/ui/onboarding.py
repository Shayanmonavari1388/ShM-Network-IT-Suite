"""First-run guided tour – introduce the whole suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QWidget, QFrame, QCheckBox,
)

from app.core.config import get_config
from app.ui.i18n import tr, get_translator


def _flag_path() -> Path:
    return Path(get_config().root_dir) / "data" / ".onboarding_done"


def should_show_onboarding() -> bool:
    return not _flag_path().exists()


def mark_onboarding_done() -> None:
    p = _flag_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("1", encoding="utf-8")


PAGES_EN = [
    {
        "title": "Welcome to Sh.M Network & IT Suite",
        "body": (
            "Toolkit for network, system, and security work — "
            "IT admins, system administrators and security teams.\n\n"
            "Everything runs locally on your machine — no cloud account required."
        ),
    },
    {
        "title": "Sidebar navigation",
        "body": (
            "Use the left sidebar to open tools:\n\n"
            "• NETWORK — interfaces, ping, discovery, DNS, Wi-Fi, port scan, Network Map\n"
            "• SYSTEM — processes, services, performance, Docker, remote\n"
            "• SECURITY — firewall, ports, Nmap, packet capture, SSH\n"
            "• TOOLS — IP calculator, HTTP, TLS, reports, automation\n\n"
            "Click a category to expand it, then click a tool."
        ),
    },
    {
        "title": "Network Map",
        "body": (
            "NETWORK → Network Map lets you draw your topology:\n\n"
            "1. Choose a device type (PC, Switch, Router…)\n"
            "2. Click + Device\n"
            "3. Drag nodes on the canvas\n"
            "4. Turn on Draw Link and click two devices\n"
            "5. Double-click a node to set name / IP\n"
            "6. Save Map to keep your diagram\n\n"
            "Names are numbered per type: PC 1, Switch 1, Router 1…"
        ),
    },
    {
        "title": "Diagnostics & discovery",
        "body": (
            "• Ping / Traceroute — reachability tests\n"
            "• Discovery — find hosts on your LAN (ARP / ping)\n"
            "• Inventory — saved host list + export CSV/JSON\n"
            "• Bandwidth — live traffic per network adapter\n"
            "• Port Scanner — check open ports (authorized use only)"
        ),
    },
    {
        "title": "Security tools",
        "body": (
            "Firewall rules, listening ports, Defender status, Nmap (if installed), "
            "packet capture (if Wireshark/tshark is installed), and SSH sessions.\n\n"
            "Scans that can affect systems ask for confirmation. "
            "Only use them on networks you own or are authorized to test."
        ),
    },
    {
        "title": "Search, language & help",
        "body": (
            "• Top search bar (Ctrl+K style) — type map, ping, ssh…\n"
            "• Settings — theme (dark/light) and language (English / فارسی)\n"
            "• Help → Guided Tour — open this tutorial again anytime\n\n"
            "You're ready. Explore the sidebar and build your first network map!"
        ),
    },
]

PAGES_FA = [
    {
        "title": "به مجموعه شبکه و IT ش.م خوش آمدید",
        "body": (
            "این یک ایستگاه کاری یکپارچه برای مهندسان شبکه، مدیران IT، "
            "مدیران سیستم و تیم‌های امنیت است.\n\n"
            "همه‌چیز روی سیستم خودتان اجرا می‌شود — نیازی به حساب ابری نیست."
        ),
    },
    {
        "title": "منوی کناری",
        "body": (
            "از سایدبار سمت چپ ابزارها را باز کنید:\n\n"
            "• شبکه — اینترفیس، پینگ، کشف، DNS، وای‌فای، اسکن پورت، نقشه شبکه\n"
            "• سیستم — پردازش‌ها، سرویس‌ها، کارایی، داکر، دسترسی از راه دور\n"
            "• امنیت — فایروال، پورت‌ها، Nmap، ضبط بسته، SSH\n"
            "• ابزارها — ماشین‌حساب IP، HTTP، TLS، گزارش، اتوماسیون\n\n"
            "روی دسته کلیک کنید تا باز شود، سپس ابزار را انتخاب کنید."
        ),
    },
    {
        "title": "نقشه شبکه",
        "body": (
            "شبکه → نقشه شبکه برای ترسیم توپولوژی:\n\n"
            "۱. نوع دستگاه را انتخاب کنید (کامپیوتر، سویچ، روتر…)\n"
            "۲. دکمه + Device را بزنید\n"
            "۳. نودها را روی بوم جابه‌جا کنید\n"
            "۴. Draw Link را روشن کنید و دو دستگاه را کلیک کنید\n"
            "۵. دابل‌کلیک روی نود برای نام و IP\n"
            "۶. Save Map برای ذخیره نقشه\n\n"
            "نام‌ها بر اساس نوع شماره می‌خورند: کامپیوتر ۱، سویچ ۱، روتر ۱…"
        ),
    },
    {
        "title": "عیب‌یابی و کشف",
        "body": (
            "• پینگ / مسیریابی — تست دسترسی\n"
            "• کشف شبکه — پیدا کردن میزبان‌های LAN\n"
            "• فهرست دارایی‌ها — ذخیره و خروجی CSV/JSON\n"
            "• پهنای باند — ترافیک زنده هر کارت شبکه\n"
            "• اسکن پورت — فقط در شبکه مجاز"
        ),
    },
    {
        "title": "ابزارهای امنیتی",
        "body": (
            "قوانین فایروال، پورت‌های باز، وضعیت Defender، Nmap (در صورت نصب)، "
            "ضبط بسته (در صورت نصب tshark) و نشست SSH.\n\n"
            "اسکن‌های حساس تأیید می‌خواهند. "
            "فقط روی شبکه‌ای که مالک آن هستید یا مجوز دارید استفاده کنید."
        ),
    },
    {
        "title": "جستجو، زبان و راهنما",
        "body": (
            "• نوار جستجوی بالا — بنویسید map، ping، ssh…\n"
            "• تنظیمات — پوسته و زبان (English / فارسی)\n"
            "• Help → Guided Tour — همین آموزش را دوباره باز کنید\n\n"
            "آماده هستید. از سایدبار شروع کنید و اولین نقشه شبکه را بسازید!"
        ),
    },
]


class OnboardingDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("app.name", "Sh.M Network & IT Suite"))
        self.setMinimumSize(560, 420)
        self.resize(620, 460)
        self.setModal(True)

        lang = get_translator().language
        self.pages = PAGES_FA if lang == "fa" else PAGES_EN
        self._idx = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        self.badge = QLabel("GUIDED TOUR" if lang != "fa" else "آموزش راهنما")
        self.badge.setStyleSheet(
            "color: #38bdf8; font-size: 11px; font-weight: 700; letter-spacing: 1px; "
            "background: transparent; border: none;"
        )
        root.addWidget(self.badge)

        self.title = QLabel()
        self.title.setWordWrap(True)
        self.title.setStyleSheet(
            "font-size: 20px; font-weight: 800; color: #f1f5f9; "
            "background: transparent; border: none;"
        )
        root.addWidget(self.title)

        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.body.setStyleSheet(
            "font-size: 13px; color: #cbd5e1; line-height: 1.45; "
            "background: transparent; border: none; padding: 8px 0;"
        )
        root.addWidget(self.body, 1)

        self.progress = QLabel()
        self.progress.setStyleSheet("color: #64748b; font-size: 11px; background: transparent; border: none;")
        root.addWidget(self.progress)

        self.dont_show = QCheckBox(
            "Don't show again on startup" if lang != "fa" else "دیگر در شروع نشان نده"
        )
        self.dont_show.setChecked(True)
        self.dont_show.setStyleSheet("background: transparent; border: none; color: #94a3b8;")
        root.addWidget(self.dont_show)

        nav = QHBoxLayout()
        self.btn_back = QPushButton("← Back" if lang != "fa" else "→ قبلی")
        self.btn_back.clicked.connect(self._back)
        nav.addWidget(self.btn_back)
        nav.addStretch()
        self.btn_skip = QPushButton("Skip" if lang != "fa" else "رد کردن")
        self.btn_skip.clicked.connect(self._finish)
        nav.addWidget(self.btn_skip)
        self.btn_next = QPushButton("Next →" if lang != "fa" else "بعدی ←")
        self.btn_next.setObjectName("primaryBtn")
        self.btn_next.clicked.connect(self._next)
        nav.addWidget(self.btn_next)
        root.addLayout(nav)

        self.setStyleSheet(
            "QDialog { background-color: #12121a; }"
            "QPushButton { background: #1e1e2e; color: #e2e8f0; border: 1px solid #2a2a3c; "
            "border-radius: 8px; padding: 8px 16px; font-weight: 600; }"
            "QPushButton:hover { border-color: #38bdf8; color: #7dd3fc; }"
            "QPushButton#primaryBtn { background: #0ea5e9; color: #0f0f14; border: none; }"
            "QPushButton#primaryBtn:hover { background: #38bdf8; }"
        )
        self._show_page()

    def _show_page(self) -> None:
        page = self.pages[self._idx]
        self.title.setText(page["title"])
        self.body.setText(page["body"])
        self.progress.setText(f"{self._idx + 1} / {len(self.pages)}")
        self.btn_back.setEnabled(self._idx > 0)
        last = self._idx >= len(self.pages) - 1
        lang = get_translator().language
        if last:
            self.btn_next.setText("Start" if lang != "fa" else "شروع")
        else:
            self.btn_next.setText("Next →" if lang != "fa" else "بعدی ←")

    def _back(self) -> None:
        if self._idx > 0:
            self._idx -= 1
            self._show_page()

    def _next(self) -> None:
        if self._idx < len(self.pages) - 1:
            self._idx += 1
            self._show_page()
        else:
            self._finish()

    def _finish(self) -> None:
        if self.dont_show.isChecked():
            mark_onboarding_done()
        self.accept()


def show_onboarding(parent=None, force: bool = False) -> None:
    if force or should_show_onboarding():
        dlg = OnboardingDialog(parent)
        dlg.exec()
