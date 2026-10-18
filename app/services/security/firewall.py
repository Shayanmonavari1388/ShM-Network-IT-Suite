"""Firewall status and rules – read-focused, safe-by-default."""

from __future__ import annotations

import platform
import re
import subprocess
from dataclasses import dataclass, field
from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class FirewallProfile:
    name: str  # Domain / Private / Public
    enabled: bool = False
    default_inbound: str = ""
    default_outbound: str = ""


@dataclass
class FirewallRule:
    name: str
    enabled: bool = True
    direction: str = ""  # Inbound / Outbound
    action: str = ""  # Allow / Block
    protocol: str = ""
    local_port: str = ""
    remote_port: str = ""
    program: str = ""
    profile: str = ""


class FirewallService:
    def get_profiles(self) -> List[FirewallProfile]:
        system = platform.system().lower()
        if system == "windows":
            return self._profiles_windows()
        return self._profiles_linux()

    def list_rules(self, direction: Optional[str] = None, limit: int = 300) -> List[FirewallRule]:
        system = platform.system().lower()
        if system == "windows":
            rules = self._rules_windows()
        else:
            rules = self._rules_linux()
        if direction:
            d = direction.lower()
            rules = [r for r in rules if r.direction.lower() == d]
        return rules[:limit]

    def is_enabled(self) -> bool:
        profiles = self.get_profiles()
        if not profiles:
            return False
        return any(p.enabled for p in profiles)

    def _profiles_windows(self) -> List[FirewallProfile]:
        profiles: List[FirewallProfile] = []
        try:
            out = subprocess.check_output(
                ["netsh", "advfirewall", "show", "allprofiles"],
                text=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            current_name = None
            current: dict = {}
            for line in out.splitlines():
                line = line.strip()
                if "Profile Settings" in line:
                    if current_name and current:
                        profiles.append(
                            FirewallProfile(
                                name=current_name,
                                enabled=current.get("state", "").lower() == "on",
                                default_inbound=current.get("inbound", ""),
                                default_outbound=current.get("outbound", ""),
                            )
                        )
                    # Domain Profile Settings:
                    current_name = line.replace("Profile Settings:", "").strip() or line
                    current = {}
                elif line.lower().startswith("state"):
                    current["state"] = line.split()[-1] if line.split() else ""
                elif "Inbound" in line and "Policy" in line:
                    current["inbound"] = line.split()[-1] if line.split() else ""
                elif "Outbound" in line and "Policy" in line:
                    current["outbound"] = line.split()[-1] if line.split() else ""
            if current_name and current:
                profiles.append(
                    FirewallProfile(
                        name=current_name,
                        enabled=current.get("state", "").lower() == "on",
                        default_inbound=current.get("inbound", ""),
                        default_outbound=current.get("outbound", ""),
                    )
                )
        except Exception as exc:
            logger.warning("Firewall profiles failed: %s", exc)
        return profiles

    def _rules_windows(self) -> List[FirewallRule]:
        rules: List[FirewallRule] = []
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-NetFirewallRule | "
                "Select-Object -First 400 DisplayName, Enabled, Direction, Action, Profile | "
                "ConvertTo-Csv -NoTypeInformation",
            ]
            out = subprocess.check_output(
                cmd,
                text=True,
                timeout=45,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            lines = out.strip().splitlines()
            for line in lines[1:]:
                parts = re.findall(r'"([^"]*)"', line)
                if len(parts) >= 4:
                    rules.append(
                        FirewallRule(
                            name=parts[0],
                            enabled=parts[1].lower() in ("true", "1", "yes"),
                            direction=parts[2],
                            action=parts[3],
                            profile=parts[4] if len(parts) > 4 else "",
                        )
                    )
        except Exception as exc:
            logger.warning("Firewall rules (PS) failed, trying netsh: %s", exc)
            try:
                out = subprocess.check_output(
                    ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
                    text=True,
                    timeout=60,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                current: Optional[FirewallRule] = None
                for line in out.splitlines():
                    line = line.strip()
                    if line.startswith("Rule Name:"):
                        if current:
                            rules.append(current)
                        current = FirewallRule(name=line.split(":", 1)[-1].strip())
                    elif current and line.startswith("Enabled:"):
                        current.enabled = "yes" in line.lower()
                    elif current and line.startswith("Direction:"):
                        current.direction = line.split(":", 1)[-1].strip()
                    elif current and line.startswith("Action:"):
                        current.action = line.split(":", 1)[-1].strip()
                    elif current and line.startswith("Protocol:"):
                        current.protocol = line.split(":", 1)[-1].strip()
                if current:
                    rules.append(current)
            except Exception as exc2:
                logger.error("netsh firewall rules failed: %s", exc2)
        return rules

    def _profiles_linux(self) -> List[FirewallProfile]:
        # ufw status or nft/iptables presence
        profiles = []
        try:
            out = subprocess.check_output(["ufw", "status"], text=True, timeout=10)
            enabled = "active" in out.lower() and "inactive" not in out.splitlines()[0].lower()
            profiles.append(
                FirewallProfile(name="ufw", enabled=enabled, default_inbound="see rules", default_outbound="see rules")
            )
        except FileNotFoundError:
            profiles.append(FirewallProfile(name="host", enabled=True, default_inbound="iptables/nft"))
        except Exception as exc:
            logger.debug("ufw status: %s", exc)
            profiles.append(FirewallProfile(name="host", enabled=False))
        return profiles

    def _rules_linux(self) -> List[FirewallRule]:
        rules: List[FirewallRule] = []
        try:
            out = subprocess.check_output(["iptables", "-L", "-n", "--line-numbers"], text=True, timeout=15)
            chain = ""
            for line in out.splitlines():
                if line.startswith("Chain"):
                    chain = line.split()[1]
                elif re.match(r"^\d+", line):
                    parts = line.split()
                    if len(parts) >= 3:
                        rules.append(
                            FirewallRule(
                                name=f"{chain}#{parts[0]}",
                                enabled=True,
                                direction="Inbound" if chain == "INPUT" else ("Outbound" if chain == "OUTPUT" else chain),
                                action=parts[1],
                                protocol=parts[2] if len(parts) > 2 else "",
                            )
                        )
        except Exception as exc:
            logger.debug("iptables list: %s", exc)
        return rules
