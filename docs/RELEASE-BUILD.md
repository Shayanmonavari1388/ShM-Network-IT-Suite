# Release build notes

Source in this repository stays readable (comments/docstrings kept).
Distributed builds only are hardened/minified:

- PyInstaller ships compiled bytecode, not `.py` source.
- `--optimize 2` / `PYTHONOPTIMIZE=2` strips docstrings and asserts in
  release binaries (Windows Setup, Linux AppImage/tar.gz, macOS zip).
- `strip=True` on Linux/macOS removes symbol tables where supported.

Apply the same release-only rule to Sh.M Control and Sh.M-SubWatch future
releases: never strip/obfuscate the source repo, only release artifacts.
Note: bytecode can still be decompiled with effort; this is deterrence,
not DRM. Keep secrets server-side, never in the client.
