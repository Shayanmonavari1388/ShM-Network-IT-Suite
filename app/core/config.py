"""Configuration loader and access."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .exceptions import AppError, ErrorCode
from .version import APP_NAME


# Resolve project root relative to this file
_CORE_DIR = Path(__file__).resolve().parent
_APP_DIR = _CORE_DIR.parent
_ROOT_DIR = _APP_DIR.parent


def get_project_root() -> Path:
    """Return absolute path to project root (where main.py lives)."""
    return _ROOT_DIR


@dataclass
class AppConfig:
    """Typed configuration object."""

    raw: dict[str, Any] = field(default_factory=dict)
    root_dir: Path = field(default_factory=get_project_root)

    def get(self, *keys: str, default: Any = None) -> Any:
        node = self.raw
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    @property
    def app_name(self) -> str:
        return self.get("app", "name", default=APP_NAME)

    @property
    def version(self) -> str:
        return self.get("app", "version", default="0.0.0")

    @property
    def is_first_run(self) -> bool:
        return bool(self.get("app", "first_run", default=True))

    @property
    def theme(self) -> str:
        return self.get("ui", "theme", default="system")

    @property
    def language(self) -> str:
        return self.get("ui", "language", default="en")

    @property
    def db_path(self) -> Path:
        rel = self.get("database", "path", default="data/shm_suite.db")
        path = self.root_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def log_file(self) -> Path:
        rel = self.get("logging", "file", default="logs/app.log")
        path = self.root_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def log_level(self) -> str:
        return self.get("logging", "level", default="INFO")

    @property
    def developer_mode(self) -> bool:
        return bool(self.get("security", "developer_mode", default=False))

    def set(self, *keys: str, value: Any) -> None:
        if not keys:
            return
        node = self.raw
        for key in keys[:-1]:
            if key not in node or not isinstance(node[key], dict):
                node[key] = {}
            node = node[key]
        node[keys[-1]] = value

    def save(self, path: Optional[Path] = None) -> None:
        target = path or (self.root_dir / "config.json")
        with open(target, "w", encoding="utf-8") as f:
            json.dump(self.raw, f, indent=2, ensure_ascii=False)


_config: Optional[AppConfig] = None


def load_config(path: Optional[Path] = None) -> AppConfig:
    """Load configuration from JSON file."""
    global _config
    root = get_project_root()
    cfg_path = path or (root / "config.json")

    if not cfg_path.exists():
        raise AppError(
            code=ErrorCode.CONFIG_ERROR,
            message="Configuration file not found",
            technical_details=str(cfg_path),
            source="config",
        )

    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise AppError(
            code=ErrorCode.CONFIG_ERROR,
            message="Failed to parse configuration file",
            technical_details=str(exc),
            source="config",
        ) from exc

    _config = AppConfig(raw=data, root_dir=root)
    return _config


def get_config() -> AppConfig:
    """Return the loaded configuration (must call load_config first)."""
    if _config is None:
        return load_config()
    return _config
