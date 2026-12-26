# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

block_cipher = None

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "config.json"), "."),
        (str(ROOT / "plugins"), "plugins"),
        (str(ROOT / "resources"), "resources"),
    ],
    hiddenimports=[
        "PySide6", "sqlalchemy", "psutil", "dns", "dns.resolver",
        "keyring", "paramiko", "httpx", "cryptography", "scapy",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
    optimize=2,  # release only: strip docstrings/asserts
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ShM-Network-IT-Suite",
    icon=str(ROOT / "resources" / "icons" / ("app.ico" if __import__("sys").platform == "win32" else "app.png")),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
