"""SNMP GET – pure Python SNMPv2c over UDP. No pysnmp required.

Implements a minimal BER subset sufficient for common sys* OIDs.
Never invents MIB values; empty/error if device does not respond.
"""

from __future__ import annotations

import random
import socket
import struct
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class SnmpResult:
    success: bool = False
    values: List[str] = field(default_factory=list)
    error: str = ""
    engine: str = "builtin-snmpv2c"


# BER helpers

def _ber_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    out = []
    while n:
        out.append(n & 0xFF)
        n >>= 8
    return bytes([0x80 | len(out)]) + bytes(reversed(out))


def _ber_int(tag: int, value: int) -> bytes:
    if value == 0:
        body = b"\x00"
    else:
        neg = value < 0
        if neg:
            value = -value
        body = b""
        while value:
            body = bytes([value & 0xFF]) + body
            value >>= 8
        if not neg and body[0] & 0x80:
            body = b"\x00" + body
    return bytes([tag]) + _ber_len(len(body)) + body


def _ber_octet(tag: int, data: bytes) -> bytes:
    return bytes([tag]) + _ber_len(len(data)) + data


def _ber_seq(tag: int, *parts: bytes) -> bytes:
    body = b"".join(parts)
    return bytes([tag]) + _ber_len(len(body)) + body


def _oid_to_bytes(oid: str) -> bytes:
    parts = [int(x) for x in oid.strip(".").split(".") if x]
    if len(parts) < 2:
        raise ValueError("OID too short")
    body = bytes([40 * parts[0] + parts[1]])
    for p in parts[2:]:
        if p < 0:
            raise ValueError("negative OID arc")
        stack = [p & 0x7F]
        p >>= 7
        while p:
            stack.append(0x80 | (p & 0x7F))
            p >>= 7
        body += bytes(reversed(stack))
    return _ber_octet(0x06, body)


def _encode_get(community: str, request_id: int, oids: List[str]) -> bytes:
    varbinds = []
    for oid in oids:
        # SEQUENCE { OID, NULL }
        varbinds.append(_ber_seq(0x30, _oid_to_bytes(oid), b"\x05\x00"))
    varbind_list = _ber_seq(0x30, *varbinds)
    # GetRequest-PDU: [0xA0] SEQUENCE { request-id, error-status, error-index, varbind-list }
    pdu = _ber_seq(
        0xA0,
        _ber_int(0x02, request_id),
        _ber_int(0x02, 0),
        _ber_int(0x02, 0),
        varbind_list,
    )
    # Message: SEQUENCE { version=1 (SNMPv2c), community, PDU }
    msg = _ber_seq(
        0x30,
        _ber_int(0x02, 1),  # SNMPv2c
        _ber_octet(0x04, community.encode("utf-8", errors="replace")),
        pdu,
    )
    return msg


def _read_len(buf: bytes, i: int) -> Tuple[int, int]:
    if i >= len(buf):
        raise ValueError("truncated")
    first = buf[i]
    i += 1
    if first < 0x80:
        return first, i
    n = first & 0x7F
    if i + n > len(buf):
        raise ValueError("truncated len")
    val = int.from_bytes(buf[i : i + n], "big")
    return val, i + n


def _parse_oid(data: bytes) -> str:
    if not data:
        return ""
    first = data[0]
    arcs = [first // 40, first % 40]
    i = 1
    while i < len(data):
        v = 0
        while i < len(data):
            b = data[i]
            i += 1
            v = (v << 7) | (b & 0x7F)
            if not (b & 0x80):
                break
        arcs.append(v)
    return ".".join(str(a) for a in arcs)


def _decode_value(tag: int, data: bytes) -> str:
    if tag == 0x02:  # INTEGER
        if not data:
            return "0"
        val = int.from_bytes(data, "big", signed=True)
        return str(val)
    if tag == 0x04:  # OCTET STRING
        try:
            return data.decode("utf-8")
        except Exception:
            return data.decode("latin-1", errors="replace")
    if tag == 0x06:  # OID
        return _parse_oid(data)
    if tag == 0x05:  # NULL
        return "NULL"
    if tag == 0x43:  # TimeTicks
        val = int.from_bytes(data, "big") if data else 0
        # hundredths of second
        secs = val / 100.0
        return f"timeticks={val} ({secs:.2f}s)"
    if tag == 0x41:  # Counter32
        return str(int.from_bytes(data, "big") if data else 0)
    if tag == 0x42:  # Gauge32
        return str(int.from_bytes(data, "big") if data else 0)
    if tag == 0x40:  # IpAddress
        if len(data) == 4:
            return ".".join(str(b) for b in data)
        return data.hex()
    return f"tag=0x{tag:02x} len={len(data)} hex={data[:32].hex()}"


def _parse_varbinds(buf: bytes) -> List[Tuple[str, str]]:
    """Walk BER and collect OID/value pairs from GetResponse."""
    results: List[Tuple[str, str]] = []

    def walk(i: int, end: int) -> int:
        while i < end:
            if i >= len(buf):
                break
            tag = buf[i]
            i += 1
            length, i = _read_len(buf, i)
            content_end = i + length
            if content_end > len(buf):
                break
            if tag in (0x30, 0xA0, 0xA2):  # SEQUENCE / PDU
                walk(i, content_end)
            elif tag == 0x06:  # OID – next sibling value often follows in parent seq
                oid = _parse_oid(buf[i:content_end])
                # look ahead for value at content_end within outer - handled by sequential walk
                # store pending oid
                walk._pending = oid  # type: ignore
            elif tag in (0x02, 0x04, 0x05, 0x40, 0x41, 0x42, 0x43, 0x44, 0x46):
                pending = getattr(walk, "_pending", None)
                val = _decode_value(tag, buf[i:content_end])
                if pending is not None:
                    results.append((pending, val))
                    walk._pending = None  # type: ignore
            i = content_end
        return i

    walk._pending = None  # type: ignore
    try:
        walk(0, len(buf))
    except Exception:
        pass
    return results


class SnmpTool:
    """Built-in SNMPv2c GET – UDP/161, no external library."""

    DEFAULT_OIDS = [
        ("1.3.6.1.2.1.1.1.0", "sysDescr"),
        ("1.3.6.1.2.1.1.5.0", "sysName"),
        ("1.3.6.1.2.1.1.3.0", "sysUpTime"),
    ]

    def get_sys(self, host: str, community: str = "public", timeout: float = 3.0) -> SnmpResult:
        r = SnmpResult(engine="builtin-snmpv2c")
        host = (host or "").strip()
        if not host:
            r.error = "Empty host"
            return r
        community = community or "public"
        oids = [o for o, _ in self.DEFAULT_OIDS]
        req_id = random.randint(1, 0x7FFFFFFF)
        try:
            packet = _encode_get(community, req_id, oids)
        except Exception as exc:
            r.error = f"encode failed: {exc}"
            return r

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(timeout)
            sock.sendto(packet, (host, 161))
            data, _addr = sock.recvfrom(65535)
            sock.close()
        except socket.timeout:
            r.error = f"Timeout waiting for SNMP response from {host}:161"
            return r
        except OSError as exc:
            r.error = str(exc)
            return r

        pairs = _parse_varbinds(data)
        name_map = {o: n for o, n in self.DEFAULT_OIDS}
        if not pairs:
            # raw fallback info – still honest
            r.error = "Response received but could not parse varbinds"
            r.values = [f"raw_bytes={len(data)}"]
            return r

        for oid, val in pairs:
            label = name_map.get(oid, oid)
            r.values.append(f"{label} ({oid}) = {val}")
        r.success = True
        return r
