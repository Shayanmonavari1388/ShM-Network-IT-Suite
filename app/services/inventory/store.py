"""Host inventory – persist discovered hosts in SQLite."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.logging import get_logger
from app.database.session import get_session
from app.models.host import Host

logger = get_logger(__name__)


class InventoryService:
    def upsert_host(
        self,
        ip: str,
        hostname: str = "",
        mac: str = "",
        vendor: str = "",
        status: str = "unknown",
        latency_ms: Optional[float] = None,
        project_id: Optional[int] = None,
        device_type: str = "",
    ) -> Host:
        with get_session() as session:
            row = session.query(Host).filter(Host.ip == ip).first()
            now = datetime.now(timezone.utc)
            if row:
                if hostname:
                    row.hostname = hostname
                if mac:
                    row.mac = mac
                if vendor:
                    row.vendor = vendor
                if status:
                    row.status = status
                if latency_ms is not None:
                    row.latency_ms = latency_ms
                if device_type:
                    row.device_type = device_type
                row.last_seen = now
                session.commit()
                session.refresh(row)
                return row
            row = Host(
                ip=ip,
                hostname=hostname or None,
                mac=mac or None,
                vendor=vendor or None,
                status=status,
                latency_ms=latency_ms,
                project_id=project_id,
                device_type=device_type or None,
                first_seen=now,
                last_seen=now,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return row

    def list_hosts(self, project_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with get_session() as session:
            q = session.query(Host)
            if project_id is not None:
                q = q.filter(Host.project_id == project_id)
            rows = q.order_by(Host.last_seen.desc()).all()
            return [
                {
                    "id": r.id,
                    "ip": r.ip,
                    "hostname": r.hostname or "",
                    "mac": r.mac or "",
                    "vendor": r.vendor or "",
                    "status": r.status,
                    "latency_ms": r.latency_ms,
                    "device_type": r.device_type or "",
                    "first_seen": r.first_seen.isoformat() if r.first_seen else "",
                    "last_seen": r.last_seen.isoformat() if r.last_seen else "",
                }
                for r in rows
            ]

    def delete_host(self, ip: str) -> bool:
        with get_session() as session:
            row = session.query(Host).filter(Host.ip == ip).first()
            if not row:
                return False
            session.delete(row)
            session.commit()
            return True

    def import_from_discovery(self, discovered: list) -> int:
        """Accept list of objects/dicts with ip, hostname, mac, status, latency."""
        count = 0
        for item in discovered:
            if isinstance(item, dict):
                d = item
            else:
                d = {
                    "ip": getattr(item, "ip", ""),
                    "hostname": getattr(item, "hostname", "") or getattr(item, "name", ""),
                    "mac": getattr(item, "mac", "") or getattr(item, "mac_address", ""),
                    "status": getattr(item, "status", "online"),
                    "latency_ms": getattr(item, "latency", None) or getattr(item, "latency_ms", None),
                    "vendor": getattr(item, "vendor", ""),
                }
            ip = (d.get("ip") or "").strip()
            if not ip:
                continue
            self.upsert_host(
                ip=ip,
                hostname=d.get("hostname") or "",
                mac=d.get("mac") or "",
                vendor=d.get("vendor") or "",
                status=d.get("status") or "online",
                latency_ms=d.get("latency_ms"),
            )
            count += 1
        return count
