"""Dissect with scapy when it's installed; falls back is handled by caller."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from app.services.pcap.dissector import Frame, Layer

try:
    from scapy.all import Ether, IP, IPv6, TCP, UDP, ARP, ICMP, DNS, Raw, rdpcap  # noqa: F401
    from scapy.packet import Packet
    import scapy.layers.all  # noqa: F401 — register common layers

    HAS_SCAPY = True
except ImportError:
    HAS_SCAPY = False
    Packet = object  # type: ignore


def _layer_summary(pkt) -> List[Layer]:
    layers: List[Layer] = []
    cur = pkt
    while cur is not None:
        name = cur.__class__.__name__
        if name in ("NoPayload", "Padding"):
            break
        fields = {}
        try:
            for k, v in cur.fields.items():
                if v is None:
                    continue
                s = str(v)
                if len(s) > 120:
                    s = s[:117] + "..."
                fields[k] = s
        except Exception:
            pass
        summary = cur.summary() if hasattr(cur, "summary") else name
        layers.append(Layer(name=name, summary=summary[:160], fields=fields))
        cur = cur.payload if hasattr(cur, "payload") else None
        if cur is not None and cur.__class__.__name__ in ("NoPayload",):
            break
    return layers


def dissect_bytes(data: bytes, index: int = 0) -> Optional[Frame]:
    if not HAS_SCAPY or not data:
        return None
    try:
        # guess link type: if looks like eth, use Ether else IP
        if len(data) >= 14:
            pkt = Ether(data)
        else:
            pkt = IP(data)
        fr = Frame(index=index, length=len(data), raw_hex=data[:80].hex())
        fr.layers = _layer_summary(pkt)
        return fr
    except Exception:
        return None


def read_pcap_scapy(path: str, max_frames: int = 500) -> Optional[List[Frame]]:
    if not HAS_SCAPY:
        return None
    try:
        pkts = rdpcap(str(path))
    except Exception:
        return None
    out: List[Frame] = []
    for i, pkt in enumerate(pkts[:max_frames]):
        raw = bytes(pkt) if hasattr(pkt, "__bytes__") else b""
        fr = Frame(index=i, length=len(raw) or len(pkt), raw_hex=raw[:80].hex() if raw else "")
        fr.layers = _layer_summary(pkt)
        out.append(fr)
    return out
