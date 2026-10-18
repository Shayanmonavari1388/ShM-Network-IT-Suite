"""Export inventory / scan data to CSV JSON Markdown."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from app.core.config import get_config


class DataExporter:
    def _dir(self) -> Path:
        d = Path(get_config().root_dir) / "reports" / "exports"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def export_json(self, name: str, rows: List[Dict[str, Any]]) -> Path:
        path = self._dir() / f"{name}_{_ts()}.json"
        path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def export_csv(self, name: str, rows: List[Dict[str, Any]]) -> Path:
        path = self._dir() / f"{name}_{_ts()}.csv"
        if not rows:
            path.write_text("", encoding="utf-8")
            return path
        keys = list(rows[0].keys())
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        return path

    def export_markdown(self, name: str, title: str, rows: List[Dict[str, Any]]) -> Path:
        path = self._dir() / f"{name}_{_ts()}.md"
        lines = [f"# {title}", "", f"Generated: {datetime.now(timezone.utc).isoformat()}", ""]
        if rows:
            keys = list(rows[0].keys())
            lines.append("| " + " | ".join(keys) + " |")
            lines.append("| " + " | ".join(["---"] * len(keys)) + " |")
            for r in rows:
                lines.append("| " + " | ".join(str(r.get(k, ""))[:40] for k in keys) + " |")
        path.write_text("\n".join(lines), encoding="utf-8")
        return path


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
