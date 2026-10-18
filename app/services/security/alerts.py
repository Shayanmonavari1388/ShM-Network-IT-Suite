"""Simple defensive security checks → findings/alerts (no false certainty)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List

from app.services.security.firewall import FirewallService
from app.services.security.defender import DefenderService
from app.services.security.connections import ConnectionService
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SecurityFinding:
    title: str
    severity: str  # info | low | medium | high
    category: str
    detail: str = ""
    evidence: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AlertEngine:
    """
    Runs lightweight posture checks. Results are informational (Likely / Observe),
    not definitive security verdicts.
    """

    def run_checks(self) -> List[SecurityFinding]:
        findings: List[SecurityFinding] = []

        # Firewall
        try:
            fw = FirewallService()
            profiles = fw.get_profiles()
            if profiles and not any(p.enabled for p in profiles):
                findings.append(SecurityFinding(
                    title="Firewall appears disabled on all profiles",
                    severity="high",
                    category="firewall",
                    detail="No enabled firewall profile detected. Verify in Windows Security.",
                    evidence=", ".join(f"{p.name}={p.enabled}" for p in profiles),
                ))
            elif profiles:
                disabled = [p.name for p in profiles if not p.enabled]
                if disabled:
                    findings.append(SecurityFinding(
                        title="Some firewall profiles disabled",
                        severity="medium",
                        category="firewall",
                        detail=f"Disabled: {', '.join(disabled)}",
                    ))
                else:
                    findings.append(SecurityFinding(
                        title="Firewall profiles enabled",
                        severity="info",
                        category="firewall",
                        detail=", ".join(f"{p.name}=on" for p in profiles),
                    ))
        except Exception as exc:
            findings.append(SecurityFinding(
                title="Firewall check failed",
                severity="low",
                category="firewall",
                detail=str(exc),
            ))

        # Defender
        try:
            st = DefenderService().get_status()
            if st.available:
                if st.realtime_protection is False:
                    findings.append(SecurityFinding(
                        title="Realtime protection appears off",
                        severity="high",
                        category="defender",
                        detail="Windows Defender realtime protection reported as disabled.",
                        evidence=st.product_name,
                    ))
                elif st.realtime_protection is True:
                    findings.append(SecurityFinding(
                        title="Realtime protection on",
                        severity="info",
                        category="defender",
                        detail=f"Product: {st.product_name}",
                    ))
                if st.signature_age_days is not None and st.signature_age_days > 7:
                    findings.append(SecurityFinding(
                        title="Antivirus signatures may be outdated",
                        severity="medium",
                        category="defender",
                        detail=f"Signature age: {st.signature_age_days} days",
                        evidence=st.signature_version,
                    ))
            else:
                findings.append(SecurityFinding(
                    title="Defender status unavailable",
                    severity="low",
                    category="defender",
                    detail=st.raw[:200] if st.raw else "Could not query Defender",
                ))
        except Exception as exc:
            findings.append(SecurityFinding(
                title="Defender check failed",
                severity="low",
                category="defender",
                detail=str(exc),
            ))

        # Listening ports – informational only
        try:
            ports = ConnectionService().listening_ports()
            interesting = [p for p in ports if p.port in (21, 23, 445, 3389, 5900, 1433, 3306) and p.protocol == "tcp"]
            for p in interesting:
                findings.append(SecurityFinding(
                    title=f"Listening on sensitive port {p.port}/{p.protocol}",
                    severity="medium",
                    category="ports",
                    detail=f"{p.address}:{p.port}  process={p.process_name or p.pid}",
                    evidence="Likely worth reviewing exposure; not automatically a vulnerability.",
                ))
            findings.append(SecurityFinding(
                title=f"{len(ports)} listening endpoints",
                severity="info",
                category="ports",
                detail="Review listening ports under Security → Ports",
            ))
        except Exception as exc:
            logger.debug("port check: %s", exc)

        return findings
