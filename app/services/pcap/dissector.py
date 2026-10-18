"""Frame dissector. Uses scapy if installed, else the built-in parsers."""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SUPPORTED = [
    "Ethernet", "VLAN", "ARP", "IPv4", "IPv6", "ICMP", "ICMPv6",
    "TCP", "UDP", "DNS", "DHCP", "HTTP", "TLS", "SSH",
    "NTP", "SNMP", "SMB", "NBNS", "LLMNR", "mDNS",
    "DNS-Answers", "DHCP-Options", "TLS-Cert", "MQTT", "Modbus",
    "LLDP", "OSPF", "BGP", "QUIC", "HTTP2",
    "STP", "CDP", "GRE", "ESP", "AH", "SIP",
]


@dataclass
class Layer:
    name: str
    summary: str
    fields: Dict[str, Any] = field(default_factory=dict)
    payload_offset: int = 0


@dataclass
class Frame:
    index: int
    length: int
    layers: List[Layer] = field(default_factory=list)
    raw_hex: str = ""


def _mac(b: bytes) -> str:
    return ":".join(f"{x:02x}" for x in b)


def _ip4(b: bytes) -> str:
    return ".".join(str(x) for x in b)


def _ip6(b: bytes) -> str:
    parts = []
    for i in range(0, 16, 2):
        parts.append(f"{b[i]:02x}{b[i+1]:02x}")
    return ":".join(parts)


def dissect_frame(data: bytes, index: int = 0) -> Frame:
    try:
        from app.services.pcap.scapy_backend import HAS_SCAPY, dissect_bytes
        if HAS_SCAPY:
            fr = dissect_bytes(data, index)
            if fr is not None and fr.layers:
                return fr
    except Exception:
        pass
    frame = Frame(index=index, length=len(data), raw_hex=data[:80].hex())
    if len(data) < 14:
        frame.layers.append(Layer("Raw", f"{len(data)} bytes", {"hex": data.hex()}))
        return frame

    dst, src = data[0:6], data[6:12]
    ethertype = struct.unpack("!H", data[12:14])[0]
    off = 14
    frame.layers.append(Layer("Ethernet", f"{_mac(src)} → {_mac(dst)} type=0x{ethertype:04x}", {
        "dst": _mac(dst), "src": _mac(src), "type": f"0x{ethertype:04x}",
    }, 14))

    if ethertype == 0x8100 and len(data) >= 18:
        tci = struct.unpack("!H", data[14:16])[0]
        ethertype = struct.unpack("!H", data[16:18])[0]
        off = 18
        frame.layers.append(Layer("VLAN", f"id={tci & 0xFFF} pcp={(tci >> 13) & 7}", {
            "vlan_id": tci & 0xFFF, "pcp": (tci >> 13) & 7, "type": f"0x{ethertype:04x}",
        }, 18))

    if ethertype == 0x0806:
        _arp(frame, data[off:])
        return frame
    if ethertype == 0x0800:
        _ipv4(frame, data[off:])
        return frame
    if ethertype == 0x86DD:
        _ipv6(frame, data[off:])
        return frame
    if ethertype == 0x88CC:
        _lldp(frame, data[off:])
        return frame
    if ethertype == 0x2000:
        _cdp(frame, data[off:])
        return frame
    # LLC / STP BPDU (DSAP/SSAP 0x42)
    if ethertype <= 1500 and len(data) >= off + 3:
        llc = data[off:]
        if len(llc) >= 3 and llc[0] == 0x42 and llc[1] == 0x42:
            _stp(frame, llc[3:] if len(llc) > 3 else llc)
            return frame

    frame.layers.append(Layer("Payload", f"ethertype=0x{ethertype:04x} len={len(data)-off}", {
        "hex": data[off:off+32].hex(),
    }))
    return frame


def _arp(frame: Frame, data: bytes) -> None:
    if len(data) < 28:
        frame.layers.append(Layer("ARP", "truncated", {}))
        return
    hw, proto, hlen, plen, op = struct.unpack("!HHBBH", data[0:8])
    sha, spa = _mac(data[8:14]), _ip4(data[14:18])
    tha, tpa = _mac(data[18:24]), _ip4(data[24:28])
    op_s = {1: "request", 2: "reply"}.get(op, str(op))
    frame.layers.append(Layer("ARP", f"{op_s} who-has {tpa} tell {spa}" if op == 1 else f"{op_s} {spa} is-at {sha}", {
        "operation": op_s, "sender_mac": sha, "sender_ip": spa, "target_mac": tha, "target_ip": tpa,
    }))


def _ipv4(frame: Frame, data: bytes) -> None:
    if len(data) < 20:
        frame.layers.append(Layer("IPv4", "truncated", {}))
        return
    vihl = data[0]
    version, ihl = vihl >> 4, (vihl & 0xF) * 4
    tos = data[1]
    total_len, ip_id, frag = struct.unpack("!HHH", data[2:8])
    ttl, proto, checksum = data[8], data[9], struct.unpack("!H", data[10:12])[0]
    src, dst = _ip4(data[12:16]), _ip4(data[16:20])
    frame.layers.append(Layer("IPv4", f"{src} → {dst} proto={proto} ttl={ttl}", {
        "version": version, "ihl": ihl, "tos": tos, "total_length": total_len,
        "id": ip_id, "flags_frag": frag, "ttl": ttl, "protocol": proto,
        "checksum": f"0x{checksum:04x}", "src": src, "dst": dst,
    }, ihl))
    payload = data[ihl:total_len] if total_len >= ihl else data[ihl:]
    _l4(frame, proto, payload)


def _ipv6(frame: Frame, data: bytes) -> None:
    if len(data) < 40:
        frame.layers.append(Layer("IPv6", "truncated", {}))
        return
    ver_tc_fl = struct.unpack("!I", data[0:4])[0]
    version = ver_tc_fl >> 28
    payload_len, next_hdr, hop = struct.unpack("!HBB", data[4:8])
    src, dst = _ip6(data[8:24]), _ip6(data[24:40])
    frame.layers.append(Layer("IPv6", f"{src} → {dst} nh={next_hdr} hop={hop}", {
        "version": version, "payload_length": payload_len, "next_header": next_hdr,
        "hop_limit": hop, "src": src, "dst": dst,
    }, 40))
    _l4(frame, next_hdr, data[40:40 + payload_len])


def _l4(frame: Frame, proto: int, payload: bytes) -> None:
    if proto == 1:
        _icmp(frame, payload)
    elif proto == 58:
        _icmp(frame, payload, v6=True)
    elif proto == 6:
        _tcp(frame, payload)
    elif proto == 17:
        _udp(frame, payload)
    elif proto == 2:
        frame.layers.append(Layer("IGMP", f"len={len(payload)}", {"hex": payload[:16].hex()}))
    elif proto == 89:
        _ospf(frame, payload)
    elif proto == 47:
        _gre(frame, payload)
    elif proto == 50:
        _esp(frame, payload)
    elif proto == 51:
        _ah(frame, payload)
    else:
        frame.layers.append(Layer(f"Proto-{proto}", f"len={len(payload)}", {"hex": payload[:24].hex()}))


def _icmp(frame: Frame, data: bytes, v6: bool = False) -> None:
    name = "ICMPv6" if v6 else "ICMP"
    if len(data) < 4:
        frame.layers.append(Layer(name, "truncated", {}))
        return
    typ, code, chk = data[0], data[1], struct.unpack("!H", data[2:4])[0]
    type_names = {
        0: "echo-reply", 3: "dest-unreachable", 8: "echo-request",
        11: "time-exceeded", 128: "echo-request", 129: "echo-reply",
    }
    tname = type_names.get(typ, str(typ))
    fields: Dict[str, Any] = {"type": typ, "type_name": tname, "code": code, "checksum": f"0x{chk:04x}"}
    if typ in (0, 8, 128, 129) and len(data) >= 8:
        ident, seq = struct.unpack("!HH", data[4:8])
        fields["identifier"] = ident
        fields["sequence"] = seq
    frame.layers.append(Layer(name, f"{tname} code={code}", fields))


def _tcp(frame: Frame, data: bytes) -> None:
    if len(data) < 20:
        frame.layers.append(Layer("TCP", "truncated", {}))
        return
    sport, dport, seq, ack, off_flags, win, chk, urg = struct.unpack("!HHLLHHHH", data[0:20])
    data_off = (off_flags >> 12) * 4
    flags = off_flags & 0x1FF
    flag_names = [n for bit, n in [
        (0x01, "FIN"), (0x02, "SYN"), (0x04, "RST"), (0x08, "PSH"),
        (0x10, "ACK"), (0x20, "URG"), (0x40, "ECE"), (0x80, "CWR"),
    ] if flags & bit]
    frame.layers.append(Layer("TCP", f"{sport} → {dport} [{' '.join(flag_names)}] win={win}", {
        "src_port": sport, "dst_port": dport, "seq": seq, "ack": ack,
        "header_len": data_off, "flags": " ".join(flag_names), "window": win,
        "checksum": f"0x{chk:04x}",
    }, data_off))
    app = data[data_off:]
    if app:
        _app(frame, sport, dport, app)


def _udp(frame: Frame, data: bytes) -> None:
    if len(data) < 8:
        frame.layers.append(Layer("UDP", "truncated", {}))
        return
    sport, dport, length, chk = struct.unpack("!HHHH", data[0:8])
    frame.layers.append(Layer("UDP", f"{sport} → {dport} len={length}", {
        "src_port": sport, "dst_port": dport, "length": length, "checksum": f"0x{chk:04x}",
    }, 8))
    app = data[8:]
    if dport == 53 or sport == 53:
        _dns(frame, app)
    elif dport in (67, 68) or sport in (67, 68):
        _dhcp(frame, app)
    elif dport == 123 or sport == 123:
        _ntp(frame, app)
    elif dport in (161, 162) or sport in (161, 162):
        _snmp(frame, app)
    elif dport == 137 or sport == 137:
        _nbns(frame, app)
    elif dport == 5355 or sport == 5355:
        _llmnr(frame, app)
    elif dport == 5353 or sport == 5353:
        _mdns(frame, app)
    elif dport == 443 or sport == 443:
        if _quic(frame, app):
            return
        if app:
            _app(frame, sport, dport, app)
    elif dport in (5060, 5061) or sport in (5060, 5061):
        _sip(frame, app)
    elif app:
        _app(frame, sport, dport, app)


def _dns_name(data: bytes, offset: int) -> Tuple[str, int]:
    labels = []
    jumped = False
    start = offset
    max_jumps = 10
    while offset < len(data) and max_jumps > 0:
        length = data[offset]
        if length == 0:
            offset += 1
            break
        if (length & 0xC0) == 0xC0:
            if offset + 1 >= len(data):
                break
            ptr = ((length & 0x3F) << 8) | data[offset + 1]
            if not jumped:
                start = offset + 2
            offset = ptr
            jumped = True
            max_jumps -= 1
            continue
        offset += 1
        labels.append(data[offset:offset + length].decode("utf-8", errors="replace"))
        offset += length
    name = ".".join(labels) if labels else "."
    return name, (start if jumped else offset)


_DNS_TYPE = {
    1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 12: "PTR", 15: "MX",
    16: "TXT", 28: "AAAA", 33: "SRV", 255: "ANY",
}


def _dns_rr(data: bytes, offset: int) -> Tuple[Dict[str, Any], int]:
    name, offset = _dns_name(data, offset)
    if offset + 10 > len(data):
        return {"name": name, "error": "truncated"}, offset
    rtype, rclass, ttl, rdlen = struct.unpack("!HHIH", data[offset:offset + 10])
    offset += 10
    rdata = data[offset:offset + rdlen]
    offset += rdlen
    tname = _DNS_TYPE.get(rtype, str(rtype))
    parsed = ""
    if rtype == 1 and len(rdata) == 4:
        parsed = _ip4(rdata)
    elif rtype == 28 and len(rdata) == 16:
        parsed = _ip6(rdata)
    elif rtype in (2, 5, 12) and rdata:
        try:
            parsed, _ = _dns_name(data, offset - rdlen)
        except Exception:
            parsed = rdata[:40].hex()
    elif rtype == 15 and len(rdata) >= 3:
        pref = struct.unpack("!H", rdata[0:2])[0]
        try:
            mx, _ = _dns_name(data, offset - rdlen + 2)
        except Exception:
            mx = rdata[2:].hex()
        parsed = f"{pref} {mx}"
    elif rtype == 16:
        parts = []
        i = 0
        while i < len(rdata):
            ln = rdata[i]; i += 1
            parts.append(rdata[i:i+ln].decode("utf-8", errors="replace"))
            i += ln
        parsed = " ".join(parts)
    else:
        parsed = rdata[:32].hex() if rdata else ""
    return {
        "name": name, "type": tname, "class": rclass, "ttl": ttl, "rdata": parsed,
    }, offset


def _dns(frame: Frame, data: bytes) -> None:
    if len(data) < 12:
        frame.layers.append(Layer("DNS", "truncated", {}))
        return
    txn, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[0:12])
    opcode = (flags >> 11) & 0xF
    rcode = flags & 0xF
    qr = "response" if flags & 0x8000 else "query"
    fields: Dict[str, Any] = {
        "id": txn, "qr": qr, "opcode": opcode, "rcode": rcode,
        "questions": qd, "answers": an, "authority": ns, "additional": ar,
    }
    off = 12
    qnames = []
    for _ in range(min(qd, 5)):
        if off >= len(data):
            break
        name, off = _dns_name(data, off)
        if off + 4 <= len(data):
            qtype, qclass = struct.unpack("!HH", data[off:off + 4])
            off += 4
            tname = _DNS_TYPE.get(qtype, str(qtype))
            qnames.append(f"{name} {tname}")
            fields.setdefault("queries", []).append({"name": name, "type": tname, "class": qclass})
    answers = []
    for _ in range(min(an, 10)):
        if off >= len(data):
            break
        rr, off = _dns_rr(data, off)
        answers.append(rr)
    if answers:
        fields["answer_rr"] = answers
    # authority + additional (light)
    auth = []
    for _ in range(min(ns, 5)):
        if off >= len(data):
            break
        rr, off = _dns_rr(data, off)
        auth.append(rr)
    if auth:
        fields["authority_rr"] = auth
    ans_s = ", ".join(f"{a.get('type')}={a.get('rdata')}" for a in answers[:4])
    summary = f"{qr} {', '.join(qnames) if qnames else ''} an={an}"
    if ans_s:
        summary += f" [{ans_s}]"
    frame.layers.append(Layer("DNS", summary.strip(), fields))


def _dhcp(frame: Frame, data: bytes) -> None:
    if len(data) < 240:
        frame.layers.append(Layer("DHCP", f"len={len(data)} (short)", {"hex": data[:32].hex()}))
        return
    op, htype, hlen, hops = data[0], data[1], data[2], data[3]
    xid = struct.unpack("!I", data[4:8])[0]
    secs, flags = struct.unpack("!HH", data[8:12])
    ciaddr, yiaddr = _ip4(data[12:16]), _ip4(data[16:20])
    siaddr, giaddr = _ip4(data[20:24]), _ip4(data[24:28])
    chaddr = _mac(data[28:34])
    op_s = {1: "BOOTREQUEST", 2: "BOOTREPLY"}.get(op, str(op))
    msg_type = ""
    options: Dict[str, Any] = {}
    opt_names = {
        1: "subnet_mask", 3: "router", 6: "dns", 12: "hostname",
        15: "domain", 28: "broadcast", 50: "requested_ip", 51: "lease_time",
        53: "message_type", 54: "server_id", 55: "parameter_list", 61: "client_id",
    }
    if data[236:240] == bytes([0x63, 0x82, 0x53, 0x63]):
        opt_off = 240
        while opt_off < len(data):
            code = data[opt_off]
            if code == 255:
                break
            if code == 0:
                opt_off += 1
                continue
            if opt_off + 1 >= len(data):
                break
            length = data[opt_off + 1]
            val = data[opt_off + 2:opt_off + 2 + length]
            if code == 53 and val:
                msg_type = {
                    1: "DISCOVER", 2: "OFFER", 3: "REQUEST", 4: "DECLINE",
                    5: "ACK", 6: "NAK", 7: "RELEASE", 8: "INFORM",
                }.get(val[0], str(val[0]))
                options["message_type"] = msg_type
            elif code in (1, 3, 6, 28, 50, 54) and len(val) >= 4:
                ips = [_ip4(val[i:i+4]) for i in range(0, len(val) - 3, 4)]
                options[opt_names.get(code, str(code))] = ips if len(ips) > 1 else ips[0]
            elif code == 51 and len(val) == 4:
                options["lease_time"] = struct.unpack("!I", val)[0]
            elif code in (12, 15):
                options[opt_names.get(code, str(code))] = val.decode("utf-8", errors="replace")
            elif code == 61:
                options["client_id"] = val.hex()
            elif code == 55:
                options["parameter_list"] = list(val)
            else:
                options[opt_names.get(code, f"opt_{code}")] = val[:20].hex()
            opt_off += 2 + length
    frame.layers.append(Layer("DHCP", f"{op_s} {msg_type} xid={xid:08x} yiaddr={yiaddr}", {
        "op": op_s, "message_type": msg_type, "xid": f"0x{xid:08x}",
        "ciaddr": ciaddr, "yiaddr": yiaddr, "siaddr": siaddr, "giaddr": giaddr,
        "chaddr": chaddr, "secs": secs, "options": options,
    }))


def _app(frame: Frame, sport: int, dport: int, data: bytes) -> None:
    if dport in (5060, 5061) or sport in (5060, 5061):
        _sip(frame, data)
        return
    # HTTP/2 connection preface
    if data.startswith(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n") or data.startswith(b"PRI * HTTP/2.0"):
        frame.layers.append(Layer("HTTP2", "connection preface", {"preface": True}))
        return
    # BGP (TCP 179)
    if dport == 179 or sport == 179:
        if _bgp(frame, data):
            return
    # SMB / CIFS (TCP 445 / 139)
    if dport in (445, 139) or sport in (445, 139):
        if _smb(frame, data):
            return
    # MQTT (TCP 1883 / 8883)
    if dport in (1883, 8883) or sport in (1883, 8883):
        if _mqtt(frame, data):
            return
    # Modbus TCP (502)
    if dport == 502 or sport == 502:
        if _modbus(frame, data):
            return
    # TLS handshake record
    if len(data) >= 5 and data[0] in (0x14, 0x15, 0x16, 0x17):
        content_type = {0x14: "ChangeCipherSpec", 0x15: "Alert", 0x16: "Handshake", 0x17: "ApplicationData"}.get(data[0], str(data[0]))
        ver = struct.unpack("!H", data[1:3])[0]
        length = struct.unpack("!H", data[3:5])[0]
        fields: Dict[str, Any] = {
            "content_type": content_type,
            "record_version": f"0x{ver:04x}",
            "length": length,
        }
        if data[0] == 0x16 and len(data) >= 6:
            hs = data[5]
            hs_name = {
                1: "ClientHello", 2: "ServerHello", 11: "Certificate",
                12: "ServerKeyExchange", 14: "ServerHelloDone", 16: "ClientKeyExchange",
                4: "NewSessionTicket", 8: "EncryptedExtensions", 11: "Certificate",
                15: "CertificateVerify", 20: "Finished",
            }.get(hs, str(hs))
            fields["handshake"] = hs_name
            # ClientHello: extract SNI if present (extension 0)
            if hs == 1 and len(data) >= 43:
                try:
                    # skip: type(1)+len(3)+ver(2)+random(32)+session_id_len(1)
                    i = 5 + 1 + 3 + 2 + 32  # record hdr already at 0; hs at 5
                    # Actually structure after record header (5 bytes): hs_type, hs_len[3], version[2], random[32]
                    i = 5 + 4 + 2 + 32  # hs_type + 3len + ver + random
                    if i < len(data):
                        sid_len = data[i]; i += 1 + sid_len
                    if i + 2 <= len(data):
                        cs_len = struct.unpack("!H", data[i:i+2])[0]; i += 2 + cs_len
                    if i < len(data):
                        comp_len = data[i]; i += 1 + comp_len
                    if i + 2 <= len(data):
                        ext_len = struct.unpack("!H", data[i:i+2])[0]; i += 2
                        end = min(len(data), i + ext_len)
                        while i + 4 <= end:
                            etype, elen = struct.unpack("!HH", data[i:i+4]); i += 4
                            edata = data[i:i+elen]; i += elen
                            if etype == 0 and len(edata) >= 5:  # SNI
                                # list_len(2) type(1) name_len(2) name
                                nlen = struct.unpack("!H", edata[3:5])[0]
                                sni = edata[5:5+nlen].decode("utf-8", errors="replace")
                                fields["sni"] = sni
                            elif etype == 16 and edata:  # ALPN
                                fields["alpn"] = edata[:40].hex()
                except Exception:
                    pass
            # Certificate: count certs in chain (opaque lengths)
            if hs == 11 and len(data) >= 10:
                try:
                    # hs_type + 3-byte len already; next 3-byte certs_len
                    clen = int.from_bytes(data[9:12], "big") if len(data) >= 12 else 0
                    fields["certificates_bytes"] = clen
                    # first cert length
                    j = 12
                    ncert = 0
                    sizes = []
                    while j + 3 <= len(data) and ncert < 5:
                        csz = int.from_bytes(data[j:j+3], "big")
                        sizes.append(csz)
                        ncert += 1
                        j += 3 + csz
                    fields["certificate_count"] = ncert
                    fields["certificate_sizes"] = sizes
                except Exception:
                    pass
            extra = ""
            if "sni" in fields:
                extra = f" SNI={fields['sni']}"
            if "certificate_count" in fields:
                extra = f" certs={fields['certificate_count']}"
            frame.layers.append(Layer("TLS", f"{content_type} {hs_name}{extra}", fields))
            return
        frame.layers.append(Layer("TLS", content_type, fields))
        return

    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        text = ""
    if text.startswith(("GET ", "POST ", "HEAD ", "PUT ", "DELETE ", "OPTIONS ", "HTTP/")):
        line = text.split("\r\n")[0][:160]
        headers = {}
        for ln in text.split("\r\n")[1:15]:
            if ":" in ln:
                k, _, v = ln.partition(":")
                headers[k.strip()] = v.strip()[:80]
        frame.layers.append(Layer("HTTP", line, {"request_line": line, "headers": headers}))
        return
    if text.startswith("SSH-"):
        frame.layers.append(Layer("SSH", text.split("\r\n")[0][:100], {"banner": text.split("\r\n")[0][:100]}))
        return
    if dport in (80, 8080, 443, 8443) or sport in (80, 8080, 443, 8443):
        frame.layers.append(Layer("Data", f"{len(data)} bytes", {"hex": data[:40].hex()}))



def _ntp(frame: Frame, data: bytes) -> None:
    if len(data) < 48:
        frame.layers.append(Layer("NTP", f"len={len(data)} (short)", {"hex": data[:16].hex()}))
        return
    li_vn_mode = data[0]
    li = (li_vn_mode >> 6) & 0x3
    vn = (li_vn_mode >> 3) & 0x7
    mode = li_vn_mode & 0x7
    mode_s = {1: "symmetric-active", 2: "symmetric-passive", 3: "client", 4: "server", 5: "broadcast"}.get(mode, str(mode))
    stratum = data[1]
    poll = data[2]
    precision = data[3]
    # Transmit timestamp at offset 40 (seconds since 1900)
    tx_sec = struct.unpack("!I", data[40:44])[0]
    frame.layers.append(Layer("NTP", f"v{vn} {mode_s} stratum={stratum}", {
        "leap": li, "version": vn, "mode": mode_s, "stratum": stratum,
        "poll": poll, "precision": precision, "tx_seconds_1900": tx_sec,
    }))


def _snmp(frame: Frame, data: bytes) -> None:
    if len(data) < 2:
        frame.layers.append(Layer("SNMP", "truncated", {}))
        return
    fields: Dict[str, Any] = {"length": len(data)}
    summary = f"SNMP PDU len={len(data)}"
    try:
        # SEQUENCE
        if data[0] != 0x30:
            frame.layers.append(Layer("SNMP", summary, {"hex": data[:24].hex()}))
            return
        i = 1
        # length
        first = data[i]; i += 1
        if first & 0x80:
            n = first & 0x7F
            i += n
        # version INTEGER
        if i < len(data) and data[i] == 0x02:
            i += 1
            ln = data[i]; i += 1
            ver = int.from_bytes(data[i:i+ln], "big") if ln else 0
            i += ln
            fields["version"] = {0: "v1", 1: "v2c", 3: "v3"}.get(ver, str(ver))
        # community OCTET STRING
        if i < len(data) and data[i] == 0x04:
            i += 1
            ln = data[i]; i += 1
            community = data[i:i+ln].decode("utf-8", errors="replace")
            fields["community"] = community
            i += ln
        # PDU type
        if i < len(data):
            tag = data[i]
            pdu = {
                0xA0: "GetRequest", 0xA1: "GetNextRequest", 0xA2: "GetResponse",
                0xA3: "SetRequest", 0xA5: "GetBulkRequest", 0xA7: "InformRequest",
                0xA8: "TrapV2",
            }.get(tag, f"tag=0x{tag:02x}")
            fields["pdu"] = pdu
            summary = f"{fields.get('version', '?')} {pdu} community={fields.get('community', '')}"
    except Exception as exc:
        fields["parse_error"] = str(exc)[:60]
    frame.layers.append(Layer("SNMP", summary.strip(), fields))


def _smb(frame: Frame, data: bytes) -> bool:
    # NetBIOS session header (4 bytes) + SMB
    off = 0
    if len(data) >= 4 and data[0] in (0x00, 0x81, 0x82, 0x83, 0x85):
        # possible NetBIOS over TCP
        length = int.from_bytes(data[1:4], "big")
        if len(data) >= 8 and data[4:8] in (b"\xffSMB", b"\xfeSMB", b"\xfdSMB"):
            off = 4
    if len(data) < off + 4:
        return False
    magic = data[off:off+4]
    if magic == b"\xffSMB":
        if len(data) < off + 32:
            frame.layers.append(Layer("SMB", "SMB1 truncated", {"magic": "\xffSMB"}))
            return True
        cmd = data[off + 4]
        status = struct.unpack("<I", data[off+5:off+9])[0]
        flags = data[off + 9]
        cmd_s = {
            0x72: "Negotiate", 0x73: "SessionSetup", 0x75: "TreeConnect",
            0x2e: "Read", 0x2f: "Write", 0x25: "Trans", 0xa2: "NTCreate",
        }.get(cmd, f"0x{cmd:02x}")
        frame.layers.append(Layer("SMB", f"SMB1 {cmd_s} status=0x{status:08x}", {
            "dialect": "SMB1", "command": cmd_s, "status": f"0x{status:08x}", "flags": flags,
        }))
        return True
    if magic == b"\xfeSMB":
        # SMB2 header
        if len(data) < off + 64:
            frame.layers.append(Layer("SMB", "SMB2 truncated", {"magic": "\xfeSMB"}))
            return True
        cmd = struct.unpack("<H", data[off+12:off+14])[0]
        cmd_s = {
            0: "Negotiate", 1: "SessionSetup", 3: "TreeConnect",
            5: "Create", 8: "Read", 9: "Write",
        }.get(cmd, str(cmd))
        status = struct.unpack("<I", data[off+8:off+12])[0]
        frame.layers.append(Layer("SMB", f"SMB2 {cmd_s} status=0x{status:08x}", {
            "dialect": "SMB2/3", "command": cmd_s, "status": f"0x{status:08x}",
        }))
        return True
    if magic == b"\xfdSMB":
        frame.layers.append(Layer("SMB", "SMB2 encrypted/transform", {"magic": "\xfdSMB"}))
        return True
    return False


def _nbns(frame: Frame, data: bytes) -> None:
    if len(data) < 12:
        frame.layers.append(Layer("NBNS", "truncated", {}))
        return
    txn, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[0:12])
    qr = "response" if flags & 0x8000 else "query"
    # first question name (netbios encoded)
    name = ""
    off = 12
    if off < len(data) and data[off] == 0x20 and off + 33 <= len(data):
        # 32-byte encoded netbios name
        enc = data[off+1:off+33]
        try:
            decoded = []
            for i in range(0, 32, 2):
                c = ((enc[i] - ord("A")) << 4) | (enc[i+1] - ord("A"))
                if c == 0x20 or c == 0:
                    break
                decoded.append(chr(c & 0x7F))
            name = "".join(decoded).strip()
        except Exception:
            name = enc[:16].decode("latin-1", errors="replace")
    frame.layers.append(Layer("NBNS", f"{qr} name={name or '?'} id={txn}", {
        "qr": qr, "id": txn, "questions": qd, "answers": an, "name": name,
    }))


def _llmnr(frame: Frame, data: bytes) -> None:
    if len(data) < 12:
        frame.layers.append(Layer("LLMNR", "truncated", {}))
        return
    # reuse DNS name parser
    txn, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[0:12])
    qr = "response" if flags & 0x8000 else "query"
    off = 12
    qname = ""
    if qd and off < len(data):
        qname, off = _dns_name(data, off)
    frame.layers.append(Layer("LLMNR", f"{qr} {qname} id={txn}", {
        "qr": qr, "id": txn, "name": qname, "questions": qd, "answers": an,
    }))


def _mdns(frame: Frame, data: bytes) -> None:
    if len(data) < 12:
        frame.layers.append(Layer("mDNS", "truncated", {}))
        return
    txn, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[0:12])
    qr = "response" if flags & 0x8000 else "query"
    off = 12
    names = []
    for _ in range(min(qd, 3)):
        if off >= len(data):
            break
        n, off = _dns_name(data, off)
        names.append(n)
        if off + 4 <= len(data):
            off += 4  # type class
    frame.layers.append(Layer("mDNS", f"{qr} {', '.join(names) if names else ''} an={an}", {
        "qr": qr, "id": txn, "queries": names, "questions": qd, "answers": an,
    }))



def _mqtt(frame: Frame, data: bytes) -> bool:
    if not data:
        return False
    b0 = data[0]
    msg_type = (b0 >> 4) & 0x0F
    names = {
        1: "CONNECT", 2: "CONNACK", 3: "PUBLISH", 4: "PUBACK",
        8: "SUBSCRIBE", 9: "SUBACK", 12: "PINGREQ", 13: "PINGRESP", 14: "DISCONNECT",
    }
    name = names.get(msg_type)
    if name is None and msg_type == 0:
        return False
    if name is None:
        name = f"type={msg_type}"
    fields: Dict[str, Any] = {"message_type": name, "flags": b0 & 0x0F}
    # Remaining length (variable)
    i = 1
    multiplier = 1
    remaining = 0
    for _ in range(4):
        if i >= len(data):
            break
        encoded = data[i]; i += 1
        remaining += (encoded & 0x7F) * multiplier
        if not (encoded & 0x80):
            break
        multiplier *= 128
    fields["remaining_length"] = remaining
    if msg_type == 1 and i + 8 <= len(data):
        # protocol name length
        plen = struct.unpack("!H", data[i:i+2])[0]
        proto = data[i+2:i+2+plen].decode("utf-8", errors="replace")
        fields["protocol"] = proto
        if i + 2 + plen < len(data):
            fields["protocol_level"] = data[i + 2 + plen]
    if msg_type == 3 and i + 2 <= len(data):
        tlen = struct.unpack("!H", data[i:i+2])[0]
        topic = data[i+2:i+2+tlen].decode("utf-8", errors="replace")
        fields["topic"] = topic
    frame.layers.append(Layer("MQTT", f"{name}" + (f" topic={fields['topic']}" if "topic" in fields else ""), fields))
    return True


def _modbus(frame: Frame, data: bytes) -> bool:
    # MBAP: tx_id(2) proto_id(2) length(2) unit(1) func(1)
    if len(data) < 8:
        return False
    tx_id, proto_id, length, unit, func = struct.unpack("!HHHBB", data[0:8])
    if proto_id != 0:
        return False
    func_names = {
        1: "ReadCoils", 2: "ReadDiscreteInputs", 3: "ReadHoldingRegisters",
        4: "ReadInputRegisters", 5: "WriteSingleCoil", 6: "WriteSingleRegister",
        15: "WriteMultipleCoils", 16: "WriteMultipleRegisters",
    }
    fname = func_names.get(func & 0x7F, f"0x{func:02x}")
    if func & 0x80:
        fname = "Exception-" + fname
    fields: Dict[str, Any] = {
        "transaction_id": tx_id, "protocol_id": proto_id, "length": length,
        "unit_id": unit, "function": fname, "function_code": func,
    }
    if len(data) >= 12 and func in (3, 4) and not (func & 0x80):
        start, qty = struct.unpack("!HH", data[8:12])
        fields["start_address"] = start
        fields["quantity"] = qty
    frame.layers.append(Layer("Modbus", f"{fname} unit={unit} tx={tx_id}", fields))
    return True



def _lldp(frame: Frame, data: bytes) -> None:
    fields: Dict[str, Any] = {}
    i = 0
    tlvs = []
    while i + 2 <= len(data) and len(tlvs) < 20:
        hdr = struct.unpack("!H", data[i:i+2])[0]
        tlv_type = hdr >> 9
        tlv_len = hdr & 0x1FF
        i += 2
        val = data[i:i+tlv_len]
        i += tlv_len
        if tlv_type == 0:
            break
        name = {1: "Chassis ID", 2: "Port ID", 3: "TTL", 4: "Port Description",
                5: "System Name", 6: "System Description", 7: "System Capabilities",
                8: "Management Address"}.get(tlv_type, f"TLV-{tlv_type}")
        if tlv_type == 3 and len(val) >= 2:
            parsed = str(struct.unpack("!H", val[:2])[0]) + "s"
        elif tlv_type in (4, 5, 6):
            parsed = val.decode("utf-8", errors="replace")[:80]
        elif tlv_type == 1 and len(val) >= 2:
            subtype = val[0]
            if subtype == 4 and len(val) >= 7:
                parsed = _mac(val[1:7])
            else:
                parsed = val[1:17].hex()
        elif tlv_type == 2 and len(val) >= 2:
            parsed = val[1:].decode("utf-8", errors="replace")[:40] if val[0] == 5 else val[1:13].hex()
        else:
            parsed = val[:24].hex()
        tlvs.append({"type": name, "value": parsed})
        if tlv_type == 5:
            fields["system_name"] = parsed
        if tlv_type == 3:
            fields["ttl"] = parsed
    fields["tlvs"] = tlvs
    summary = fields.get("system_name") or (tlvs[0]["value"] if tlvs else f"len={len(data)}")
    frame.layers.append(Layer("LLDP", f"{summary}", fields))


def _ospf(frame: Frame, data: bytes) -> None:
    if len(data) < 24:
        frame.layers.append(Layer("OSPF", "truncated", {"hex": data[:16].hex()}))
        return
    version, ptype, packet_len = data[0], data[1], struct.unpack("!H", data[2:4])[0]
    router_id = _ip4(data[4:8])
    area_id = _ip4(data[8:12])
    type_s = {1: "Hello", 2: "DB Description", 3: "LSR", 4: "LSU", 5: "LSAck"}.get(ptype, str(ptype))
    frame.layers.append(Layer("OSPF", f"v{version} {type_s} router={router_id} area={area_id}", {
        "version": version, "type": type_s, "length": packet_len,
        "router_id": router_id, "area_id": area_id,
    }))


def _bgp(frame: Frame, data: bytes) -> bool:
    # Marker 16x 0xff, length(2), type(1)
    if len(data) < 19:
        return False
    if data[0:16] != b"\xff" * 16:
        # might be partial stream
        if data[0] == 0xFF and len(data) >= 19:
            pass
        else:
            return False
    # find marker
    if data[0:16] == b"\xff" * 16:
        length = struct.unpack("!H", data[16:18])[0]
        msg_type = data[18]
    else:
        return False
    type_s = {1: "OPEN", 2: "UPDATE", 3: "NOTIFICATION", 4: "KEEPALIVE"}.get(msg_type, str(msg_type))
    fields: Dict[str, Any] = {"type": type_s, "length": length}
    if msg_type == 1 and len(data) >= 29:
        version = data[19]
        asn = struct.unpack("!H", data[20:22])[0]
        hold = struct.unpack("!H", data[22:24])[0]
        bgp_id = _ip4(data[24:28])
        fields.update({"version": version, "asn": asn, "hold_time": hold, "bgp_identifier": bgp_id})
    frame.layers.append(Layer("BGP", f"{type_s}" + (f" ASN={fields.get('asn')}" if "asn" in fields else ""), fields))
    return True


def _quic(frame: Frame, data: bytes) -> bool:
    # long/short header only, no crypto
    if len(data) < 5:
        return False
    first = data[0]
    # Long header: header form bit = 1
    if first & 0x80:
        # version next 4 bytes after 1-byte header in long form: fixed bit etc.
        if len(data) < 6:
            return False
        version = struct.unpack("!I", data[1:5])[0]
        # packet type in long header
        ptype = (first & 0x30) >> 4
        type_s = {0: "Initial", 1: "0-RTT", 2: "Handshake", 3: "Retry"}.get(ptype, str(ptype))
        ver_s = f"0x{version:08x}"
        if version == 1:
            ver_s = "v1"
        elif version == 0:
            ver_s = "version-negotiation"
        frame.layers.append(Layer("QUIC", f"long {type_s} {ver_s}", {
            "header": "long", "packet_type": type_s, "version": ver_s,
        }))
        return True
    # Short header: header form = 0, often still QUIC on UDP/443
    # Heuristic: fixed bit (0x40) set per RFC9000
    if first & 0x40:
        frame.layers.append(Layer("QUIC", "short header", {"header": "short"}))
        return True
    return False



def _stp(frame: Frame, data: bytes) -> None:
    # BPDU after LLC: protocol id(2) version(1) type(1) flags(1) root bridge(8) ...
    if len(data) < 4:
        frame.layers.append(Layer("STP", "truncated", {}))
        return
    proto_id = struct.unpack("!H", data[0:2])[0] if len(data) >= 2 else 0
    version = data[2] if len(data) > 2 else 0
    btype = data[3] if len(data) > 3 else 0
    type_s = {0: "Config", 2: "RSTP", 3: "MST"}.get(btype, str(btype))
    fields = {"protocol_id": proto_id, "version": version, "bpdu_type": type_s}
    if len(data) >= 35:
        root = data[5:13]
        fields["root_bridge"] = root.hex()
        fields["root_path_cost"] = struct.unpack("!I", data[13:17])[0]
    frame.layers.append(Layer("STP", f"{type_s} v{version}", fields))


def _cdp(frame: Frame, data: bytes) -> None:
    # after SNAP, version(1) ttl(1) checksum(2) then TLVs
    if len(data) < 4:
        frame.layers.append(Layer("CDP", "truncated", {}))
        return
    version, ttl = data[0], data[1]
    fields = {"version": version, "ttl": ttl}
    i = 4
    device = ""
    while i + 4 <= len(data) and len(fields) < 15:
        tlv_t, tlv_l = struct.unpack("!HH", data[i:i+4])
        i += 4
        val = data[i:i+max(0, tlv_l-4)]
        i += max(0, tlv_l-4)
        if tlv_t == 0x0001:
            device = val.decode("utf-8", errors="replace")[:60]
            fields["device_id"] = device
        elif tlv_t == 0x0003:
            fields["port_id"] = val.decode("utf-8", errors="replace")[:40]
        elif tlv_t == 0x0005:
            fields["version"] = val.decode("utf-8", errors="replace")[:40]
        elif tlv_t == 0x0006:
            fields["platform"] = val.decode("utf-8", errors="replace")[:40]
    frame.layers.append(Layer("CDP", device or f"v{version} ttl={ttl}", fields))


def _gre(frame: Frame, data: bytes) -> None:
    if len(data) < 4:
        frame.layers.append(Layer("GRE", "truncated", {}))
        return
    flags_ver = struct.unpack("!H", data[0:2])[0]
    proto = struct.unpack("!H", data[2:4])[0]
    proto_s = {0x0800: "IPv4", 0x86DD: "IPv6", 0x8847: "MPLS"}.get(proto, f"0x{proto:04x}")
    frame.layers.append(Layer("GRE", f"payload={proto_s}", {
        "flags": f"0x{flags_ver:04x}", "protocol": proto_s,
    }))
    # recurse into inner IP if present
    if proto == 0x0800 and len(data) > 4:
        _ipv4(frame, data[4:])
    elif proto == 0x86DD and len(data) > 4:
        _ipv6(frame, data[4:])


def _esp(frame: Frame, data: bytes) -> None:
    if len(data) < 8:
        frame.layers.append(Layer("ESP", "truncated", {}))
        return
    spi = struct.unpack("!I", data[0:4])[0]
    seq = struct.unpack("!I", data[4:8])[0]
    frame.layers.append(Layer("ESP", f"SPI=0x{spi:08x} seq={seq}", {
        "spi": f"0x{spi:08x}", "sequence": seq, "encrypted_payload": len(data) - 8,
    }))


def _ah(frame: Frame, data: bytes) -> None:
    if len(data) < 12:
        frame.layers.append(Layer("AH", "truncated", {}))
        return
    nxt, payload_len, _rsv = data[0], data[1], struct.unpack("!H", data[2:4])[0]
    spi = struct.unpack("!I", data[4:8])[0]
    seq = struct.unpack("!I", data[8:12])[0]
    frame.layers.append(Layer("AH", f"SPI=0x{spi:08x} next={nxt}", {
        "next_header": nxt, "payload_len": payload_len, "spi": f"0x{spi:08x}", "sequence": seq,
    }))


def _sip(frame: Frame, data: bytes) -> None:
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        frame.layers.append(Layer("SIP", f"len={len(data)}", {"hex": data[:32].hex()}))
        return
    first = text.split("\r\n")[0][:120] if text else ""
    fields = {"start_line": first}
    for line in text.split("\r\n")[1:12]:
        if ":" in line:
            k, _, v = line.partition(":")
            kl = k.strip().lower()
            if kl in ("from", "to", "call-id", "cseq", "via", "user-agent", "content-type"):
                fields[kl] = v.strip()[:80]
    frame.layers.append(Layer("SIP", first or f"len={len(data)}", fields))


def read_pcap(path: str, max_frames: int = 500) -> List[Frame]:
    try:
        from app.services.pcap.scapy_backend import read_pcap_scapy
        frames = read_pcap_scapy(path, max_frames)
        if frames is not None:
            return frames
    except Exception:
        pass
    raw = Path(path).read_bytes()
    if len(raw) < 24:
        return []
    magic = raw[0:4]
    if magic not in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4"):
        return []
    endian = "<" if magic == b"\xd4\xc3\xb2\xa1" else ">"
    off = 24
    frames: List[Frame] = []
    idx = 0
    while off + 16 <= len(raw) and idx < max_frames:
        _ts, _tu, incl_len, _orig = struct.unpack(endian + "IIII", raw[off:off + 16])
        off += 16
        pkt = raw[off:off + incl_len]
        off += incl_len
        frames.append(dissect_frame(pkt, idx))
        idx += 1
    return frames


def supported_protocols() -> List[str]:
    return list(SUPPORTED)
