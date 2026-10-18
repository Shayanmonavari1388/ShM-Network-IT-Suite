"""Projects management view."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.database.session import get_session
from app.models.project import Project
from app.ui.i18n import tr
from app.core.logging import get_logger
from app.core.events import ProjectChanged, get_event_bus

logger = get_logger(__name__)


class ProjectsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)

        title = QLabel(tr("menu.projects"))
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        form = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Project name (e.g. Home Network)")
        form.addWidget(self.name_edit)
        create_btn = QPushButton(tr("project.create"))
        create_btn.clicked.connect(self._create)
        form.addWidget(create_btn)
        layout.addLayout(form)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._activate)
        layout.addWidget(self.list)

        btn_row = QHBoxLayout()
        activate_btn = QPushButton(tr("project.select"))
        activate_btn.clicked.connect(self._activate_current)
        btn_row.addWidget(activate_btn)
        refresh_btn = QPushButton(tr("btn.refresh"))
        refresh_btn.clicked.connect(self.refresh)
        btn_row.addWidget(refresh_btn)
        layout.addLayout(btn_row)

    def refresh(self) -> None:
        self.list.clear()
        try:
            with get_session() as session:
                projects = session.query(Project).order_by(Project.name).all()
                for p in projects:
                    marker = "★ " if p.is_active else ""
                    self.list.addItem(f"{marker}{p.name}  (id={p.id})")
        except Exception as exc:
            logger.exception("Failed to load projects: %s", exc)

    def _create(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            return
        try:
            with get_session() as session:
                existing = session.query(Project).filter_by(name=name).first()
                if existing:
                    QMessageBox.warning(self, "Exists", "A project with this name already exists.")
                    return
                p = Project(name=name, is_active=False)
                session.add(p)
            self.name_edit.clear()
            self.refresh()
            logger.info("Project created: %s", name)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _activate_current(self) -> None:
        item = self.list.currentItem()
        if item:
            self._activate(item)

    def _activate(self, item) -> None:
        text = item.text()
        # Extract id
        try:
            pid = int(text.split("id=")[-1].rstrip(")"))
        except Exception:
            return
        try:
            with get_session() as session:
                # Deactivate all
                for p in session.query(Project).all():
                    p.is_active = False
                proj = session.get(Project, pid)
                if proj:
                    proj.is_active = True
                    get_event_bus().publish(
                        ProjectChanged(project_id=proj.id, project_name=proj.name, source="ProjectsView")
                    )
                    QMessageBox.information(self, "Active", f"Project '{proj.name}' is now active.")
            self.refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
