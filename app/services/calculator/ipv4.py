"""Professional IPv4 / Subnet / VLSM calculator – pure Python, no external deps."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class IPv4NetworkInfo:
    network: str = ""
    broadcast: str = ""
    netmask: str = ""
    wildcard: str = ""
    prefix: int = 0
    host_min: str = ""
    host_max: str = ""
    num_hosts: int = 0
    num_addresses: int = 0
    is_private: bool = False
    is_loopback: bool = False
    is_multicast: bool = False
    binary_network: str = ""
    binary_netmask: str = ""
    hex_network: str = ""
    class_letter: str = ""
    cidr: str = ""


@dataclass
class VLSMResult:
    requested_hosts: int
    allocated_prefix: int
    network: str
    netmask: str
    host_min: str
    host_max: str
    broadcast: str
    num_hosts: int
    wasted: int


class IPv4Calculator:
    """Full IPv4 subnet calculator including VLSM and summarization helpers."""

    @staticmethod
    def parse(cidr_or_ip: str, mask: Optional[str] = None) -> IPv4NetworkInfo:
        """
        Accepts:
          - "192.168.1.0/24"
          - "192.168.1.10" + mask "255.255.255.0"
          - "192.168.1.10/24"
        """
        text = cidr_or_ip.strip()
        if mask:
            # convert dotted mask to prefix
            try:
                prefix = ipaddress.IPv4Network(f"0.0.0.0/{mask}").prefixlen
            except Exception as exc:
                raise ValueError(f"Invalid subnet mask: {mask}") from exc
            if "/" not in text:
                text = f"{text}/{prefix}"
            else:
                text = text.split("/")[0] + f"/{prefix}"

        try:
            # strict=False allows host bits set
            net = ipaddress.IPv4Network(text, strict=False)
        except Exception as exc:
            raise ValueError(f"Invalid IPv4 address/CIDR: {cidr_or_ip}") from exc

        hosts = list(net.hosts())
        info = IPv4NetworkInfo(
            network=str(net.network_address),
            broadcast=str(net.broadcast_address),
            netmask=str(net.netmask),
            wildcard=str(net.hostmask),
            prefix=net.prefixlen,
            host_min=str(hosts[0]) if hosts else str(net.network_address),
            host_max=str(hosts[-1]) if hosts else str(net.broadcast_address),
            num_hosts=net.num_addresses - 2 if net.num_addresses >= 2 else 0,
            num_addresses=net.num_addresses,
            is_private=net.is_private,
            is_loopback=net.is_loopback,
            is_multicast=net.is_multicast,
            binary_network=format(int(net.network_address), "032b"),
            binary_netmask=format(int(net.netmask), "032b"),
            hex_network=format(int(net.network_address), "08X"),
            class_letter=_ip_class(net.network_address),
            cidr=str(net),
        )
        return info

    @staticmethod
    def split_subnet(cidr: str, new_prefix: int) -> List[IPv4NetworkInfo]:
        """Split a network into smaller subnets of given prefix."""
        net = ipaddress.IPv4Network(cidr, strict=False)
        if new_prefix < net.prefixlen or new_prefix > 32:
            raise ValueError(f"new_prefix must be between {net.prefixlen} and 32")
        return [IPv4Calculator.parse(str(s)) for s in net.subnets(new_prefix=new_prefix)]

    @staticmethod
    def vlsm(base_cidr: str, host_requirements: List[int]) -> List[VLSMResult]:
        """
        Variable Length Subnet Mask allocation.
        host_requirements: list of required usable hosts (sorted descending recommended).
        """
        base = ipaddress.IPv4Network(base_cidr, strict=False)
        # work on remaining space as list of free networks
        free: List[ipaddress.IPv4Network] = [base]
        results: List[VLSMResult] = []

        # largest first
        reqs = sorted(host_requirements, reverse=True)

        for need in reqs:
            # hosts needed + network + broadcast
            needed_size = need + 2
            # find smallest power-of-2 block that fits
            size = 1
            while size < needed_size:
                size *= 2
            prefix = 32 - (size.bit_length() - 1)

            allocated = None
            for i, block in enumerate(free):
                if block.prefixlen <= prefix and block.num_addresses >= size:
                    # take first subnet of required size from this block
                    subnets = list(block.subnets(new_prefix=prefix))
                    allocated = subnets[0]
                    # remaining parts of the block
                    remaining = []
                    # re-add unused sibling space
                    cursor = int(allocated.network_address) + allocated.num_addresses
                    end = int(block.broadcast_address) + 1
                    # simple approach: re-split the original block excluding allocated
                    rest = list(block.address_exclude(allocated))
                    free.pop(i)
                    free[i:i] = rest  # insert remaining back
                    break

            if allocated is None:
                raise ValueError(f"Not enough space in {base_cidr} for {need} hosts")

            hosts = list(allocated.hosts())
            results.append(
                VLSMResult(
                    requested_hosts=need,
                    allocated_prefix=allocated.prefixlen,
                    network=str(allocated.network_address),
                    netmask=str(allocated.netmask),
                    host_min=str(hosts[0]) if hosts else str(allocated.network_address),
                    host_max=str(hosts[-1]) if hosts else str(allocated.broadcast_address),
                    broadcast=str(allocated.broadcast_address),
                    num_hosts=allocated.num_addresses - 2 if allocated.num_addresses >= 2 else 0,
                    wasted=(allocated.num_addresses - 2) - need if allocated.num_addresses >= 2 else 0,
                )
            )

        return results

    @staticmethod
    def summarize(cidrs: List[str]) -> str:
        """Return the smallest supernet that covers all given networks (best-effort)."""
        nets = [ipaddress.IPv4Network(c, strict=False) for c in cidrs]
        if not nets:
            raise ValueError("No networks provided")
        collapsed = list(ipaddress.collapse_addresses(nets))
        if len(collapsed) == 1:
            return str(collapsed[0])
        # if multiple, return the covering supernet of first and last
        return str(ipaddress.collapse_addresses(nets)[0]) if collapsed else str(nets[0])

    @staticmethod
    def hosts_in_range(start: str, end: str) -> int:
        a = int(ipaddress.IPv4Address(start))
        b = int(ipaddress.IPv4Address(end))
        if b < a:
            a, b = b, a
        return b - a + 1


def _ip_class(addr: ipaddress.IPv4Address) -> str:
    first = int(addr) >> 24
    if first < 128:
        return "A"
    if first < 192:
        return "B"
    if first < 224:
        return "C"
    if first < 240:
        return "D (Multicast)"
    return "E (Reserved)"
