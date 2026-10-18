"""Discover and load plugins from the plugins/ folder."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .events import PluginLoaded, PluginUnloaded, get_event_bus
from .logging import get_logger

logger = get_logger(__name__)


class PluginMetadata:
    def __init__(
        self,
        name: str,
        version: str = "0.0.0",
        description: str = "",
        author: str = "",
        entry_point: str = "plugin",
    ) -> None:
        self.name = name
        self.version = version
        self.description = description
        self.author = author
        self.entry_point = entry_point


class PluginManager:
    """Discover plugins under plugins/ and load by name."""

    def __init__(self, plugins_dir: Path) -> None:
        self.plugins_dir = plugins_dir
        self._loaded: Dict[str, Any] = {}
        self._metadata: Dict[str, PluginMetadata] = {}
        self._bus = get_event_bus()

    def discover(self) -> List[PluginMetadata]:
        """Scan plugins directory for valid plugins."""
        found: List[PluginMetadata] = []
        if not self.plugins_dir.exists():
            return found

        for item in self.plugins_dir.iterdir():
            if not item.is_dir():
                continue
            meta_file = item / "plugin.json"
            if meta_file.exists():
                try:
                    import json
                    data = json.loads(meta_file.read_text(encoding="utf-8"))
                    meta = PluginMetadata(
                        name=data.get("name", item.name),
                        version=data.get("version", "0.0.0"),
                        description=data.get("description", ""),
                        author=data.get("author", ""),
                        entry_point=data.get("entry_point", "plugin"),
                    )
                    self._metadata[meta.name] = meta
                    found.append(meta)
                except Exception as exc:
                    logger.warning("Invalid plugin metadata in %s: %s", item, exc)
        return found

    def load(self, name: str) -> bool:
        if name in self._loaded:
            return True
        meta = self._metadata.get(name)
        if not meta:
            logger.warning("Plugin %s not discovered", name)
            return False

        self._loaded[name] = {"meta": meta, "module": None}
        self._bus.publish(PluginLoaded(plugin_name=name, version=meta.version, source="PluginManager"))
        logger.info("Plugin loaded: %s v%s", name, meta.version)
        return True

    def unload(self, name: str) -> bool:
        if name not in self._loaded:
            return False
        del self._loaded[name]
        self._bus.publish(PluginUnloaded(plugin_name=name, source="PluginManager"))
        logger.info("Plugin unloaded: %s", name)
        return True

    def list_loaded(self) -> List[str]:
        return list(self._loaded.keys())

    def list_discovered(self) -> List[PluginMetadata]:
        return list(self._metadata.values())
