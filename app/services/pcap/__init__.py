from .capture import PcapService, CaptureResult

try:
    from .dissector import dissect_frame, read_pcap, supported_protocols
except Exception:  # pragma: no cover
    dissect_frame = None
    read_pcap = None
    supported_protocols = lambda: []

__all__ = [
    "PcapService",
    "CaptureResult",
    "dissect_frame",
    "read_pcap",
    "supported_protocols",
]
