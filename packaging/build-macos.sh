#!/usr/bin/env bash
# macOS .app zip (unsigned: first run right-click > Open).
# Release build only: optimize=2 strips docstrings/asserts, bytecode only.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv-macos
.venv-macos/bin/python -m pip install --upgrade pip --no-cache-dir pyinstaller Pillow -r requirements-minimal.txt
PYTHONOPTIMIZE=2 .venv-macos/bin/python -m PyInstaller --noconfirm --optimize 2 --windowed \
  --name "ShM-Network-IT-Suite" --icon resources/icons/app.png \
  --add-data "config.json:." --add-data "plugins:plugins" --add-data "resources:resources" main.py
APP="dist/ShM-Network-IT-Suite.app"
test -d "$APP"
cat > dist/README-macos.txt <<'EOF'
Sh.M Network & IT Suite — macOS (unsigned)
First run: right-click the app > Open. Publisher: Shayan Monavari (Sh.M)
https://shm.shayanmonavari.ir
EOF
ditto -c -k --keepParent "$APP" dist/ShM-Network-IT-Suite-macos.zip
echo "Done: dist/ShM-Network-IT-Suite-macos.zip"
