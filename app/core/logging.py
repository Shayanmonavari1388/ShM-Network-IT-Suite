"""Application logging with rotation."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from .config import get_config, get_project_root


_logger_initialized = False


def setup_logging(
    level: Optional[str] = None,
    log_file: Optional[Path] = None,
    console: bool = True,
) -> None:
    """Configure root logger once."""
    global _logger_initialized
    if _logger_initialized:
        return

    try:
        cfg = get_config()
        log_level = level or cfg.log_level
        log_path = log_file or cfg.log_file
        max_bytes = cfg.get("logging", "max_bytes", default=10 * 1024 * 1024)
        backup_count = cfg.get("logging", "backup_count", default=5)
        use_console = console if console is not None else cfg.get("logging", "console", default=True)
    except Exception:
        log_level = level or "INFO"
        log_path = log_file or (get_project_root() / "logs" / "app.log")
        max_bytes = 10 * 1024 * 1024
        backup_count = 5
        use_console = True

    log_path.parent.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # File handler with rotation
    fh = RotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    fh.setFormatter(formatter)
    root.addHandler(fh)

    if use_console:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(formatter)
        root.addHandler(ch)

    _logger_initialized = True
    logging.getLogger(__name__).info("Logging initialized → %s", log_path)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger."""
    return logging.getLogger(name)
