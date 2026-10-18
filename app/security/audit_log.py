"""Audit logging service."""

from __future__ import annotations

from typing import Optional

from app.database.session import get_session
from app.models.audit import AuditLog
from app.core.logging import get_logger

logger = get_logger(__name__)


class AuditService:
    def log(
        self,
        action: str,
        target: Optional[str] = None,
        tool: Optional[str] = None,
        parameters_summary: Optional[str] = None,
        result: Optional[str] = None,
        details: Optional[str] = None,
        user: Optional[str] = None,
        project_id: Optional[int] = None,
    ) -> None:
        # Never log secrets
        try:
            with get_session() as session:
                entry = AuditLog(
                    action=action,
                    target=target,
                    tool=tool,
                    parameters_summary=parameters_summary,
                    result=result,
                    details=details,
                    user=user,
                    project_id=project_id,
                )
                session.add(entry)
            logger.debug("Audit: %s → %s", action, target)
        except Exception as exc:
            logger.error("Failed to write audit log: %s", exc)
