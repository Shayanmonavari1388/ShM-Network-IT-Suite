"""Real-time system monitor view – clean cards, no nested label borders."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
    QWidget, QFrame, QProgressBar,
)

from app.services.monitoring import MetricsCollector
from app.services.monitoring.alerts import ContinuousAlertEngine, MetricThresholds
from app.core.logging import get_logger
from app.ui.i18n import tr

logger = get_logger(__name__)

_LBL = "background: transparent; border: none;"


class LiveMetric(QFrame):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("liveMetric")
        self.setStyleSheet(
            "QFrame#liveMetric {"
            "  background: #1e1e2e;"
            "  border: 1px solid #313244;"
            "  border-radius: 12px;"
            "}"
            "QFrame#liveMetric QLabel {"
            "  background: transparent;"
            "  border: none;"
            "}"
            "QFrame#liveMetric QProgressBar {"
            "  background: #313244;"
            "  border: none;"
            "  border-radius: 3px;"
            "}"
        )
        self.setMinimumHeight(110)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)

        self.title = QLabel(title.upper())
        self.title.setStyleSheet(f"font-size: 11px; color: #a6adc8; font-weight: 600; {_LBL}")
        lay.addWidget(self.title)

        self.value = QLabel("—")
        self.value.setStyleSheet(f"font-size: 24px; font-weight: 700; color: #cdd6f4; {_LBL}")
        lay.addWidget(self.value)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setStyleSheet(
            "QProgressBar { background: #313244; border: none; border-radius: 3px; }"
            "QProgressBar::chunk { background: #89b4fa; border-radius: 3px; border: none; }"
        )
        lay.addWidget(self.bar)

        self.sub = QLabel("")
        self.sub.setStyleSheet(f"font-size: 11px; color: #6c7086; {_LBL}")
        lay.addWidget(self.sub)

    def update_metric(self, value_text: str, percent: float = 0, sub: str = "", color: str = "#89b4fa") -> None:
        self.value.setText(value_text)
        self.value.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {color}; {_LBL}")
        self.bar.setValue(int(min(100, max(0, percent))))
        self.bar.setStyleSheet(
            "QProgressBar { background: #313244; border: none; border-radius: 3px; }"
            f"QProgressBar::chunk {{ background: {color}; border-radius: 3px; border: none; }}"
        )
        self.sub.setText(sub)
        self.sub.setStyleSheet(f"font-size: 11px; color: #6c7086; {_LBL}")
        self.title.setStyleSheet(f"font-size: 11px; color: #a6adc8; font-weight: 600; {_LBL}")


class MonitorView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._collector = MetricsCollector(history_size=120)
        self._alerts = ContinuousAlertEngine(MetricThresholds(cpu_percent=90, ram_percent=90, swap_percent=80))
        self._alert_lines: list[str] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._build()
        self._timer.start(1000)

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel(tr("title.monitor") if False else "Performance Monitor")
        title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: #cdd6f4; {_LBL}")
        header.addWidget(title)
        header.addStretch()
        self.live = QLabel("● LIVE")
        self.live.setStyleSheet(f"color: #4ade80; font-weight: 700; {_LBL}")
        header.addWidget(self.live)
        self._pause_btn = QPushButton(tr("btn.pause"))
        self._pause_btn.clicked.connect(self._toggle)
        header.addWidget(self._pause_btn)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.cpu_card = LiveMetric("CPU")
        self.ram_card = LiveMetric("MEMORY")
        self.disk_card = LiveMetric("DISK I/O")
        self.net_card = LiveMetric("NETWORK I/O")
        self.proc_card = LiveMetric("PROCESSES")
        self.swap_card = LiveMetric("SWAP")
        grid.addWidget(self.cpu_card, 0, 0)
        grid.addWidget(self.ram_card, 0, 1)
        grid.addWidget(self.disk_card, 0, 2)
        grid.addWidget(self.net_card, 1, 0)
        grid.addWidget(self.proc_card, 1, 1)
        grid.addWidget(self.swap_card, 1, 2)
        layout.addLayout(grid)

        self.hist_label = QLabel("")
        self.hist_label.setStyleSheet(
            f"color: #a6adc8; font-size: 12px; padding: 10px 14px; "
            f"background: #1e1e2e; border-radius: 10px; border: 1px solid #313244;"
        )
        layout.addWidget(self.hist_label)
        self.alert_label = QLabel("Alerts: none (thresholds CPU/RAM 90%)")
        self.alert_label.setWordWrap(True)
        self.alert_label.setStyleSheet(
            "color: #a6adc8; font-size: 12px; padding: 10px 14px; "
            "background: #1e1e2e; border-radius: 10px; border: 1px solid #313244;"
        )
        layout.addWidget(self.alert_label)
        layout.addStretch()

    def _toggle(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.live.setText("● PAUSED")
            self.live.setStyleSheet(f"color: #fbbf24; font-weight: 700; {_LBL}")
            self._pause_btn.setText(tr("btn.resume"))
        else:
            self._timer.start(1000)
            self.live.setText("● LIVE")
            self.live.setStyleSheet(f"color: #4ade80; font-weight: 700; {_LBL}")
            self._pause_btn.setText(tr("btn.pause"))

    def _tick(self) -> None:
        try:
            s = self._collector.sample()
            cpu_color = "#f38ba8" if s.cpu_percent > 85 else ("#f9e2af" if s.cpu_percent > 60 else "#a6e3a1")
            self.cpu_card.update_metric(
                f"{s.cpu_percent:.0f}%", s.cpu_percent,
                f"{len(s.cpu_per_core)} cores", cpu_color,
            )
            ram_color = "#f38ba8" if s.ram_percent > 85 else "#89b4fa"
            self.ram_card.update_metric(
                f"{s.ram_percent:.0f}%", s.ram_percent,
                f"{s.ram_used_gb} / {s.ram_total_gb} GB", ram_color,
            )
            self.disk_card.update_metric(
                f"R {s.disk_read_mb_s:.1f}", min(100, s.disk_read_mb_s * 5),
                f"W {s.disk_write_mb_s:.1f} MB/s", "#cba6f7",
            )
            self.net_card.update_metric(
                f"↑ {s.net_sent_mb_s:.2f}", min(100, s.net_sent_mb_s * 20),
                f"↓ {s.net_recv_mb_s:.2f} MB/s", "#94e2d5",
            )
            self.proc_card.update_metric(str(s.process_count), 0, "running", "#b4befe")
            self.swap_card.update_metric(f"{s.swap_percent:.0f}%", s.swap_percent, "swap usage", "#fab387")

            hist = self._collector.history
            if len(hist) >= 2:
                cpu_vals = [h.cpu_percent for h in hist]
                ram_vals = [h.ram_percent for h in hist]
                self.hist_label.setText(
                    f"Samples: {len(hist)}  ·  "
                    f"CPU avg/max: {sum(cpu_vals)/len(cpu_vals):.0f}% / {max(cpu_vals):.0f}%  ·  "
                    f"RAM avg/max: {sum(ram_vals)/len(ram_vals):.0f}% / {max(ram_vals):.0f}%"
                )
            # threshold alerts from same real samples
            try:
                new_a = self._alerts.tick()
                for a in new_a:
                    self._alert_lines.append(f"[{a.severity}] {a.message}")
                self._alert_lines = self._alert_lines[-15:]
                if self._alert_lines:
                    self.alert_label.setText("Alerts:\n" + "\n".join(self._alert_lines))
                    self.alert_label.setStyleSheet(
                        "color: #f38ba8; font-size: 12px; padding: 10px 14px; "
                        "background: #1e1e2e; border-radius: 10px; border: 1px solid #313244;"
                    )
            except Exception:
                pass
        except Exception as exc:
            logger.debug("Monitor tick: %s", exc)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._timer.isActive() and "PAUSE" not in self.live.text().upper():
            self._timer.start(1000)
