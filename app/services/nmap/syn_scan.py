"""Half-open SYN scan. Needs root/raw or scapy+Npcap."""

from __future__ import annotations

import random
import socket
import struct
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SynPort:
    port: int
    state: str  # open | closed | filtered
    reason: str = ""


@dataclass
class SynReport:
    host: str
    ports: List[SynPort] = field(default_factory=list)
    engine: str = ""
    error: str = ""
    success: bool = False


def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    s = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    return ~s & 0xFFFF


class SynScanner:
    def scan(self, host: str, ports: List[int], timeout: float = 1.0) -> SynReport:
        host = host.strip()
        # resolve
        try:
            dst_ip = socket.gethostbyname(host)
        except Exception as exc:
            return SynReport(host=host, error=f"resolve failed: {exc}")

        # Prefer scapy if available (cross-platform with Npcap on Windows)
        try:
            return self._scan_scapy(dst_ip, ports, timeout)
        except ImportError:
            pass
        except Exception as exc:
            logger.debug("scapy SYN failed: %s", exc)

        # Linux-style raw socket SYN
        try:
            return self._scan_raw(dst_ip, ports, timeout)
        except PermissionError as exc:
            return SynReport(
                host=host,
                engine="none",
                error="SYN scan needs admin/root (raw socket) or: pip install scapy + Npcap on Windows",
                success=False,
            )
        except Exception as exc:
            return SynReport(host=host, engine="raw", error=str(exc), success=False)

    def _scan_scapy(self, dst_ip: str, ports: List[int], timeout: float) -> SynReport:
        from scapy.all import IP, TCP, sr1, conf  # type: ignore

        conf.verb = 0
        report = SynReport(host=dst_ip, engine="scapy-syn", success=True)
        for port in ports:
            try:
                pkt = IP(dst=dst_ip) / TCP(dport=port, flags="S")
                ans = sr1(pkt, timeout=timeout, verbose=0)
                if ans is None:
                    report.ports.append(SynPort(port, "filtered", "no-response"))
                elif ans.haslayer(TCP):
                    flags = ans.getlayer(TCP).flags
                    if flags & 0x12 == 0x12:  # SYN+ACK
                        # send RST
                        try:
                            from scapy.all import send
                            send(IP(dst=dst_ip) / TCP(dport=port, flags="R"), verbose=0)
                        except Exception:
                            pass
                        report.ports.append(SynPort(port, "open", "syn-ack"))
                    elif flags & 0x4:
                        report.ports.append(SynPort(port, "closed", "rst"))
                    else:
                        report.ports.append(SynPort(port, "filtered", f"flags={flags}"))
                else:
                    report.ports.append(SynPort(port, "filtered", "non-tcp"))
            except Exception as exc:
                report.ports.append(SynPort(port, "filtered", str(exc)[:40]))
        return report

    def _scan_raw(self, dst_ip: str, ports: List[int], timeout: float) -> SynReport:
        report = SynReport(host=dst_ip, engine="raw-syn", success=True)
        # local IP for IP header
        tmp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            tmp.connect((dst_ip, 80))
            src_ip = tmp.getsockname()[0]
        finally:
            tmp.close()

        for port in ports:
            state, reason = self._raw_one(src_ip, dst_ip, port, timeout)
            report.ports.append(SynPort(port, state, reason))
        return report

    def _raw_one(self, src_ip: str, dst_ip: str, dst_port: int, timeout: float) -> Tuple[str, str]:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_TCP)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 1)
            sock.settimeout(timeout)
        except PermissionError:
            raise
        except OSError as exc:
            return "filtered", str(exc)[:40]

        src_port = random.randint(20000, 60000)
        seq = random.randint(0, 0xFFFFFFFF)
        # IP header
        ip_ver_ihl = 0x45
        ip_tos = 0
        ip_tot_len = 20 + 20
        ip_id = random.randint(0, 65535)
        ip_frag = 0
        ip_ttl = 64
        ip_proto = socket.IPPROTO_TCP
        ip_check = 0
        ip_saddr = socket.inet_aton(src_ip)
        ip_daddr = socket.inet_aton(dst_ip)
        ip_header = struct.pack(
            "!BBHHHBBH4s4s",
            ip_ver_ihl, ip_tos, ip_tot_len, ip_id, ip_frag, ip_ttl, ip_proto, ip_check, ip_saddr, ip_daddr,
        )
        # TCP header SYN
        tcp_offset_flags = (5 << 12) | 0x02  # SYN
        tcp_header = struct.pack(
            "!HHLLBBHHH",
            src_port, dst_port, seq, 0, tcp_offset_flags >> 8, tcp_offset_flags & 0xFF, 64240, 0, 0,
        )
        # pseudo for checksum
        pseudo = struct.pack("!4s4sBBH", ip_saddr, ip_daddr, 0, ip_proto, 20)
        tcp_check = _checksum(pseudo + tcp_header)
        tcp_header = struct.pack(
            "!HHLLBBHHH",
            src_port, dst_port, seq, 0, tcp_offset_flags >> 8, tcp_offset_flags & 0xFF, 64240, tcp_check, 0,
        )
        packet = ip_header + tcp_header
        try:
            sock.sendto(packet, (dst_ip, 0))
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    data, _ = sock.recvfrom(65535)
                except socket.timeout:
                    break
                if len(data) < 40:
                    continue
                # parse IP
                ihl = (data[0] & 0xF) * 4
                if data[9] != socket.IPPROTO_TCP:
                    continue
                tcp = data[ihl:]
                if len(tcp) < 14:
                    continue
                sport, dport = struct.unpack("!HH", tcp[0:4])
                flags = tcp[13]
                if dport != src_port or sport != dst_port:
                    continue
                sock.close()
                if flags & 0x12 == 0x12:
                    return "open", "syn-ack"
                if flags & 0x04:
                    return "closed", "rst"
                return "filtered", f"flags={flags}"
            sock.close()
            return "filtered", "no-response"
        except Exception as exc:
            try:
                sock.close()
            except Exception:
                pass
            return "filtered", str(exc)[:40]
