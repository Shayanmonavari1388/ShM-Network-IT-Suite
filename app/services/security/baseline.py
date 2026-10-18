"""Full local security baseline for Windows/Linux IT workstations – real OS queries only."""

from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass, field
from typing import List

from app.core.logging import get_logger
from app.services.security.audit import Finding

logger = get_logger(__name__)


def _cf() -> int:
    return subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0


def _run(cmd: list, timeout: float = 30) -> str:
    try:
        return subprocess.check_output(
            cmd, text=True, timeout=timeout, encoding="utf-8", errors="replace",
            creationflags=_cf() if platform.system().lower() == "windows" else 0,
            stderr=subprocess.STDOUT,
        )
    except Exception as exc:
        return f"ERROR: {exc}"


@dataclass
class BaselineReport:
    findings: List[Finding] = field(default_factory=list)
    sections: dict = field(default_factory=dict)


class SecurityBaseline:
    def run(self) -> BaselineReport:
        rep = BaselineReport()
        system = platform.system().lower()
        if system == "windows":
            self._windows(rep)
        else:
            self._linux(rep)
        # common via psutil
        self._common(rep)
        return rep

    def _common(self, rep: BaselineReport) -> None:
        try:
            import psutil
            # listening on 0.0.0.0
            exposed = []
            for c in psutil.net_connections(kind="inet"):
                if c.status == "LISTEN" and c.laddr:
                    ip = c.laddr.ip
                    if ip in ("0.0.0.0", "::", "::0"):
                        exposed.append(f"{ip}:{c.laddr.port}")
            rep.sections["listening_all_interfaces"] = exposed[:50]
            if exposed:
                rep.findings.append(
                    Finding(
                        "medium",
                        "network",
                        f"{len(exposed)} socket(s) listening on all interfaces",
                        ", ".join(exposed[:8]) + ("…" if len(exposed) > 8 else ""),
                    )
                )
        except Exception as exc:
            logger.debug("common baseline: %s", exc)

    def _windows(self, rep: BaselineReport) -> None:
        # Local admins
        out = _run(["net", "localgroup", "administrators"])
        rep.sections["local_admins"] = out
        lines = [ln.strip() for ln in out.splitlines() if ln.strip() and not ln.startswith("-")]
        # members after header
        members = []
        grab = False
        for ln in lines:
            if "Members" in ln or "اعضا" in ln:
                grab = True
                continue
            if grab and ln and not ln.startswith("The command") and "completed" not in ln.lower():
                if not ln.startswith("Alias") and not ln.startswith("Comment"):
                    members.append(ln)
        if len(members) > 3:
            rep.findings.append(
                Finding("medium", "accounts", "Many local Administrators", f"{len(members)} entries")
            )

        # Shares
        shares = _run(["net", "share"])
        rep.sections["shares"] = shares
        if "C$" in shares or "ADMIN$" in shares:
            rep.findings.append(
                Finding("info", "shares", "Admin shares present", "Default Windows admin shares (C$, ADMIN$)")
            )

        # Firewall profiles
        try:
            from app.services.security.firewall import FirewallService
            for p in FirewallService().get_profiles():
                if not getattr(p, "enabled", True):
                    rep.findings.append(
                        Finding("high", "firewall", f"Firewall profile off: {p.name}", "")
                    )
        except Exception:
            pass

        # Defender
        try:
            from app.services.security.defender import DefenderService
            st = DefenderService().get_status()
            if st.available and st.realtime_protection is False:
                rep.findings.append(
                    Finding("critical", "defender", "Realtime protection disabled", "")
                )
        except Exception:
            pass

        # Guest account
        guest = _run(["net", "user", "Guest"])
        rep.sections["guest_account"] = guest[:500]
        if "Account active" in guest and "Yes" in guest:
            rep.findings.append(
                Finding("high", "accounts", "Guest account active", "Disable Guest if not required")
            )

        # RDP enabled?
        rdp = _run(
            ["reg", "query", r"HKLM\SYSTEM\CurrentControlSet\Control\Terminal Server", "/v", "fDenyTSConnections"]
        )
        rep.sections["rdp"] = rdp
        if "0x0" in rdp:
            rep.findings.append(
                Finding("medium", "rdp", "Remote Desktop connections allowed", "Ensure NLA + strong auth")
            )

        # Scheduled tasks sample
        tasks = _run(["schtasks", "/query", "/fo", "LIST"], timeout=60)
        rep.sections["scheduled_tasks_sample"] = "\n".join(tasks.splitlines()[:80])

    def _linux(self, rep: BaselineReport) -> None:
        out = _run(["who"])
        rep.sections["logged_in"] = out
        sudoers = _run(["grep", "-E", "^[^#]", "/etc/sudoers"])
        if not sudoers.startswith("ERROR"):
            rep.sections["sudoers"] = sudoers[:1000]
        ssh = _run(["sshd", "-T"]) if False else _run(["grep", "-E", "^(PermitRootLogin|PasswordAuthentication)", "/etc/ssh/sshd_config"])
        rep.sections["sshd"] = ssh
        if "PermitRootLogin yes" in ssh:
            rep.findings.append(Finding("high", "ssh", "PermitRootLogin yes", "Prefer prohibit-password or no"))
