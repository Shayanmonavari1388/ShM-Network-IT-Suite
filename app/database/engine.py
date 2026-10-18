"""SQLAlchemy engine and session factory."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import get_config
from app.core.logging import get_logger
from app.models.base import Base

# Import all models so metadata is populated
import app.models  # noqa: F401

logger = get_logger(__name__)

_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def get_engine() -> Engine:
    if _engine is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _engine


def get_session_factory() -> sessionmaker:
    if _SessionFactory is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _SessionFactory


def init_database(db_path: Optional[Path] = None, echo: bool = False) -> Engine:
    """Create engine, create all tables, return engine."""
    global _engine, _SessionFactory

    cfg = get_config()
    path = db_path or cfg.db_path
    path.parent.mkdir(parents=True, exist_ok=True)

    url = f"sqlite:///{path}"
    logger.info("Initializing database at %s", path)

    engine = create_engine(
        url,
        echo=echo or cfg.get("database", "echo", default=False),
        connect_args={"check_same_thread": False},
    )

    # Enable foreign keys for SQLite
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    _engine = engine
    _SessionFactory = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)

    logger.info("Database initialized successfully")
    return engine
