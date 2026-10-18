"""IPv6 calculator – compression, expansion, prefix, type detection."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Optional


@dataclass
class IPv6NetworkInfo:
    address: str = ""
    compressed: str = ""
    exploded: str = ""
    network: str = ""
    prefix: int = 0
    host_part: str = ""
    is_link_local: bool = False
    is_private: bool = False  # ULA
    is_loopback: bool = False
    is_multicast: bool = False
    is_global: bool = False
    address_type: str = ""
    cidr: str = ""


class IPv6Calculator:
    @staticmethod
    def parse(addr: str, prefix: Optional[int] = None) -> IPv6NetworkInfo:
        text = addr.strip()
        if prefix is not None and "/" not in text:
            text = f"{text}/{prefix}"
        try:
            if "/" in text:
                net = ipaddress.IPv6Network(text, strict=False)
                ip = net.network_address
                pfx = net.prefixlen
            else:
                ip = ipaddress.IPv6Address(text)
                net = ipaddress.IPv6Network(f"{ip}/128", strict=False)
                pfx = 128
        except Exception as exc:
            raise ValueError(f"Invalid IPv6 address: {addr}") from exc

        # host part = address bits beyond prefix
        host_bits = 128 - pfx
        host_int = int(ip) & ((1 << host_bits) - 1) if host_bits else 0

        atype = _v6_type(ip)

        return IPv6NetworkInfo(
            address=str(ip),
            compressed=ip.compressed,
            exploded=ip.exploded,
            network=str(net.network_address),
            prefix=pfx,
            host_part=format(host_int, "x") if host_bits else "0",
            is_link_local=ip.is_link_local,
            is_private=ip.is_private,
            is_loopback=ip.is_loopback,
            is_multicast=ip.is_multicast,
            is_global=ip.is_global,
            address_type=atype,
            cidr=str(net) if "/" in text or prefix else str(ip),
        )

    @staticmethod
    def compress(addr: str) -> str:
        return ipaddress.IPv6Address(addr).compressed

    @staticmethod
    def expand(addr: str) -> str:
        return ipaddress.IPv6Address(addr).exploded

    @staticmethod
    def subnet(cidr: str, new_prefix: int) -> list[str]:
        net = ipaddress.IPv6Network(cidr, strict=False)
        if new_prefix < net.prefixlen or new_prefix > 128:
            raise ValueError(f"new_prefix must be {net.prefixlen}–128")
        # limit output for safety
        subs = list(net.subnets(new_prefix=new_prefix))
        if len(subs) > 256:
            return [str(s) for s in subs[:256]] + [f"... ({len(subs)} total)"]
        return [str(s) for s in subs]


def _v6_type(ip: ipaddress.IPv6Address) -> str:
    if ip.is_loopback:
        return "Loopback"
    if ip.is_unspecified:
        return "Unspecified"
    if ip.is_link_local:
        return "Link-Local"
    if ip.is_private:
        return "ULA (Unique Local)"
    if ip.is_multicast:
        return "Multicast"
    if ip.is_global:
        return "Global Unicast"
    if ip.ipv4_mapped:
        return "IPv4-Mapped"
    return "Other"
