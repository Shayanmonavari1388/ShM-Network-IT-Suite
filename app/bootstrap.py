"""Application bootstrap – initialize everything in correct order."""

from __future__ import annotations

import sys
from pathlib import Path

from app.core.config import load_config, get_config, get_project_root
from app.core.logging import setup_logging, get_logger
from app.core.container import get_container
from app.core.events import get_event_bus
from app.core.task_engine import TaskEngine
from app.core.plugin_manager import PluginManager
from app.database.engine import init_database
from app.platform import get_platform_adapter
from app.security.credential_store import CredentialStore
from app.security.audit_log import AuditService
from app.security.permission import ScopeEngine
from app.services.network import InterfaceService, DiagnosticsService


def bootstrap() -> None:
    """Initialize core systems. Must be called before UI."""
    # 1. Config
    load_config()
    # Apply saved language
    try:
        from app.ui.i18n import get_translator
        cfg = get_config()
        lang = cfg.raw.get("ui", {}).get("language", "en")
        get_translator().set_language(lang)
    except Exception:
        pass
    cfg = get_config()

    # 2. Logging
    setup_logging()
    logger = get_logger("bootstrap")
    logger.info("=" * 60)
    logger.info("Starting %s v%s", cfg.app_name, cfg.version)
    logger.info("Project root: %s", get_project_root())

    # 3. Database
    init_database()
    logger.info("Database ready")

    # 4. Platform
    adapter = get_platform_adapter()
    logger.info("Platform adapter ready: %s", type(adapter).__name__)

    # 5. Core services into DI container
    container = get_container()
    bus = get_event_bus()
    task_engine = TaskEngine(event_bus=bus)
    plugin_mgr = PluginManager(get_project_root() / "plugins")
    try:
        plugin_mgr.discover()
    except Exception:
        logger.exception("Plugin discovery failed (non-fatal)")

    container.register_singleton(type(bus), bus)
    container.register_singleton(TaskEngine, task_engine)
    container.register_singleton(PluginManager, plugin_mgr)
    container.register_singleton(CredentialStore, CredentialStore())
    container.register_singleton(AuditService, AuditService())
    container.register_singleton(ScopeEngine, ScopeEngine())
    container.register_singleton(InterfaceService, InterfaceService())
    container.register_singleton(DiagnosticsService, DiagnosticsService(task_engine=task_engine))

    # 6. Health check log
    logger.info("Core systems initialized successfully")
    logger.info("Developer mode: %s", cfg.developer_mode)
