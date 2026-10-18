from __future__ import annotations
from app.ui.i18n import tr
"""Modern Dashboard – hero banner + metric cards."""


import platform
import time
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

import psutil

from app.services.network.interfaces import InterfaceService
from app.platform.base import PlatformAdapter
from app.core.logging import get_logger
from app.core.version import __version__, APP_NAME

logger = get_logger(__name__)

# accent colors per card type
ACCENTS = {
    "cpu": "#38bdf8",
    "ram": "#a78bfa",
    "disk": "#34d399",
    "uptime": "#fbbf24",
    "local_ip": "#22d3ee",
    "gateway": "#fb7185",
    "dns": "#818cf8",
    "hostname": "#4ade80",
    "adapters": "#f472b6",
    "os": "#94a3b8",
}


class MetricCard(QFrame):
    # labels: transparent, no border
    def __init__(self, title: str, icon: str = "●", accent: str = "#38bdf8", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.setMinimumHeight(118)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._accent = accent
        self.setStyleSheet(f"""
            QFrame#metricCard {{
                background-color: #161622;
                border: 1px solid #2a2a3c;
                border-radius: 14px;
                border-left: 3px solid {accent};
            }}
            QFrame#metricCard:hover {{
                border: 1px solid #3a3a4c;
                border-left: 3px solid {accent};
                background-color: #1a1a28;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        header = QHBoxLayout()
        self.icon_label = QLabel(icon)
        self.icon_label.setStyleSheet(f"font-size: 15px; color: {accent};")
        header.addWidget(self.icon_label)
        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet("background:transparent;border:none;" + 
            "font-size: 10px; font-weight: 700; color: #94a3b8; letter-spacing: 1px;"
        )
        header.addWidget(self.title_label)
        header.addStretch()
        layout.addLayout(header)

        self.value_label = QLabel("—")
        self.value_label.setStyleSheet(
            f"font-size: 22px; font-weight: 800; color: {accent}; padding-top: 6px;"
        )
        layout.addWidget(self.value_label)

        self.sub_label = QLabel("")
        self.sub_label.setStyleSheet("font-size: 11px; color: #64748b;")
        self.sub_label.setWordWrap(True)
        layout.addWidget(self.sub_label)

    def set_value(self, value: str, subtitle: str = "") -> None:
        self.value_label.setText(value)
        self.sub_label.setText(subtitle)

    def set_color(self, color: str) -> None:
        self.value_label.setStyleSheet(
            f"font-size: 22px; font-weight: 800; color: {color}; padding-top: 6px;"
        )


class DashboardView(QWidget):
    def __init__(self, iface_service: InterfaceService, adapter: PlatformAdapter) -> None:
        super().__init__()
        self._iface = iface_service
        self._adapter = adapter
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(18)

        hero = QFrame()
        hero.setObjectName("heroBanner")
        hero.setMinimumHeight(100)
        hero.setStyleSheet("""
            QFrame#heroBanner {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 #0c4a6e, stop:0.5 #164e63, stop:1 #1e1b4b);
                border-radius: 16px;
                border: 1px solid #1e3a5f;
            }
        """)
        hero_lay = QVBoxLayout(hero)
        hero_lay.setContentsMargins(24, 18, 24, 18)
        hero_lay.setSpacing(6)

        top = QHBoxLayout()
        welcome = QLabel(f"Welcome to {APP_NAME}")
        welcome.setStyleSheet("font-size: 20px; font-weight: 800; color: #f0f9ff; background: transparent;")
        top.addWidget(welcome)
        top.addStretch()
        self.status_badge = QLabel("●  Online")
        self.status_badge.setStyleSheet(
            "font-size: 12px; color: #4ade80; font-weight: 700; padding: 6px 14px;"
            "background: rgba(15,23,42,0.5); border-radius: 12px; border: 1px solid #166534;"
        )
        top.addWidget(self.status_badge)
        hero_lay.addLayout(top)

        sub = QLabel(f"Unified Network · System · Security Workstation   ·   v{__version__}")
        sub.setStyleSheet("font-size: 12px; color: #bae6fd; background: transparent;")
        hero_lay.addWidget(sub)
        root.addWidget(hero)

        sec = QLabel("SYSTEM OVERVIEW")
        sec.setStyleSheet("font-size: 11px; font-weight: 700; color: #64748b; letter-spacing: 1.2px;")
        root.addWidget(sec)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(container)
        self.grid.setSpacing(14)
        self.grid.setContentsMargins(0, 0, 0, 8)

        defs = [
            ("cpu", "CPU", "◆"),
            ("ram", "Memory", "▣"),
            ("disk", "Disk", "▤"),
            ("uptime", "Uptime", "⏱"),
            ("local_ip", "Local IP", "◉"),
            ("public_ip", "Public IP", "🌐"),
            ("gateway", "Gateway", "▻"),
            ("dns", "DNS", "◎"),
            ("hostname", "Hostname", "⌂"),
            ("adapters", "Adapters", "⇄"),
            ("os", "Operating System", "⚙"),
        ]
        self.cards = {}
        for key, title, icon in defs:
            self.cards[key] = MetricCard(title, icon, ACCENTS.get(key, "#38bdf8"))

        positions = [
            (0, 0, "cpu"), (0, 1, "ram"), (0, 2, "disk"), (0, 3, "uptime"),
            (1, 0, "local_ip"), (1, 1, "public_ip"), (1, 2, "gateway"), (1, 3, "dns"),
            (2, 0, "hostname"), (2, 1, "adapters"), (2, 2, "os"),
        ]
        for r, c, key in positions:
            self.grid.addWidget(self.cards[key], r, c)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.grid.setColumnStretch(2, 1)
        self.grid.setColumnStretch(3, 1)

        scroll.setWidget(container)
        root.addWidget(scroll, 1)
        self.refresh()

    def refresh(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            self.cards["cpu"].set_value(f"{cpu:.0f}%", f"{psutil.cpu_count()} cores")
            self.cards["cpu"].set_color("#f43f5e" if cpu > 85 else ("#fbbf24" if cpu > 60 else ACCENTS["cpu"]))

            mem = psutil.virtual_memory()
            self.cards["ram"].set_value(
                f"{mem.percent:.0f}%",
                f"{mem.used / (1024**3):.1f} / {mem.total / (1024**3):.1f} GB",
            )
            self.cards["ram"].set_color("#f43f5e" if mem.percent > 85 else ACCENTS["ram"])

            try:
                disk = psutil.disk_usage("/")
            except Exception:
                disk = psutil.disk_usage("C:\\") if platform.system() == "Windows" else None
            if disk:
                self.cards["disk"].set_value(
                    f"{disk.percent:.0f}%",
                    f"{disk.used / (1024**3):.0f} / {disk.total / (1024**3):.0f} GB",
                )
                self.cards["disk"].set_color("#f43f5e" if disk.percent > 90 else ACCENTS["disk"])

            boot = psutil.boot_time()
            up = int(time.time() - boot)
            days, rem = divmod(up, 86400)
            hours, rem = divmod(rem, 3600)
            mins, _ = divmod(rem, 60)
            self.cards["uptime"].set_value(f"{days}d {hours}h", f"{mins}m")

            try:
                ipv4 = self._iface.primary_ipv4() if hasattr(self._iface, "primary_ipv4") else None
                if not ipv4:
                    ifaces = self._iface.list_interfaces()
                    for i in ifaces:
                        addrs = getattr(i, "ipv4", None) or getattr(i, "addresses", [])
                        if isinstance(addrs, list) and addrs:
                            ipv4 = addrs[0] if not isinstance(addrs[0], dict) else addrs[0].get("ip")
                            break
                        ip = getattr(i, "ip", None) or getattr(i, "address", None)
                        if ip and not str(ip).startswith("127."):
                            ipv4 = ip
                            break
                self.cards["local_ip"].set_value(str(ipv4 or "—"))
            except Exception:
                self.cards["local_ip"].set_value("—")

            try:
                gw = self._adapter.get_default_gateway() if hasattr(self._adapter, "get_default_gateway") else None
                self.cards["gateway"].set_value(str(gw or "—"))
            except Exception:
                self.cards["gateway"].set_value("—")

            try:
                dns = self._adapter.get_dns_servers() if hasattr(self._adapter, "get_dns_servers") else []
                dns_s = ", ".join(dns[:2]) if dns else "—"
                self.cards["dns"].set_value(dns_s[:28], f"{len(dns)} server(s)" if dns else "")
            except Exception:
                self.cards["dns"].set_value("—")

            self.cards["hostname"].set_value(platform.node() or "—")

            try:
                ifaces = self._iface.list_interfaces()
                self.cards["adapters"].set_value(str(len(ifaces)), "network adapters")
            except Exception:
                self.cards["adapters"].set_value("—")

            try:
                from app.services.network import PublicIPService
                pip = PublicIPService().lookup(timeout=3.0)
                if pip.success:
                    self.cards["public_ip"].set_value(pip.ip, f"{pip.source} · {pip.latency_ms:.0f} ms")
                else:
                    self.cards["public_ip"].set_value("—", (pip.error or "offline")[:40])
            except Exception as exc:
                self.cards["public_ip"].set_value("—", str(exc)[:40])

            self.cards["os"].set_value(
                platform.system(),
                f"{platform.release()} · {platform.machine()}",
            )
        except Exception as exc:
            logger.debug("Dashboard refresh: %s", exc)
