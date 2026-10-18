# Build guide

## Development run

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## PyInstaller

```bash
pip install "pyinstaller>=6.0.0"
pyinstaller --noconfirm --clean packaging/shm.spec
```

Requires Windows for a full GUI smoke-test of the produced EXE.

## Inno Setup

1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php).  
2. Ensure `dist/ShM_Network_IT_Suite.exe` exists.  
3. Compile `packaging/setup.iss` (GUI or `ISCC packaging/setup.iss`).  

Installer artifacts land in `installer_out/`.
