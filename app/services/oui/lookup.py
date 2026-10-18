"""MAC OUI vendor lookup – offline prefix table (real prefixes only; unknown = empty)."""

from __future__ import annotations

# Prefixes: first 3 octets, uppercase hex without separators.
# unknown OUI → empty
_OUI = {
    # Virtualization
    "000C29": "VMware", "005056": "VMware", "000569": "VMware",
    "00155D": "Microsoft Hyper-V", "001C42": "Parallels",
    "080027": "VirtualBox", "0A0027": "VirtualBox",
    "525400": "QEMU/KVM",
    # Intel
    "001B21": "Intel", "3C970E": "Intel", "F8F21E": "Intel",
    "A0A8CD": "Intel", "4C3488": "Intel", "001E67": "Intel",
    "D8CB8A": "Intel", "B80305": "Intel",
    # Realtek / NIC
    "00E04C": "Realtek", "52EA6A": "Realtek", "D8BBC1": "Realtek",
    # Apple
    "F0D1A9": "Apple", "ACBC32": "Apple", "A4C361": "Apple",
    "F4F15A": "Apple", "3C0754": "Apple", "88C663": "Apple",
    "A88E24": "Apple", "001451": "Apple",
    # Samsung
    "3C5A37": "Samsung", "001632": "Samsung", "5C0A5B": "Samsung",
    # Cisco / networking
    "FCFBFB": "Cisco", "00D0B7": "Cisco", "001A2F": "Cisco",
    "001B0D": "Cisco", "002265": "Cisco", "58971E": "Cisco",
    "001A1E": "Aruba/HPE", "24DEC6": "Aruba/HPE",
    # TP-Link / Netgear / D-Link / ASUS
    "A0F3C1": "TP-Link", "50C7BF": "TP-Link", "14CC20": "TP-Link",
    "C0E862": "TP-Link", "98DAC4": "TP-Link",
    "B8AEED": "Netgear", "E4F4C6": "Netgear", "A040A0": "Netgear",
    "C0A0BB": "D-Link", "001B11": "D-Link", "001E58": "D-Link",
    "2C4D54": "ASUS", "04D4C4": "ASUS", "2C56DC": "ASUS",
    "AC9E17": "ASUS",
    # Xiaomi / Huawei / ZTE
    "64B473": "Xiaomi", "28E31F": "Xiaomi", "F0B429": "Xiaomi",
    "001E10": "Huawei", "00E0FC": "Huawei", "04F938": "Huawei",
    "0019E0": "ZTE", "001D0F": "ZTE",
    # Google / Raspberry
    "F4F5E8": "Google", "001A11": "Google", "3C5AB4": "Google",
    "B827EB": "Raspberry Pi", "DCA632": "Raspberry Pi", "E45F01": "Raspberry Pi",
    "28CD4C": "Raspberry Pi",
    # Microsoft / Dell / HP / Lenovo
    "00155D": "Microsoft", "7C1E52": "Microsoft",
    "00188B": "Dell", "B8AC6F": "Dell", "F8BC12": "Dell",
    "001A4B": "HP", "3C4A92": "HP", "B4B52F": "HP",
    "001A6B": "Lenovo", "00E0D0": "Lenovo",
    # MikroTik / Ubiquiti
    "4C5E0C": "MikroTik", "64850A": "MikroTik", "E4D3F1": "MikroTik",
    "24A43C": "Ubiquiti", "FCECDA": "Ubiquiti", "B4FBE4": "Ubiquiti",
    # Epson / Canon printers
    "001BA9": "Brother", "00C026": "Canon", "000085": "Canon",
    "001B2A": "Epson",
}


class OuiLookup:
    def lookup(self, mac: str) -> str:
        if not mac:
            return ""
        cleaned = (
            mac.upper()
            .replace(":", "")
            .replace("-", "")
            .replace(".", "")
            .replace(" ", "")
        )
        if len(cleaned) < 6:
            return ""
        return _OUI.get(cleaned[:6], "")

    def known_count(self) -> int:
        return len(_OUI)
