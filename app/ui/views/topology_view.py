"""Network Diagram – devices, departments/groups, professional icons."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QRectF, QPointF, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QPen, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsLineItem, QGraphicsScene, QGraphicsView,
    QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget, QFrame,
    QSplitter, QTextEdit, QMessageBox, QComboBox, QFileDialog, QLineEdit,
    QInputDialog,
)

from app.core.config import get_config
from app.core.logging import get_logger
from app.ui.i18n import tr, get_translator

logger = get_logger(__name__)

NODE_KINDS = {
    "pc": ("PC", "#0ea5e9", "کامپیوتر"),
    "server": ("Server", "#8b5cf6", "سرور"),
    "router": ("Router", "#f59e0b", "روتر"),
    "switch": ("Switch", "#22c55e", "سویچ"),
    "firewall": ("Firewall", "#ef4444", "فایروال"),
    "ap": ("Access Point", "#06b6d4", "اکس‌پوینت"),
    "cloud": ("Cloud", "#64748b", "اینترنت"),
    "phone": ("Phone", "#ec4899", "موبایل"),
    "printer": ("Printer", "#14b8a6", "چاپگر"),
    "camera": ("Camera", "#a855f7", "دوربین"),
    "iot": ("IoT", "#84cc16", "IoT"),
    "other": ("Other", "#a78bfa", "سایر"),
}

GROUP_COLORS = [
    "#38bdf8", "#a78bfa", "#4ade80", "#fbbf24", "#f472b6",
    "#2dd4bf", "#fb923c", "#c084fc", "#67e8f9", "#86efac",
]


def _kind_label(kind: str) -> str:
    info = NODE_KINDS.get(kind, NODE_KINDS["other"])
    try:
        if get_translator().language == "fa":
            return info[2]
    except Exception:
        pass
    return info[0]


def _next_index(doc_nodes, kind: str) -> int:
    return sum(1 for x in doc_nodes if x.kind == kind) + 1


def _fa() -> bool:
    try:
        return get_translator().language == "fa"
    except Exception:
        return False


def draw_device_icon(painter: QPainter, kind: str) -> None:
    painter.save()
    pen = QPen(QColor("#ffffff"), 1.6)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    if kind == "pc":
        painter.drawRoundedRect(QRectF(-12, -11, 24, 16), 2, 2)
        painter.drawLine(QPointF(-4, 7), QPointF(4, 7))
        painter.drawLine(QPointF(0, 7), QPointF(0, 11))
        painter.drawLine(QPointF(-7, 11), QPointF(7, 11))
    elif kind == "server":
        painter.drawRoundedRect(QRectF(-11, -13, 22, 26), 2, 2)
        for y in (-7, 0, 7):
            painter.drawLine(QPointF(-7, y), QPointF(7, y))
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawEllipse(QPointF(7, -9), 1.5, 1.5)
        painter.drawEllipse(QPointF(7, -2), 1.5, 1.5)
    elif kind == "router":
        painter.drawRoundedRect(QRectF(-11, -4, 22, 12), 2, 2)
        painter.drawLine(QPointF(-6, -4), QPointF(-6, -12))
        painter.drawLine(QPointF(6, -4), QPointF(6, -12))
        painter.drawLine(QPointF(-9, -12), QPointF(-3, -12))
        painter.drawLine(QPointF(3, -12), QPointF(9, -12))
        for x in (-6, 0, 6):
            painter.drawRect(QRectF(x - 2, 2, 4, 3))
    elif kind == "switch":
        painter.drawRoundedRect(QRectF(-14, -6, 28, 12), 2, 2)
        for x in range(-10, 12, 5):
            painter.drawRect(QRectF(x, -2, 3, 4))
        painter.drawLine(QPointF(-4, -10), QPointF(4, -10))
        painter.drawLine(QPointF(2, -12), QPointF(4, -10))
        painter.drawLine(QPointF(2, -8), QPointF(4, -10))
    elif kind == "firewall":
        painter.drawRect(QRectF(-13, -11, 26, 22))
        painter.drawLine(QPointF(-13, -4), QPointF(13, -4))
        painter.drawLine(QPointF(-13, 3), QPointF(13, 3))
        painter.drawLine(QPointF(0, -11), QPointF(0, -4))
        painter.drawLine(QPointF(-6, -4), QPointF(-6, 3))
        painter.drawLine(QPointF(6, -4), QPointF(6, 3))
        painter.drawLine(QPointF(0, 3), QPointF(0, 11))
    elif kind == "ap":
        path = QPainterPath()
        path.moveTo(-10, 6)
        path.quadTo(0, -14, 10, 6)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(-10, 6), QPointF(10, 6))
        painter.drawArc(QRectF(-6, -4, 12, 10), 20 * 16, 140 * 16)
        painter.drawArc(QRectF(-10, -8, 20, 14), 25 * 16, 130 * 16)
    elif kind == "cloud":
        path = QPainterPath()
        path.addEllipse(QPointF(-6, 0), 8, 6)
        path.addEllipse(QPointF(4, -2), 9, 7)
        path.addEllipse(QPointF(0, 4), 7, 5)
        path.addEllipse(QPointF(-2, -5), 6, 5)
        painter.setBrush(QBrush(QColor(255, 255, 255, 40)))
        painter.drawPath(path)
    elif kind == "phone":
        painter.drawRoundedRect(QRectF(-8, -13, 16, 26), 3, 3)
        painter.drawLine(QPointF(-3, 9), QPointF(3, 9))
        painter.drawRect(QRectF(-5, -9, 10, 14))
    elif kind == "printer":
        painter.drawRect(QRectF(-8, -12, 16, 6))
        painter.drawRoundedRect(QRectF(-12, -6, 24, 12), 2, 2)
        painter.drawRect(QRectF(-7, 6, 14, 6))
        painter.drawLine(QPointF(-4, 0), QPointF(4, 0))
    elif kind == "camera":
        painter.drawRoundedRect(QRectF(-12, -7, 18, 14), 2, 2)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawEllipse(QPointF(-2, 0), 4, 4)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(-2, 0), 2, 2)
        path = QPainterPath()
        path.moveTo(6, -4)
        path.lineTo(13, -7)
        path.lineTo(13, 7)
        path.lineTo(6, 4)
        painter.drawPath(path)
    elif kind == "iot":
        painter.drawRoundedRect(QRectF(-8, -8, 16, 16), 2, 2)
        for x in (-11, 11):
            for y in (-5, 0, 5):
                painter.drawLine(QPointF(x, y), QPointF(x + (3 if x < 0 else -3), y))
        for y in (-11, 11):
            for x in (-5, 0, 5):
                painter.drawLine(QPointF(x, y), QPointF(x, y + (3 if y < 0 else -3)))
    else:
        path = QPainterPath()
        path.moveTo(0, -12)
        path.lineTo(12, 0)
        path.lineTo(0, 12)
        path.lineTo(-12, 0)
        path.closeSubpath()
        painter.drawPath(path)
    painter.restore()


@dataclass
class DiagramGroup:
    id: str
    name: str
    color: str = "#38bdf8"


@dataclass
class DiagramNode:
    id: str
    kind: str = "pc"
    label: str = "Device"
    ip: str = ""
    x: float = 100.0
    y: float = 100.0
    notes: str = ""
    group_id: str = ""  # department / office


@dataclass
class DiagramLink:
    id: str
    source: str
    target: str
    label: str = ""


@dataclass
class DiagramDoc:
    nodes: List[DiagramNode] = field(default_factory=list)
    links: List[DiagramLink] = field(default_factory=list)
    groups: List[DiagramGroup] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "nodes": [asdict(n) for n in self.nodes],
            "links": [asdict(l) for l in self.links],
            "groups": [asdict(g) for g in self.groups],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DiagramDoc":
        nodes = []
        for n in d.get("nodes", []):
            n.setdefault("group_id", "")
            nodes.append(DiagramNode(**{k: n[k] for k in DiagramNode.__dataclass_fields__ if k in n}))
        links = [DiagramLink(**l) for l in d.get("links", [])]
        groups = [DiagramGroup(**g) for g in d.get("groups", [])]
        return cls(nodes=nodes, links=links, groups=groups)


class DrawNodeItem(QGraphicsItem):
    def __init__(self, node: DiagramNode, group: Optional[DiagramGroup] = None) -> None:
        super().__init__()
        self.node = node
        self.group = group
        self._r = 28
        self.setPos(node.x, node.y)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(2)
        self._links: List = []
        self._hover = False
        self.refresh()

    def boundingRect(self) -> QRectF:
        return QRectF(-48, -48, 96, 110)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        kind = self.node.kind if self.node.kind in NODE_KINDS else "other"
        _, color, _ = NODE_KINDS[kind]
        col = QColor(color)

        # Group ring (outer)
        if self.group:
            gc = QColor(self.group.color)
            painter.setPen(QPen(gc, 3))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(0, 0), self._r + 5, self._r + 5)

        if self.isSelected():
            painter.setPen(QPen(QColor("#fbbf24"), 3))
        elif self._hover:
            painter.setPen(QPen(col.lighter(140), 2.5))
        else:
            painter.setPen(QPen(QColor("#1e1e2e"), 2))
        painter.setBrush(QBrush(col.darker(115)))
        painter.drawEllipse(QPointF(0, 0), self._r, self._r)

        draw_device_icon(painter, kind)

        painter.setPen(QColor("#e2e8f0"))
        font = QFont("Segoe UI", 8)
        font.setBold(True)
        painter.setFont(font)
        name = (self.node.label or _kind_label(kind))[:18]
        painter.drawText(QRectF(-52, self._r + 4, 104, 14), Qt.AlignHCenter | Qt.AlignTop, name)

        y = self._r + 18
        if self.node.ip:
            painter.setPen(QColor("#94a3b8"))
            font2 = QFont("Segoe UI", 7)
            painter.setFont(font2)
            painter.drawText(QRectF(-52, y, 104, 12), Qt.AlignHCenter | Qt.AlignTop, self.node.ip[:20])
            y += 12
        if self.group:
            painter.setPen(QColor(self.group.color))
            font3 = QFont("Segoe UI", 7)
            font3.setBold(True)
            painter.setFont(font3)
            painter.drawText(QRectF(-52, y, 104, 12), Qt.AlignHCenter | Qt.AlignTop, self.group.name[:20])

    def hoverEnterEvent(self, e) -> None:
        self._hover = True
        self.update()
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e) -> None:
        self._hover = False
        self.update()
        super().hoverLeaveEvent(e)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.node.x = self.pos().x()
            self.node.y = self.pos().y()
            for link in self._links:
                link.update_positions()
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, e) -> None:
        super().mouseDoubleClickEvent(e)
        sc = self.scene()
        if sc and hasattr(sc, "edit_node"):
            sc.edit_node(self)

    def refresh(self) -> None:
        gname = self.group.name if self.group else "—"
        kind = self.node.kind if self.node.kind in NODE_KINDS else "other"
        self.setToolTip(
            f"{self.node.label}\n{_kind_label(kind)}\nIP: {self.node.ip or '—'}\n"
            f"Group: {gname}\n{self.node.notes}"
        )
        self.update()


class DrawLinkItem(QGraphicsLineItem):
    def __init__(self, link: DiagramLink, a: DrawNodeItem, b: DrawNodeItem) -> None:
        super().__init__()
        self.link = link
        self.a = a
        self.b = b
        a._links.append(self)
        b._links.append(self)
        self.setPen(QPen(QColor("#475569"), 2.5))
        self.setZValue(1)
        self.setFlag(QGraphicsLineItem.ItemIsSelectable, True)
        self.update_positions()

    def update_positions(self) -> None:
        self.setLine(self.a.pos().x(), self.a.pos().y(), self.b.pos().x(), self.b.pos().y())


class DiagramScene(QGraphicsScene):
    def __init__(self, editor: "TopologyView") -> None:
        super().__init__()
        self.editor = editor
        self.setSceneRect(-200, -200, 1800, 1400)
        self.setBackgroundBrush(QBrush(QColor("#0f0f14")))
        self.link_mode = False
        self.link_source: Optional[DrawNodeItem] = None
        self.node_items: Dict[str, DrawNodeItem] = {}
        self.link_items: Dict[str, DrawLinkItem] = {}

    def edit_node(self, item: DrawNodeItem) -> None:
        self.editor.open_node_editor(item)

    def mousePressEvent(self, event) -> None:
        if self.link_mode and event.button() == Qt.LeftButton:
            item = self.itemAt(event.scenePos(), self.views()[0].transform() if self.views() else None)
            while item and not isinstance(item, DrawNodeItem):
                item = item.parentItem()
            if isinstance(item, DrawNodeItem):
                if self.link_source is None:
                    self.link_source = item
                    self.editor.meta.setText(
                        ("لینک از «%s» → هدف را کلیک کنید" if _fa() else "Link from «%s» → click target")
                        % item.node.label
                    )
                else:
                    if item is not self.link_source:
                        self.editor.add_link(self.link_source, item)
                    self.link_source = None
                    self.editor.meta.setText("Link mode ON" if not _fa() else "حالت لینک فعال")
                event.accept()
                return
        super().mousePressEvent(event)


class ProbeWorker(QThread):
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, ip: str, label: str) -> None:
        super().__init__()
        self.ip = ip
        self.label = label

    def run(self) -> None:
        try:
            lines = [f"Device: {self.label}", f"IP: {self.ip}", ""]
            if not self.ip.strip():
                self.finished_ok.emit("\n".join(lines + ["No IP set."]))
                return
            from app.services.network.diagnostics import DiagnosticsService
            r = DiagnosticsService().ping(self.ip, count=3, timeout=2.0)
            if isinstance(r, dict):
                lines += [
                    "══ Ping ══",
                    f"Loss: {r.get('packet_loss')}%",
                    f"RTT avg: {r.get('rtt_avg')} ms",
                    f"Min/Max: {r.get('rtt_min')} / {r.get('rtt_max')}",
                ]
            self.finished_ok.emit("\n".join(lines))
        except Exception as e:
            self.failed.emit(str(e))


def _field_row(caption: str, widget: QWidget) -> QWidget:
    row = QWidget()
    row.setStyleSheet("background: transparent; border: none;")
    lay = QHBoxLayout(row)
    lay.setContentsMargins(0, 2, 0, 2)
    lay.setSpacing(10)
    lab = QLabel(caption)
    lab.setFixedWidth(56)
    lab.setStyleSheet(
        "background: transparent; border: none; padding: 0; margin: 0; "
        "color: #94a3b8; font-size: 12px;"
    )
    lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    lay.addWidget(lab)
    lay.addWidget(widget, 1)
    return row


class TopologyView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.doc = DiagramDoc()
        self._probe = None
        self._ensure_default_groups()
        self._build()

    def _maps_dir(self) -> Path:
        d = Path(get_config().root_dir) / "data" / "maps"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _ensure_default_groups(self) -> None:
        if self.doc.groups:
            return
        if _fa():
            names = ["اداره ۱", "اداره ۲", "سالن سرور", "بدون گروه"]
        else:
            names = ["Dept 1", "Dept 2", "Server Room", "Ungrouped"]
        for i, name in enumerate(names):
            self.doc.groups.append(
                DiagramGroup(id=str(uuid.uuid4())[:8], name=name, color=GROUP_COLORS[i % len(GROUP_COLORS)])
            )

    def _group_by_id(self, gid: str) -> Optional[DiagramGroup]:
        for g in self.doc.groups:
            if g.id == gid:
                return g
        return None

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        title = QLabel(tr("title.map"))
        title.setStyleSheet(
            "font-size: 18px; font-weight: 800; color: #f1f5f9; "
            "background: transparent; border: none;"
        )
        layout.addWidget(title)

        # Row 1: device + group
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("label.add")))
        self.kind_box = QComboBox()
        self._refill_kind_box()
        bar.addWidget(self.kind_box)

        bar.addWidget(QLabel("گروه:" if _fa() else "Group:"))
        self.group_box = QComboBox()
        self._refill_group_box()
        bar.addWidget(self.group_box)

        add_btn = QPushButton(tr("btn.add_device"))
        add_btn.setObjectName("primaryBtn")
        add_btn.clicked.connect(self.add_device)
        bar.addWidget(add_btn)

        grp_btn = QPushButton("+ گروه" if _fa() else "+ Group")
        grp_btn.clicked.connect(self.add_group)
        bar.addWidget(grp_btn)

        self.link_btn = QPushButton(tr("btn.draw_link"))
        self.link_btn.setCheckable(True)
        self.link_btn.toggled.connect(self._toggle_link)
        bar.addWidget(self.link_btn)

        del_btn = QPushButton(tr("btn.delete"))
        del_btn.clicked.connect(self.delete_selected)
        bar.addWidget(del_btn)
        bar.addStretch()
        layout.addLayout(bar)

        # Row 2: file ops + filter
        bar2 = QHBoxLayout()
        bar2.addWidget(QLabel("فیلتر گروه:" if _fa() else "Filter:"))
        self.filter_box = QComboBox()
        self.filter_box.addItem("همه" if _fa() else "All", "")
        self._refill_filter_box()
        self.filter_box.currentIndexChanged.connect(self._apply_filter)
        bar2.addWidget(self.filter_box)

        for text, slot in (
            (tr("btn.save") + " Map", self.save_map),
            (tr("btn.load") + " Map", self.load_map),
            (tr("btn.clear"), self.clear_map),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            bar2.addWidget(b)
        bar2.addStretch()
        layout.addLayout(bar2)

        self.meta = QLabel(tr("map.hint"))
        self.meta.setStyleSheet("color: #94a3b8; font-size: 12px; background: transparent; border: none;")
        layout.addWidget(self.meta)

        split = QSplitter(Qt.Horizontal)
        self.scene = DiagramScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.Antialiasing)
        self.view.setDragMode(QGraphicsView.RubberBandDrag)
        self.view.setStyleSheet("background: #0f0f14; border: 1px solid #2a2a3c; border-radius: 12px;")
        split.addWidget(self.view)

        side = QFrame()
        side.setObjectName("sidePanel")
        side.setMinimumWidth(270)
        side.setMaximumWidth(360)
        side.setStyleSheet(
            "#sidePanel { background: #161622; border: 1px solid #2a2a3c; border-radius: 12px; }"
            "#sidePanel QLabel { background: transparent; border: none; }"
        )
        side_l = QVBoxLayout(side)
        side_l.setContentsMargins(14, 14, 14, 14)
        side_l.setSpacing(8)
        head = QLabel(tr("map.edit"))
        head.setStyleSheet(
            "font-weight: 700; color: #7dd3fc; font-size: 13px; background: transparent; border: none;"
        )
        side_l.addWidget(head)

        self.ed_label = QLineEdit()
        self.ed_ip = QLineEdit()
        self.ed_ip.setPlaceholderText("192.168.1.10")
        self.ed_notes = QLineEdit()
        self.ed_group = QComboBox()
        self._refill_group_box(self.ed_group)

        side_l.addWidget(_field_row(tr("label.name"), self.ed_label))
        side_l.addWidget(_field_row(tr("label.ip"), self.ed_ip))
        side_l.addWidget(_field_row(tr("label.notes"), self.ed_notes))
        side_l.addWidget(_field_row("گروه" if _fa() else "Group", self.ed_group))

        apply_btn = QPushButton(tr("btn.apply"))
        apply_btn.clicked.connect(self.apply_editor)
        side_l.addWidget(apply_btn)
        probe_btn = QPushButton(tr("btn.ping"))
        probe_btn.setObjectName("primaryBtn")
        probe_btn.clicked.connect(self.probe_selected)
        side_l.addWidget(probe_btn)

        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("Probe…" if not _fa() else "نتیجه بررسی…")
        side_l.addWidget(self.detail, 1)
        split.addWidget(side)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        layout.addWidget(split, 1)

        legend = QLabel(
            "PC · Server · Router · Switch · Firewall · AP · Cloud · Phone · Printer · Camera · IoT  |  "
            + ("حلقه رنگی = گروه/اداره" if _fa() else "Colored ring = department group")
        )
        legend.setStyleSheet("color: #64748b; font-size: 11px; background: transparent; border: none;")
        legend.setWordWrap(True)
        layout.addWidget(legend)

    def _refill_kind_box(self) -> None:
        cur = self.kind_box.currentData() if hasattr(self, "kind_box") and self.kind_box.count() else None
        self.kind_box.blockSignals(True)
        self.kind_box.clear()
        for k in NODE_KINDS:
            self.kind_box.addItem(_kind_label(k), k)
        if cur is not None:
            idx = self.kind_box.findData(cur)
            if idx >= 0:
                self.kind_box.setCurrentIndex(idx)
        self.kind_box.blockSignals(False)

    def _refill_group_box(self, box: Optional[QComboBox] = None) -> None:
        target = box or getattr(self, "group_box", None)
        if target is None:
            return
        cur = target.currentData() if target.count() else None
        target.blockSignals(True)
        target.clear()
        for g in self.doc.groups:
            target.addItem(g.name, g.id)
        if cur is not None:
            idx = target.findData(cur)
            if idx >= 0:
                target.setCurrentIndex(idx)
        target.blockSignals(False)

    def _refill_filter_box(self) -> None:
        if not hasattr(self, "filter_box"):
            return
        cur = self.filter_box.currentData() if self.filter_box.count() else ""
        self.filter_box.blockSignals(True)
        self.filter_box.clear()
        self.filter_box.addItem("همه" if _fa() else "All", "")
        for g in self.doc.groups:
            self.filter_box.addItem(g.name, g.id)
        idx = self.filter_box.findData(cur)
        if idx >= 0:
            self.filter_box.setCurrentIndex(idx)
        self.filter_box.blockSignals(False)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        try:
            if hasattr(self, "kind_box"):
                self._refill_kind_box()
            if hasattr(self, "group_box"):
                self._refill_group_box()
        except Exception:
            logger.exception("topology showEvent refresh failed")

    def add_group(self) -> None:
        prompt = "نام گروه / اداره:" if _fa() else "Group / department name:"
        default = f"اداره {len(self.doc.groups) + 1}" if _fa() else f"Dept {len(self.doc.groups) + 1}"
        name, ok = QInputDialog.getText(self, "Group", prompt, text=default)
        if not ok or not name.strip():
            return
        g = DiagramGroup(
            id=str(uuid.uuid4())[:8],
            name=name.strip(),
            color=GROUP_COLORS[len(self.doc.groups) % len(GROUP_COLORS)],
        )
        self.doc.groups.append(g)
        self._refill_group_box()
        self._refill_group_box(self.ed_group)
        self._refill_filter_box()
        self.meta.setText(("گروه «%s» اضافه شد" if _fa() else "Group «%s» added") % g.name)

    def add_device(self) -> None:
        kind = self.kind_box.currentData()
        if not kind:
            return
        idx = _next_index(self.doc.nodes, kind)
        name = f"{_kind_label(kind)} {idx}"
        n = len(self.doc.nodes)
        gid = self.group_box.currentData() or ""
        node = DiagramNode(
            id=str(uuid.uuid4())[:8],
            kind=kind,
            label=name,
            x=float(120 + (n % 6) * 130),
            y=float(120 + (n // 6) * 130),
            group_id=gid or "",
        )
        self.doc.nodes.append(node)
        grp = self._group_by_id(node.group_id)
        item = DrawNodeItem(node, grp)
        self.scene.addItem(item)
        self.scene.node_items[node.id] = item
        self.meta.setText(f"+ {name}" + (f" · {grp.name}" if grp else ""))

    def _toggle_link(self, on: bool) -> None:
        self.scene.link_mode = on
        self.scene.link_source = None
        self.view.setDragMode(QGraphicsView.NoDrag if on else QGraphicsView.RubberBandDrag)
        self.meta.setText(tr("btn.draw_link") + (" ON" if on else " OFF"))

    def add_link(self, a: DrawNodeItem, b: DrawNodeItem) -> None:
        for L in self.doc.links:
            if {L.source, L.target} == {a.node.id, b.node.id}:
                return
        link = DiagramLink(id=str(uuid.uuid4())[:8], source=a.node.id, target=b.node.id)
        self.doc.links.append(link)
        item = DrawLinkItem(link, a, b)
        self.scene.addItem(item)
        self.scene.link_items[link.id] = item

    def delete_selected(self) -> None:
        for item in list(self.scene.selectedItems()):
            if isinstance(item, DrawLinkItem):
                self.doc.links = [L for L in self.doc.links if L.id != item.link.id]
                if item in item.a._links:
                    item.a._links.remove(item)
                if item in item.b._links:
                    item.b._links.remove(item)
                self.scene.link_items.pop(item.link.id, None)
                self.scene.removeItem(item)
            elif isinstance(item, DrawNodeItem):
                nid = item.node.id
                for lid, lit in list(self.scene.link_items.items()):
                    if lit.link.source == nid or lit.link.target == nid:
                        self.scene.removeItem(lit)
                        self.scene.link_items.pop(lid, None)
                self.doc.links = [L for L in self.doc.links if L.source != nid and L.target != nid]
                self.doc.nodes = [n for n in self.doc.nodes if n.id != nid]
                self.scene.node_items.pop(nid, None)
                self.scene.removeItem(item)

    def open_node_editor(self, item: DrawNodeItem) -> None:
        self.scene.clearSelection()
        item.setSelected(True)
        self.ed_label.setText(item.node.label)
        self.ed_ip.setText(item.node.ip)
        self.ed_notes.setText(item.node.notes)
        self._refill_group_box(self.ed_group)
        idx = self.ed_group.findData(item.node.group_id)
        if idx >= 0:
            self.ed_group.setCurrentIndex(idx)

    def apply_editor(self) -> None:
        items = [i for i in self.scene.selectedItems() if isinstance(i, DrawNodeItem)]
        if not items:
            QMessageBox.information(self, "Edit", "Select a device first.")
            return
        item = items[0]
        item.node.label = self.ed_label.text().strip() or item.node.label
        item.node.ip = self.ed_ip.text().strip()
        item.node.notes = self.ed_notes.text().strip()
        item.node.group_id = self.ed_group.currentData() or ""
        item.group = self._group_by_id(item.node.group_id)
        item.refresh()
        self._apply_filter()

    def probe_selected(self) -> None:
        items = [i for i in self.scene.selectedItems() if isinstance(i, DrawNodeItem)]
        ip = self.ed_ip.text().strip()
        label = self.ed_label.text().strip() or "Device"
        if items:
            ip = items[0].node.ip or ip
            label = items[0].node.label
        if not ip:
            QMessageBox.information(self, "Probe", "Set an IP first.")
            return
        self.detail.setPlainText("…")
        self._probe = ProbeWorker(ip, label)
        self._probe.finished_ok.connect(self.detail.setPlainText)
        self._probe.failed.connect(lambda m: self.detail.setPlainText(str(m)))
        self._probe.start()

    def _apply_filter(self) -> None:
        gid = self.filter_box.currentData() if hasattr(self, "filter_box") else ""
        for nid, item in self.scene.node_items.items():
            if not gid:
                item.setVisible(True)
            else:
                item.setVisible(item.node.group_id == gid)
        for lit in self.scene.link_items.values():
            lit.setVisible(lit.a.isVisible() and lit.b.isVisible())

    def save_map(self) -> None:
        for item in self.scene.node_items.values():
            item.node.x = item.pos().x()
            item.node.y = item.pos().y()
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Map", str(self._maps_dir() / "network_map.json"), "Map JSON (*.json)"
        )
        if path:
            Path(path).write_text(json.dumps(self.doc.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
            self.meta.setText(f"Saved: {path}")

    def load_map(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Load Map", str(self._maps_dir()), "Map JSON (*.json)")
        if not path:
            return
        try:
            self.doc = DiagramDoc.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
            if not self.doc.groups:
                self._ensure_default_groups()
            self._rebuild_scene()
            self._refill_group_box()
            self._refill_group_box(self.ed_group)
            self._refill_filter_box()
            self.meta.setText(f"Loaded: {path}")
        except Exception as e:
            QMessageBox.warning(self, "Load", str(e))

    def clear_map(self) -> None:
        if QMessageBox.question(self, "Clear", "Clear map?") != QMessageBox.Yes:
            return
        self.doc = DiagramDoc()
        self._ensure_default_groups()
        self._rebuild_scene()
        self._refill_group_box()
        self._refill_group_box(self.ed_group)
        self._refill_filter_box()

    def _rebuild_scene(self) -> None:
        self.scene.clear()
        self.scene.node_items.clear()
        self.scene.link_items.clear()
        self.scene.link_source = None
        for n in self.doc.nodes:
            grp = self._group_by_id(n.group_id)
            item = DrawNodeItem(n, grp)
            self.scene.addItem(item)
            self.scene.node_items[n.id] = item
        for L in self.doc.links:
            a = self.scene.node_items.get(L.source)
            b = self.scene.node_items.get(L.target)
            if a and b:
                lit = DrawLinkItem(L, a, b)
                self.scene.addItem(lit)
                self.scene.link_items[L.id] = lit
        self._apply_filter()
