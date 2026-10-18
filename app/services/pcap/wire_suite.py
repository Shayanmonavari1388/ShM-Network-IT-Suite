"""Conversations / endpoints from connection table."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from app.services.pcap.flow_analyzer import FlowAnalyzer, FlowSnapshot, FlowRow, PORT_PROTO


@dataclass
class Conversation:
    a: str
    b: str
    packets: int = 0  # approximated as connection samples
    proto: str = "tcp"


@dataclass
class Endpoint:
    addr: str
    count: int = 0


@dataclass
class WireAnalysis:
    conversations: List[Conversation] = field(default_factory=list)
    endpoints: List[Endpoint] = field(default_factory=list)
    protocol_hierarchy: Dict[str, int] = field(default_factory=dict)
    status_counts: Dict[str, int] = field(default_factory=dict)
    rows: List[FlowRow] = field(default_factory=list)


class WireSuite:
    def analyze(self, sample_sec: float = 1.0, display_filter: str = "") -> WireAnalysis:
        snap = FlowAnalyzer().snapshot(sample_sec=sample_sec, established_only=False)
        rows = snap.rows
        flt = display_filter.strip().lower()
        if flt:
            rows = [
                r for r in rows
                if flt in r.laddr.lower()
                or flt in r.raddr.lower()
                or flt in r.process.lower()
                or flt in r.service.lower()
                or flt in r.proto.lower()
                or flt in r.status.lower()
            ]
        wa = WireAnalysis(rows=rows, status_counts=dict(Counter(r.status for r in rows)))
        # conversations
        conv: Dict[Tuple[str, str, str], int] = defaultdict(int)
        ep: Counter = Counter()
        proto_h: Counter = Counter()
        for r in rows:
            a, b = r.laddr, r.raddr or "(none)"
            key = tuple(sorted([a, b]) + [r.proto])
            conv[key] += 1
            if r.laddr:
                ep[r.laddr.split(":")[0]] += 1
            if r.raddr:
                ep[r.raddr.split(":")[0]] += 1
            name = r.service or r.proto
            proto_h[name] += 1
        wa.conversations = [
            Conversation(a=k[0], b=k[1], proto=k[2], packets=v)
            for k, v in sorted(conv.items(), key=lambda x: -x[1])[:200]
        ]
        wa.endpoints = [Endpoint(addr=a, count=c) for a, c in ep.most_common(100)]
        wa.protocol_hierarchy = dict(proto_h.most_common(50))
        return wa
