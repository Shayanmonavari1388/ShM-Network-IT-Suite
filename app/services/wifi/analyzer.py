"""Wi-Fi scanner – OS tools only. Detect adapters first, then scan."""

from __future__ import annotations

import platform
import re
import subprocess
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class WifiAdapter:
    name: str = ""
    description: str = ""
    state: str = ""
    radio: str = ""
    available: bool = True


@dataclass
class AccessPoint:
    ssid: str = ""
    bssid: str = ""
    signal: Optional[int] = None
    signal_dbm: Optional[int] = None
    channel: Optional[int] = None
    frequency: Optional[str] = None
    band: str = ""
    security: str = ""
    encryption: str = ""
    radio: str = ""


@dataclass
class CurrentConnection:
    ssid: str = ""
    bssid: str = ""
    signal: Optional[int] = None
    channel: Optional[int] = None
    band: str = ""
    ipv4: str = ""
    ipv6: str = ""
    state: str = ""
    radio: str = ""
    interface: str = ""


def _cf() -> int:
    return subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0


class WiFiService:
    def list_adapters(self) -> List[WifiAdapter]:
        system = platform.system().lower()
        if system == "windows":
            return self._adapters_windows()
        return self._adapters_linux()

    def scan(self) -> Tuple[List[AccessPoint], str]:
        """Return (aps, status_message)."""
        adapters = self.list_adapters()
        if not adapters:
            return [], "No Wi-Fi adapter detected. Check that WLAN hardware is present and drivers are installed."

        system = platform.system().lower()
        if system == "windows":
            # Check radio on
            for a in adapters:
                if a.state and "disabled" in a.state.lower():
                    return [], f"Wi-Fi adapter «{a.name}» radio appears disabled. Enable Wi-Fi in Windows settings."
            aps = self._scan_windows()
            if not aps:
                return [], (
                    f"Adapter found ({adapters[0].name}) but no networks listed. "
                    "Try: enable Wi-Fi, move closer to an AP, or run as user with WLAN access. "
                    "Some policies block netsh scans."
                )
            return aps, f"OK · adapter: {adapters[0].name}"
        aps = self._scan_linux()
        return aps, ("OK" if aps else "No APs found (nmcli/iw)")

    def current(self) -> Optional[CurrentConnection]:
        system = platform.system().lower()
        if system == "windows":
            return self._current_windows()
        return self._current_linux()

    def _adapters_windows(self) -> List[WifiAdapter]:
        adapters: List[WifiAdapter] = []
        try:
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"],
                text=True, timeout=12, encoding="utf-8", errors="replace",
                creationflags=_cf(),
            )
        except Exception as exc:
            logger.warning("wlan interfaces: %s", exc)
            # fallback: drivers
            try:
                out = subprocess.check_output(
                    ["netsh", "wlan", "show", "drivers"],
                    text=True, timeout=12, encoding="utf-8", errors="replace",
                    creationflags=_cf(),
                )
                if "Interface name" in out or "نام" in out or "Driver" in out:
                    adapters.append(WifiAdapter(name="WLAN", description="driver present", state="unknown"))
            except Exception:
                pass
            return adapters

        current: Optional[WifiAdapter] = None
        for line in out.splitlines():
            line = line.strip()
            low = line.lower()
            # English + common patterns
            if low.startswith("name") or low.startswith("نام"):
                if current and current.name:
                    adapters.append(current)
                name = line.split(":", 1)[-1].strip()
                current = WifiAdapter(name=name)
            elif current is None:
                continue
            elif "description" in low or "شرح" in low:
                current.description = line.split(":", 1)[-1].strip()
            elif low.startswith("state") or "وضعیت" in line:
                current.state = line.split(":", 1)[-1].strip()
            elif "radio" in low:
                current.radio = line.split(":", 1)[-1].strip()
        if current and current.name:
            adapters.append(current)

        # If interfaces empty but wireless NIC exists via psutil
        if not adapters:
            try:
                import psutil
                for name, addrs in psutil.net_if_addrs().items():
                    low = name.lower()
                    if any(x in low for x in ("wi-fi", "wifi", "wlan", "wireless", "802.11")):
                        adapters.append(WifiAdapter(name=name, description="detected via system", state="unknown"))
            except Exception:
                pass
        return adapters

    def _scan_windows(self) -> List[AccessPoint]:
        aps: List[AccessPoint] = []
        try:
            subprocess.run(
                ["netsh", "wlan", "show", "networks", "mode=bssid"],
                capture_output=True, text=True, timeout=20, creationflags=_cf(),
            )
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "networks", "mode=bssid"],
                text=True, timeout=20, encoding="utf-8", errors="replace",
                creationflags=_cf(),
            )
            aps = self._parse_netsh_networks(out)
        except Exception as exc:
            logger.warning("Wi-Fi scan failed: %s", exc)
        return aps

    def _parse_netsh_networks(self, text: str) -> List[AccessPoint]:
        aps: List[AccessPoint] = []
        current: Optional[AccessPoint] = None

        def flush():
            nonlocal current
            if current and (current.ssid or current.bssid):
                if current.channel:
                    current.band = "2.4 GHz" if current.channel <= 14 else "5 GHz"
                aps.append(current)
            current = None

        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            low = line.lower()
            # SSID line starts a network
            if re.match(r"SSID\s*\d*\s*:", line, re.I) and "bssid" not in low:
                flush()
                ssid = line.split(":", 1)[-1].strip()
                current = AccessPoint(ssid=ssid or "(hidden)")
            elif current is None:
                continue
            elif re.match(r"BSSID\s*\d*\s*:", line, re.I):
                # new BSSID under same SSID – if we already have bssid, flush clone
                bssid = line.split(":", 1)[-1].strip()
                if current.bssid:
                    flush()
                    current = AccessPoint(ssid=aps[-1].ssid if aps else "", bssid=bssid)
                else:
                    current.bssid = bssid
            elif "signal" in low:
                m = re.search(r"(\d+)\s*%", line)
                if m:
                    current.signal = int(m.group(1))
            elif "channel" in low or "کانال" in line:
                m = re.search(r"(\d+)", line.split(":", 1)[-1])
                if m:
                    current.channel = int(m.group(1))
            elif "authentication" in low or "احراز" in line:
                current.security = line.split(":", 1)[-1].strip()
            elif "encryption" in low:
                current.encryption = line.split(":", 1)[-1].strip()
            elif "radio" in low or "type" in low:
                current.radio = line.split(":", 1)[-1].strip()
        flush()
        return aps

    def _current_windows(self) -> Optional[CurrentConnection]:
        try:
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"],
                text=True, timeout=12, encoding="utf-8", errors="replace",
                creationflags=_cf(),
            )
            conn = CurrentConnection()
            for line in out.splitlines():
                line = line.strip()
                low = line.lower()
                if low.startswith("name") or low.startswith("نام"):
                    conn.interface = line.split(":", 1)[-1].strip()
                elif low.startswith("ssid") and "bssid" not in low:
                    conn.ssid = line.split(":", 1)[-1].strip()
                elif low.startswith("bssid"):
                    conn.bssid = line.split(":", 1)[-1].strip()
                elif "signal" in low:
                    m = re.search(r"(\d+)\s*%", line)
                    if m:
                        conn.signal = int(m.group(1))
                elif "channel" in low:
                    m = re.search(r"(\d+)", line.split(":", 1)[-1])
                    if m:
                        conn.channel = int(m.group(1))
                elif low.startswith("state") or "وضعیت" in line:
                    conn.state = line.split(":", 1)[-1].strip()
                elif "radio" in low:
                    conn.radio = line.split(":", 1)[-1].strip()
            if conn.ssid or conn.state:
                return conn
            return None
        except Exception as exc:
            logger.debug("Current Wi-Fi: %s", exc)
            return None

    def _adapters_linux(self) -> List[WifiAdapter]:
        adapters: List[WifiAdapter] = []
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "dev"],
                text=True, timeout=10,
            )
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 3 and parts[1] == "wifi":
                    adapters.append(WifiAdapter(name=parts[0], state=parts[2]))
        except Exception:
            try:
                out = subprocess.check_output(["iw", "dev"], text=True, timeout=10)
                for m in re.finditer(r"Interface\s+(\S+)", out):
                    adapters.append(WifiAdapter(name=m.group(1)))
            except Exception:
                pass
        return adapters

    def _scan_linux(self) -> List[AccessPoint]:
        aps: List[AccessPoint] = []
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "SSID,BSSID,SIGNAL,CHAN,FREQ,SECURITY", "dev", "wifi", "list"],
                text=True, timeout=20,
            )
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 4:
                    ap = AccessPoint(
                        ssid=parts[0] or "(hidden)",
                        bssid=parts[1],
                        signal=int(parts[2]) if parts[2].isdigit() else None,
                        channel=int(parts[3]) if parts[3].isdigit() else None,
                        frequency=parts[4] if len(parts) > 4 else "",
                        security=parts[5] if len(parts) > 5 else "",
                    )
                    if ap.channel:
                        ap.band = "2.4 GHz" if ap.channel <= 14 else "5 GHz"
                    aps.append(ap)
        except Exception as exc:
            logger.warning("linux wifi scan: %s", exc)
        return aps

    def _current_linux(self) -> Optional[CurrentConnection]:
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL,CHAN,SECURITY", "dev", "wifi"],
                text=True, timeout=10,
            )
            for line in out.splitlines():
                parts = line.split(":")
                if parts and parts[0] == "yes":
                    return CurrentConnection(
                        ssid=parts[1] if len(parts) > 1 else "",
                        signal=int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None,
                        channel=int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else None,
                        security=parts[4] if len(parts) > 4 else "",
                        state="connected",
                    )
        except Exception:
            pass
        return None
