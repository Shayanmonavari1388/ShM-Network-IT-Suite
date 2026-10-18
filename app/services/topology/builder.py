"""Build network topology graph from local discovery / ARP / gateway."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class TopologyNode:
    id: str  # usually IP
    label: str
    kind: str = "host"  # gateway | host | self | switch_unknown
    ip: str = ""
    mac: str = ""
    hostname: str = ""
    vendor: str = ""
    status: str = "unknown"  # online | offline | unknown
    latency_ms: Optional[float] = None
    x: float = 0.0
    y: float = 0.0


@dataclass
class TopologyEdge:
    source: str
    target: str
    kind: str = "l2"  # l2 | route


@dataclass
class TopologyGraph:
    nodes: List[TopologyNode] = field(default_factory=list)
    edges: List[TopologyEdge] = field(default_factory=list)


class TopologyBuilder:
    """
    Constructs a simple star/mesh topology:
    - Self (this machine)
    - Default gateway
    - Discovered hosts linked to gateway (logical)
    """

    def build(
        self,
        local_ip: str = "",
        gateway: str = "",
        hosts: Optional[List[dict]] = None,
    ) -> TopologyGraph:
        hosts = hosts or []
        graph = TopologyGraph()
        nodes: Dict[str, TopologyNode] = {}

        def add_node(**kw) -> TopologyNode:
            n = TopologyNode(**kw)
            nodes[n.id] = n
            return n

        # Self
        self_id = local_ip or "local"
        add_node(
            id=self_id,
            label=f"This PC\n{local_ip}" if local_ip else "This PC",
            kind="self",
            ip=local_ip,
            status="online",
            latency_ms=0.0,
        )

        # Gateway
        gw_id = None
        if gateway:
            gw_id = gateway
            add_node(
                id=gateway,
                label=f"Gateway\n{gateway}",
                kind="gateway",
                ip=gateway,
                status="unknown",
            )
            graph.edges.append(TopologyEdge(source=self_id, target=gateway, kind="route"))

        # Hosts from discovery / inventory
        for h in hosts:
            ip = str(h.get("ip") or "").strip()
            if not ip or ip in nodes:
                continue
            if ip == local_ip or ip == gateway:
                # enrich existing
                node = nodes.get(ip)
                if node:
                    node.hostname = h.get("hostname") or node.hostname
                    node.mac = h.get("mac") or node.mac
                    node.vendor = h.get("vendor") or node.vendor
                    node.status = h.get("status") or node.status
                    node.latency_ms = h.get("latency_ms", node.latency_ms)
                continue
            add_node(
                id=ip,
                label=(h.get("hostname") or ip),
                kind="host",
                ip=ip,
                mac=h.get("mac") or "",
                hostname=h.get("hostname") or "",
                vendor=h.get("vendor") or "",
                status=h.get("status") or "unknown",
                latency_ms=h.get("latency_ms"),
            )
            # link to gateway if known, else to self
            parent = gw_id or self_id
            graph.edges.append(TopologyEdge(source=parent, target=ip, kind="l2"))

        # Layout: gateway center, self left, hosts in circle
        import math
        center_x, center_y = 400.0, 300.0
        if gw_id and gw_id in nodes:
            nodes[gw_id].x, nodes[gw_id].y = center_x, center_y
        if self_id in nodes:
            nodes[self_id].x, nodes[self_id].y = center_x - 220, center_y

        host_nodes = [n for n in nodes.values() if n.kind == "host"]
        n = max(len(host_nodes), 1)
        radius = 180 + min(n, 20) * 8
        for i, node in enumerate(host_nodes):
            angle = (2 * math.pi * i / n) - math.pi / 2
            node.x = center_x + radius * math.cos(angle)
            node.y = center_y + radius * math.sin(angle)

        graph.nodes = list(nodes.values())
        return graph
