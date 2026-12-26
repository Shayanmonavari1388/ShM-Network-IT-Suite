#!/usr/bin/env bash
# Universal Linux x86_64: AppImage (preferred) + tar.gz. Build on oldest
# base (CI ubuntu-22.04, glibc 2.35). x86_64 only; ARM needs ARM runner.
# Release build only: PyInstaller optimize=2 strips docstrings/asserts and
# ships bytecode, not readable source. Repo source stays readable.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname -m)" = "x86_64" ] || { echo "x86_64 only" >&2; exit 1; }
if [ "${REUSE_BINARY:-0}" = "1" ] && [ -x dist/ShM-Network-IT-Suite ]; then
  echo "Reusing dist/ShM-Network-IT-Suite"
else
  python3 -m venv .venv-linux
  .venv-linux/bin/python -m pip install --upgrade pip --no-cache-dir pyinstaller -r requirements-minimal.txt
  PYTHONOPTIMIZE=2 .venv-linux/bin/python -m PyInstaller --noconfirm packaging/shm.spec
fi
test -x dist/ShM-Network-IT-Suite
STAGE="dist/ShM-Network-IT-Suite-linux-x86_64"
rm -rf "$STAGE"; mkdir -p "$STAGE"
cp dist/ShM-Network-IT-Suite "$STAGE/shm-network"; chmod +x "$STAGE/shm-network"
cp packaging/shm-network.desktop "$STAGE/"
cp resources/icons/app.png "$STAGE/shm-network.png"
cp README.md LICENSE packaging/LICENSE-FA-EN.txt "$STAGE/"
cat > "$STAGE/install.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail; cd "$(dirname "$0")"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/256x256/apps"
install -m755 shm-network "$HOME/.local/bin/shm-network"
install -m644 shm-network.png "$HOME/.local/share/icons/hicolor/256x256/apps/shm-network.png"
sed "s|^Exec=.*|Exec=$HOME/.local/bin/shm-network|" shm-network.desktop > "$HOME/.local/share/applications/shm-network.desktop"
echo "Installed: shm-network"
EOF
chmod +x "$STAGE/install.sh"
tar -C dist -czf dist/ShM-Network-IT-Suite-linux-x86_64.tar.gz ShM-Network-IT-Suite-linux-x86_64
APPDIR="dist/ShM-Network-IT-Suite.AppDir"; rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp dist/ShM-Network-IT-Suite "$APPDIR/usr/bin/shm-network"; chmod +x "$APPDIR/usr/bin/shm-network"
cp packaging/shm-network.desktop "$APPDIR/usr/share/applications/"
cp packaging/shm-network.desktop "$APPDIR/shm-network.desktop"
cp resources/icons/app.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/shm-network.png"
cp resources/icons/app.png "$APPDIR/shm-network.png"; ln -sf shm-network.png "$APPDIR/.DirIcon"
printf '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/shm-network" "$@"\n' > "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"; chmod -R a+rX "$APPDIR"
TOOL="$(command -v appimagetool || true)"
if [ -z "$TOOL" ]; then
  mkdir -p .cache; TOOL=".cache/appimagetool-x86_64.AppImage"
  [ -x "$TOOL" ] || { curl -L -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage; chmod +x "$TOOL"; }
fi
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" dist/ShM-Network-IT-Suite-x86_64.AppImage
echo "Done: AppImage + tar.gz"
