"""Main application window – professional IT Suite layout."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QAction, QKeySequence, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QStackedWidget, QListWidget, QListWidgetItem,
    QFrame,
)

from app.core.config import get_config
from app.core.logging import get_logger
from app.core.version import APP_NAME, __version__
from app.ui.i18n import tr, get_translator
from app.ui.onboarding import show_onboarding, should_show_onboarding
from app.ui.theme import apply_theme
from app.ui.views.dashboard import DashboardView
from app.ui.views.interfaces import InterfacesView
from app.ui.views.ping import PingView
from app.ui.views.projects import ProjectsView
from app.ui.views.discovery import DiscoveryView
from app.ui.views.dns_view import DNSView
from app.ui.views.wifi_view import WiFiView
from app.ui.views.calculator import CalculatorView
from app.ui.views.processes import ProcessesView
from app.ui.views.services_view import ServicesView
from app.ui.views.monitor import MonitorView
from app.ui.views.system_view import SystemView
from app.ui.views.security_view import SecurityOverviewView, FirewallRulesView, PortsView
from app.ui.views.portscan import PortScanView
from app.ui.views.http_view import HttpView
from app.ui.views.tls_view import TLSView
from app.ui.views.devtools_view import DevToolsView
from app.ui.views.ops_view import DockerView, RemoteView, ReportsView, AutomationView, APILabView
from app.ui.views.advanced_view import SSHView, NmapView, PcapView
from app.ui.views.settings_view import SettingsView
from app.ui.views.topology_view import TopologyView
from app.ui.views.inventory_view import InventoryView
from app.ui.views.bandwidth_view import BandwidthView
from app.ui.views.nettools_view import NetToolsView
from app.ui.views.sec_audit_view import SecAuditView
from app.ui.views.it_toolkit_view import ITToolkitView
from app.ui.views.exploit_view import ExploitFrameworkView
from app.ui.views.traffic_view import TrafficAnalyzerView
from app.ui.views.protocols_view import ProtocolsView
from app.ui.views.linux_admin_view import LinuxAdminView
from app.services.network import InterfaceService
from app.platform import get_platform_adapter
import psutil

logger = get_logger(__name__)

def _safe_view(factory, name: str) -> QWidget:
    # failed view → error widget so startup continues
    try:
        return factory()
    except Exception as exc:
        logger.exception("Failed to create view %s", name)
        w = QWidget()
        lay = QVBoxLayout(w)
        lab = QLabel(f"View «{name}» failed to load:\n{exc}")
        lab.setWordWrap(True)
        lab.setStyleSheet("color: #f38ba8; padding: 24px; font-size: 14px;")
        lay.addWidget(lab)
        lay.addStretch()
        return w




class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._apply_window_icon()

        self.setWindowTitle(f"{APP_NAME}  ·  v{__version__}")
        self.resize(1360, 860)
        self.setMinimumSize(1024, 640)

        self._cfg = get_config()
        self._translator = get_translator()
        self._translator.set_language(self._cfg.language)

        self._iface_service = InterfaceService()
        self._adapter = get_platform_adapter()

        self._build_toolbar()
        self._build_ui()
        self._build_menu()
        self._build_status()
        self._start_status_timer()

        # Default to dark theme for IT tools
        theme = self._cfg.theme if self._cfg.theme in ("dark", "light") else "dark"
        apply_theme(QApplication.instance(), theme)

        # Language strings only; keep LTR layout for IT tools

        logger.info("MainWindow initialized")


    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not getattr(self, "_onboarding_checked", False):
            self._onboarding_checked = True
            # defer so window paints first
            QTimer.singleShot(400, self._maybe_onboarding)

    def _maybe_onboarding(self) -> None:
        try:
            if should_show_onboarding():
                show_onboarding(self, force=True)
        except Exception:
            pass

    def _show_guided_tour(self) -> None:
        show_onboarding(self, force=True)

    def _build_toolbar(self) -> None:
        from PySide6.QtWidgets import QSizePolicy

        tb = QToolBar("Main")
        tb.setMovable(False)
        tb.setFloatable(False)
        tb.setStyleSheet(
            "QToolBar { background-color: #151520; border: none; border-bottom: 1px solid #2a2a3c; spacing: 8px; padding: 6px 10px; }"
            "QToolBar QWidget { background: transparent; }"
        )
        self.addToolBar(tb)

        self._logo_label = QLabel("  ⬡  " + tr("app.name", APP_NAME))
        self._logo_label.setStyleSheet(
            "font-size: 15px; font-weight: 800; color: #7dd3fc; padding: 0 10px; background: transparent; border: none;"
        )
        tb.addWidget(self._logo_label)

        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText(tr("search.placeholder"))
        self.search_bar.setClearButtonEnabled(True)
        self.search_bar.setFixedWidth(320)
        self.search_bar.setStyleSheet(
            "QLineEdit { background-color: #12121a; border: 1px solid #2a2a3c; border-radius: 8px; "
            "padding: 8px 14px; color: #e2e8f0; }"
            "QLineEdit:focus { border: 1px solid #38bdf8; }"
        )
        self.search_bar.returnPressed.connect(self._on_search)
        self.search_bar.textChanged.connect(self._on_search_text)
        tb.addWidget(self.search_bar)

        self._search_popup = QListWidget(self)
        # Tool + ShowWithoutActivating: don't steal keystrokes from the search box
        self._search_popup.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self._search_popup.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._search_popup.setFocusPolicy(Qt.NoFocus)
        self._search_popup.setMinimumWidth(320)
        self._search_popup.setMaximumHeight(280)
        self._search_popup.itemClicked.connect(self._on_search_item)
        self._search_popup.hide()
        self.search_bar.installEventFilter(self)

        stretch = QWidget()
        stretch.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        stretch.setStyleSheet("background: transparent; border: none;")
        tb.addWidget(stretch)

        self._ver_label = QLabel(f"v{__version__}")
        self._ver_label.setStyleSheet(
            "color: #64748b; font-size: 11px; font-weight: 600; background: transparent; border: none; padding-right: 8px;"
        )
        tb.addWidget(self._ver_label)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)

        # Sidebar
        self.sidebar = QTreeWidget()
        self.sidebar.setHeaderHidden(True)
        self.sidebar.setMinimumWidth(220)
        self.sidebar.setMaximumWidth(280)
        self.sidebar.setIndentation(16)
        self.sidebar.setAnimated(True)
        self.sidebar.setExpandsOnDoubleClick(False)
        self._populate_sidebar()
        self.sidebar.itemClicked.connect(self._on_sidebar_click)
        splitter.addWidget(self.sidebar)

        # Content
        self.stack = QStackedWidget()
        self.dashboard_view = _safe_view(lambda: DashboardView(self._iface_service, self._adapter), 'dashboard')
        self.interfaces_view = _safe_view(lambda: InterfacesView(self._iface_service), 'interfaces')
        self.ping_view = _safe_view(PingView, 'ping')
        self.projects_view = _safe_view(ProjectsView, 'projects')
        self.discovery_view = _safe_view(DiscoveryView, 'discovery')
        self.dns_view = _safe_view(DNSView, 'dns')
        self.wifi_view = _safe_view(WiFiView, 'wifi')
        self.calculator_view = _safe_view(CalculatorView, 'calculator')
        self.processes_view = _safe_view(ProcessesView, 'processes')
        self.services_view = _safe_view(ServicesView, 'services')
        self.monitor_view = _safe_view(MonitorView, 'monitor')
        self.system_view = _safe_view(SystemView, 'system')
        self.security_overview = _safe_view(SecurityOverviewView, 'sec_overview')
        self.firewall_view = _safe_view(FirewallRulesView, 'firewall')
        self.ports_view = _safe_view(PortsView, 'ports')
        self.portscan_view = _safe_view(PortScanView, 'portscan')
        self.http_view = _safe_view(HttpView, 'http')
        self.tls_view = _safe_view(TLSView, 'tls')
        self.devtools_view = _safe_view(DevToolsView, 'devtools')
        self.docker_view = _safe_view(DockerView, 'docker')
        self.remote_view = _safe_view(RemoteView, 'remote')
        self.reports_view = _safe_view(ReportsView, 'reports')
        self.automation_view = _safe_view(AutomationView, 'automation')
        self.apilab_view = _safe_view(APILabView, 'apilab')
        self.ssh_view = _safe_view(SSHView, 'ssh')
        self.nmap_view = _safe_view(NmapView, 'nmap')
        self.pcap_view = _safe_view(PcapView, 'pcap')
        self.settings_view = _safe_view(lambda: SettingsView(self), 'settings')
        self.topology_view = _safe_view(TopologyView, 'topology')
        self.inventory_view = _safe_view(InventoryView, 'inventory')
        self.bandwidth_view = _safe_view(BandwidthView, 'bandwidth')
        self.nettools_view = _safe_view(NetToolsView, 'nettools')
        self.secaudit_view = _safe_view(SecAuditView, 'secaudit')
        self.ittoolkit_view = _safe_view(ITToolkitView, 'ittoolkit')
        self.exploit_view = _safe_view(ExploitFrameworkView, 'exploitfw')
        self.traffic_view = _safe_view(TrafficAnalyzerView, 'traffic')
        self.protocols_view = _safe_view(ProtocolsView, 'protocols')
        self.linux_view = _safe_view(LinuxAdminView, 'linuxadmin')

        self.stack.addWidget(self.dashboard_view)    # 0
        self.stack.addWidget(self.interfaces_view)   # 1
        self.stack.addWidget(self.ping_view)         # 2
        self.stack.addWidget(self.projects_view)     # 3
        self.stack.addWidget(self.discovery_view)    # 4
        self.stack.addWidget(self.dns_view)          # 5
        self.stack.addWidget(self.wifi_view)         # 6
        self.stack.addWidget(self.calculator_view)   # 7
        self.stack.addWidget(self.processes_view)    # 8
        self.stack.addWidget(self.services_view)     # 9
        self.stack.addWidget(self.monitor_view)      # 10
        self.stack.addWidget(self.system_view)       # 11
        self.stack.addWidget(self.security_overview) # 12
        self.stack.addWidget(self.firewall_view)     # 13
        self.stack.addWidget(self.ports_view)        # 14
        self.stack.addWidget(self.portscan_view)     # 15
        self.stack.addWidget(self.http_view)         # 16
        self.stack.addWidget(self.tls_view)          # 17
        self.stack.addWidget(self.devtools_view)     # 18
        self.stack.addWidget(self.docker_view)       # 19
        self.stack.addWidget(self.remote_view)       # 20
        self.stack.addWidget(self.reports_view)      # 21
        self.stack.addWidget(self.automation_view)   # 22
        self.stack.addWidget(self.apilab_view)       # 23
        self.stack.addWidget(self.ssh_view)          # 24
        self.stack.addWidget(self.nmap_view)         # 25
        self.stack.addWidget(self.pcap_view)         # 26
        self.stack.addWidget(self.settings_view)     # 27
        self.stack.addWidget(self.topology_view)     # 28
        self.stack.addWidget(self.inventory_view)    # 29
        self.stack.addWidget(self.bandwidth_view)    # 30
        self.stack.addWidget(self.nettools_view)     # 31
        self.stack.addWidget(self.secaudit_view)     # 32
        self.stack.addWidget(self.ittoolkit_view)    # 33
        self.stack.addWidget(self.exploit_view)      # 34
        self.stack.addWidget(self.traffic_view)      # 35
        self.stack.addWidget(self.protocols_view)    # 36
        self.stack.addWidget(self.linux_view)        # 37

        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([220, 1140])
        layout.addWidget(splitter)

        # Select Dashboard by default
        self.sidebar.setCurrentItem(self.sidebar.topLevelItem(0))

    def _populate_sidebar(self) -> None:
        self.sidebar.clear()

        def add(
            parent: Optional[QTreeWidgetItem],
            text: str,
            data: str,
            bold: bool = False,
        ) -> QTreeWidgetItem:
            item = QTreeWidgetItem([text])
            item.setData(0, Qt.UserRole, data)
            if bold:
                f = item.font(0)
                f.setBold(True)
                item.setFont(0, f)
            if parent:
                parent.addChild(item)
            else:
                self.sidebar.addTopLevelItem(item)
            return item

        add(None, f"  ◉  {tr('menu.dashboard')}", "dashboard", bold=True)

        net = add(None, f"  ▸  {tr('menu.network')}", "cat_network", bold=True)
        add(net, f"  {tr('menu.interfaces')}", "interfaces")
        add(net, f"  {tr('menu.ping')}", "ping")
        add(net, f"  {tr('menu.discovery')}", "discovery")
        add(net, f"  {tr('menu.dns')}", "dns")
        add(net, f"  {tr('menu.wifi')}", "wifi")
        add(net, f"  {tr('menu.portscan')}", "portscan")
        add(net, f"  {tr('menu.topology')}", "topology")
        add(net, f"  {tr('menu.inventory')}", "inventory")
        add(net, f"  {tr('menu.bandwidth')}", "bandwidth")
        add(net, f"  {tr('menu.nettools')}", "nettools")



        sys = add(None, f"  ▸  {tr('menu.system')}", "cat_system", bold=True)
        add(sys, f"  {tr('menu.overview')}", "system")
        add(sys, f"  {tr('menu.processes')}", "processes")
        add(sys, f"  {tr('menu.services')}", "services")
        add(sys, f"  {tr('menu.monitor')}", "monitor")
        add(sys, f"  {tr('menu.docker')}", "docker")
        add(sys, f"  {tr('menu.remote')}", "remote")

        sec = add(None, f"  ▸  {tr('menu.security')}", "cat_security", bold=True)
        add(sec, f"  {tr('menu.overview')}", "sec_overview")
        add(sec, f"  {tr('menu.firewall')}", "firewall")
        add(sec, f"  {tr('menu.ports')}", "ports")
        add(sec, f"  {tr('menu.nmap')}", "nmap")
        add(sec, f"  {tr('menu.pcap')}", "pcap")
        add(sec, f"  {tr('menu.ssh')}", "ssh")
        add(sec, f"  {tr('menu.secaudit')}", "secaudit")
        add(sec, f"  {tr('menu.ittoolkit')}", "ittoolkit")
        add(sec, f"  {tr('menu.exploitfw')}", "exploitfw")
        add(sec, f"  {tr('menu.traffic')}", "traffic")
        add(sec, f"  {tr('menu.protocols')}", "protocols")
        add(sec, f"  {tr('menu.linuxadmin')}", "linuxadmin")

        tools = add(None, f"  ▸  {tr('menu.tools')}", "cat_tools", bold=True)
        add(tools, f"  {tr('menu.calculator')}", "calculator")
        add(tools, f"  {tr('menu.http')}", "http")
        add(tools, f"  {tr('menu.tls')}", "tls")
        add(tools, f"  {tr('menu.devtools')}", "devtools")
        add(tools, f"  {tr('menu.reports')}", "reports")
        add(tools, f"  {tr('menu.automation')}", "automation")
        add(tools, f"  {tr('menu.apilab')}", "apilab")

        add(None, f"  ▸  {tr('menu.projects')}", "projects", bold=True)
        add(None, f"  ⚙  {tr('menu.settings')}", "settings")

        self.sidebar.expandAll()

    def _on_sidebar_click(self, item: QTreeWidgetItem, _col: int) -> None:
        key = item.data(0, Qt.UserRole)
        mapping = {
            "dashboard": 0,
            "interfaces": 1,
            "ping": 2,
            "projects": 3,
            "discovery": 4,
            "dns": 5,
            "wifi": 6,
            "calculator": 7,
            "processes": 8,
            "services": 9,
            "monitor": 10,
            "system": 11,
            "sec_overview": 12,
            "firewall": 13,
            "ports": 14,
            "portscan": 15,
            "http": 16,
            "tls": 17,
            "devtools": 18,
            "docker": 19,
            "remote": 20,
            "reports": 21,
            "automation": 22,
            "apilab": 23,
            "ssh": 24,
            "nmap": 25,
            "pcap": 26,
            "settings": 27,
            "topology": 28,
            "inventory": 29,
            "bandwidth": 30,
            "nettools": 31,
            "secaudit": 32,
            "ittoolkit": 33,
            "exploitfw": 34,
            "traffic": 35,
            "protocols": 36,
            "linuxadmin": 37,
        }
        if key in mapping:
            try:
                self.stack.setCurrentIndex(mapping[key])
                view = self.stack.currentWidget()
                # Safe optional refresh
                for meth in ("refresh", "_refresh_current"):
                    if hasattr(view, meth):
                        try:
                            getattr(view, meth)()
                        except Exception:
                            logger.exception("refresh failed on %s", key)
                        break
            except Exception:
                logger.exception("navigate to %s failed", key)
        elif key and key.startswith("cat_"):
            item.setExpanded(not item.isExpanded())

    def _build_menu(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")
        refresh_act = QAction("Refresh Dashboard", self)
        refresh_act.setShortcut(QKeySequence("F5"))
        refresh_act.triggered.connect(lambda: self.dashboard_view.refresh())
        file_menu.addAction(refresh_act)
        file_menu.addSeparator()
        exit_act = QAction("E&xit", self)
        exit_act.setShortcut(QKeySequence.Quit)
        exit_act.triggered.connect(self.close)
        file_menu.addAction(exit_act)

        view_menu = menubar.addMenu("&View")
        theme_menu = view_menu.addMenu("Theme")
        for name, val in [("Dark (recommended)", "dark"), ("Light", "light")]:
            act = QAction(name, self)
            act.triggered.connect(lambda checked=False, t=val: self._set_theme(t))
            theme_menu.addAction(act)

        lang_menu = view_menu.addMenu("Language")
        for name, val in [("English", "en"), ("فارسی", "fa")]:
            act = QAction(name, self)
            act.triggered.connect(lambda checked=False, l=val: self._set_language(l))
            lang_menu.addAction(act)

        tools_menu = menubar.addMenu("&Tools")
        ping_act = QAction("Ping Tool", self)
        ping_act.triggered.connect(lambda: self.stack.setCurrentIndex(2))
        tools_menu.addAction(ping_act)
        iface_act = QAction("Network Interfaces", self)
        iface_act.triggered.connect(lambda: (self.stack.setCurrentIndex(1), self.interfaces_view.refresh()))
        tools_menu.addAction(iface_act)

        help_menu = menubar.addMenu("&Help")
        act_tour = QAction("Guided Tour / آموزش", self)
        act_tour.triggered.connect(self._show_guided_tour)
        help_menu.addAction(act_tour)
        help_menu.addSeparator()
        about_act = QAction("About", self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

    def _build_status(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.status_label = QLabel("Ready")
        self.cpu_label = QLabel("CPU —")
        self.ram_label = QLabel("RAM —")
        self.net_label = QLabel("Net —")
        self.task_label = QLabel("Tasks: 0")

        for lbl in (self.status_label, self.cpu_label, self.ram_label, self.net_label, self.task_label):
            lbl.setStyleSheet("padding: 0 8px;")

        sb.addWidget(self.status_label, 1)
        sb.addPermanentWidget(self.cpu_label)
        sb.addPermanentWidget(self.ram_label)
        sb.addPermanentWidget(self.net_label)
        sb.addPermanentWidget(self.task_label)

    def _start_status_timer(self) -> None:
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_status)
        self._timer.start(2000)
        self._update_status()

    @Slot()
    def _update_status(self) -> None:
        try:
            cpu = float(psutil.cpu_percent(interval=None) or 0)
            mem = psutil.virtual_memory()
            if hasattr(self, "cpu_label"):
                self.cpu_label.setText(f"CPU {cpu:.0f}%")
                self.cpu_label.setStyleSheet(
                    "padding: 0 8px; color: #f38ba8;" if cpu > 80 else "padding: 0 8px; color: #a6adc8;"
                )
            if hasattr(self, "ram_label"):
                self.ram_label.setText(f"RAM {mem.percent:.0f}%")
            if hasattr(self, "task_label"):
                try:
                    from app.core.container import get_container
                    from app.core.task_engine import TaskEngine
                    eng = get_container().resolve(TaskEngine)
                    n = len(eng.list_active()) if eng else 0
                except Exception:
                    n = 0
                self.task_label.setText(f"Tasks: {n}")
        except Exception:
            logger.debug("status tick failed", exc_info=True)

    def _set_theme(self, theme: str) -> None:
        apply_theme(QApplication.instance(), theme)
        self._cfg.set("ui", "theme", value=theme)
        self._cfg.save()
        self.status_label.setText(f"Theme → {theme}")

    def _set_language(self, lang: str) -> None:
        self._translator.set_language(lang)
        self._cfg.set("ui", "language", value=lang)
        self._cfg.save()
        self.retranslate_ui()
        self.status_label.setText(f"Language → {lang}")


    def retranslate_ui(self) -> None:
        """Refresh chrome strings after language change (no RTL flip)."""
        self.setWindowTitle(f"{tr('app.name', APP_NAME)}  ·  v{__version__}")
        if hasattr(self, "_logo_label"):
            self._logo_label.setText("  ⬡  " + tr("app.name", APP_NAME))
        if hasattr(self, "search_bar"):
            self.search_bar.setPlaceholderText(tr("search.placeholder"))
        # rebuild sidebar labels
        self._populate_sidebar()
        self.sidebar.expandAll()

    def _view_index(self) -> dict:
        return {
            "dashboard": 0, "interfaces": 1, "ping": 2, "projects": 3,
            "discovery": 4, "dns": 5, "wifi": 6, "calculator": 7,
            "processes": 8, "services": 9, "monitor": 10, "system": 11,
            "sec_overview": 12, "firewall": 13, "ports": 14, "portscan": 15,
            "http": 16, "tls": 17, "devtools": 18, "docker": 19, "remote": 20,
            "reports": 21, "automation": 22, "apilab": 23, "ssh": 24,
            "nmap": 25, "pcap": 26, "settings": 27, "topology": 28,
            "inventory": 29, "bandwidth": 30, "nettools": 31,
            "secaudit": 32, "ittoolkit": 33, "exploitfw": 34,
            "traffic": 35, "protocols": 36, "linuxadmin": 37,
        }

    def _search_catalog(self) -> list:
        # (label, key, keywords)
        return [
            ("Dashboard", "dashboard", "home main داشبورد"),
            ("Interfaces", "interfaces", "nic adapter کارت شبکه interface"),
            ("Ping / Traceroute", "ping", "ping traceroute icmp"),
            ("Projects", "projects", "project پروژه"),
            ("Discovery", "discovery", "arp scan discover کشف"),
            ("DNS Toolkit", "dns", "dns whois resolve lookup"),
            ("Wi-Fi", "wifi", "wifi wlan wireless وای فای"),
            ("Subnet Calculator", "calculator", "subnet calc cidr ip vlsm"),
            ("Processes", "processes", "process task مدیر وظیفه"),
            ("Services", "services", "service سرویس"),
            ("Performance", "monitor", "cpu ram memory monitor performance"),
            ("System Overview", "system", "system sysinfo سیستم"),
            ("Security Overview", "sec_overview", "security security overview"),
            ("Firewall Rules", "firewall", "firewall فایروال"),
            ("Ports / Connections", "ports", "ports connections listening"),
            ("Port Scan", "portscan", "portscan scan پورت"),
            ("HTTP Client", "http", "http https web"),
            ("TLS / Certificates", "tls", "tls ssl cert certificate"),
            ("Dev Tools", "devtools", "json base64 hash uuid"),
            ("Docker", "docker", "docker container"),
            ("Remote", "remote", "rdp vnc remote"),
            ("Reports", "reports", "report گزارش"),
            ("Automation", "automation", "automation job"),
            ("API Lab", "apilab", "api rest"),
            ("SSH", "ssh", "ssh sftp"),
            ("Nmap", "nmap", "nmap syn scan"),
            ("Packet Capture", "pcap", "pcap packet capture"),
            ("Settings", "settings", "settings theme language تنظیمات"),
            ("Network Map", "topology", "map topology topology نقشه"),
            ("Inventory", "inventory", "inventory hosts asset"),
            ("Bandwidth", "bandwidth", "bandwidth traffic throughput"),
            ("Net Tools", "nettools", "nettools route hosts"),
            ("Security Audit", "secaudit", "audit web paths banner"),
            ("IT Toolkit", "ittoolkit", "snmp baseline toolkit"),
            ("Security Modules", "exploitfw", "modules exploit checks"),
            ("Traffic Analyzer", "traffic", "flow conversation dissector"),
            ("Security Protocols", "protocols", "protocol tls ssh audit"),
            ("Linux Server", "linuxadmin", "linux sftp server سرور"),
        ]

    def _search_matches(self, q: str) -> list:
        q = (q or "").strip().lower()
        if not q:
            return []
        hits = []
        for label, key, kws in self._search_catalog():
            blob = f"{label} {key} {kws}".lower()
            if q in blob or any(tok and tok in blob for tok in q.split()):
                hits.append((label, key))
        return hits

    def eventFilter(self, obj, event):
        if obj is self.search_bar and event.type() == event.Type.KeyPress:
            key = event.key()
            if key == Qt.Key_Escape:
                self._search_popup.hide()
                return True
            if self._search_popup.isVisible() and self._search_popup.count():
                row = self._search_popup.currentRow()
                if key == Qt.Key_Down:
                    self._search_popup.setCurrentRow(min(row + 1, self._search_popup.count() - 1))
                    return True
                if key == Qt.Key_Up:
                    self._search_popup.setCurrentRow(max(row - 1, 0))
                    return True
                if key in (Qt.Key_Return, Qt.Key_Enter):
                    item = self._search_popup.currentItem()
                    if item is not None:
                        self._on_search_item(item)
                        return True
        return super().eventFilter(obj, event)

    def _on_search_text(self, text: str) -> None:
        hits = self._search_matches(text)
        if not hits:
            self._search_popup.hide()
            return
        self._search_popup.clear()
        for label, key in hits[:20]:
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, key)
            self._search_popup.addItem(item)
        self._search_popup.setCurrentRow(0)
        pos = self.search_bar.mapToGlobal(self.search_bar.rect().bottomLeft())
        self._search_popup.move(pos)
        self._search_popup.resize(max(320, self.search_bar.width()), min(280, 28 * len(hits) + 8))
        self._search_popup.show()
        self.search_bar.setFocus(Qt.OtherFocusReason)

    def _on_search_item(self, item) -> None:
        key = item.data(Qt.UserRole)
        self._search_popup.hide()
        self.search_bar.clear()
        self._goto_view(key)

    def _on_search(self) -> None:
        q = self.search_bar.text().strip()
        hits = self._search_matches(q)
        if not hits:
            self.status_label.setText(f"No match for «{q}»")
            self._search_popup.hide()
            return
        # prefer exact / first hit
        self._search_popup.hide()
        self.search_bar.clear()
        self._goto_view(hits[0][1])

    def _goto_view(self, key: str) -> None:
        mapping = self._view_index()
        if key not in mapping:
            return
        try:
            self.stack.setCurrentIndex(mapping[key])
            view = self.stack.currentWidget()
            for meth in ("refresh", "_refresh_current"):
                if hasattr(view, meth):
                    try:
                        getattr(view, meth)()
                    except Exception:
                        logger.exception("refresh %s", key)
                    break
            # highlight sidebar
            for i in range(self.sidebar.topLevelItemCount()):
                self._select_sidebar_key(self.sidebar.topLevelItem(i), key)
            self.status_label.setText(key)
        except Exception:
            logger.exception("goto %s", key)

    def _select_sidebar_key(self, item, key: str) -> bool:
        if item.data(0, Qt.UserRole) == key:
            self.sidebar.setCurrentItem(item)
            return True
        for i in range(item.childCount()):
            if self._select_sidebar_key(item.child(i), key):
                item.setExpanded(True)
                return True
        return False


    def _apply_window_icon(self) -> None:
        from pathlib import Path
        root = Path(__file__).resolve().parents[2]
        for name in ("app.ico", "app.png"):
            path = root / "resources" / "icons" / name
            if path.is_file():
                self.setWindowIcon(QIcon(str(path)))
                break

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About",
            f"<h2>{APP_NAME}</h2>"
            f"<p>v{__version__}</p>"
            "<p><b>Shayan Monavari</b> · شایان منوری</p>"
            "<p>https://shayanmonavari.ir</p>"
            "<p>Instagram: @theshayanmonavari</p>"
            "<p>Telegram: @Theshayanmonavari</p>"
            "<p>GitHub: shayanmonavari1388</p>"
            "<p>LinkedIn: shayanmonavari</p>"
            "<p>0933 213 1754</p>",
        )
