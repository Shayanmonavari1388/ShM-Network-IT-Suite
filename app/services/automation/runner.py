"""Simple automation: predefined safe jobs (no arbitrary shell by default)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class AutomationJob:
    id: str
    name: str
    description: str
    last_run: str = ""
    last_result: str = ""


class AutomationService:
    def __init__(self) -> None:
        self._jobs: Dict[str, AutomationJob] = {
            "snapshot": AutomationJob(
                id="snapshot",
                name="Export system snapshot report",
                description="Collect system/firewall/ports and write Markdown under reports/",
            ),
            "ping_gateway": AutomationJob(
                id="ping_gateway",
                name="Ping default gateway",
                description="ICMP reachability check of the default gateway",
            ),
            "list_interfaces": AutomationJob(
                id="list_interfaces",
                name="List network interfaces",
                description="Refresh and summarize local NICs",
            ),
        }

    def list_jobs(self) -> List[AutomationJob]:
        return list(self._jobs.values())

    def run(self, job_id: str) -> str:
        job = self._jobs.get(job_id)
        if not job:
            return f"Unknown job: {job_id}"
        try:
            if job_id == "snapshot":
                from app.services.reports import ReportExporter
                path = ReportExporter().export_system_snapshot()
                result = f"Report: {path}"
            elif job_id == "ping_gateway":
                from app.platform import get_platform_adapter
                from app.services.network.diagnostics import DiagnosticsService
                gw = get_platform_adapter().get_default_gateway() or "127.0.0.1"
                r = DiagnosticsService().ping(gw, count=2)
                result = f"gateway={gw} loss={r.get('packet_loss')}% avg={r.get('rtt_avg')}"
            elif job_id == "list_interfaces":
                from app.services.network.interfaces import InterfaceService
                ifaces = InterfaceService().list_interfaces()
                result = f"{len(ifaces)} interfaces: " + ", ".join(i.name for i in ifaces[:8])
            else:
                result = "not implemented"
            job.last_run = datetime.now(timezone.utc).isoformat()
            job.last_result = result
            return result
        except Exception as exc:
            job.last_result = str(exc)
            logger.exception("Job %s failed", job_id)
            return str(exc)
