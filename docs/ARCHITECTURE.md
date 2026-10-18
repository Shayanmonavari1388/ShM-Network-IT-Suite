# Architecture

## Layers

```
UI (PySide6)
  → Application / views
    → Domain services
      → Infrastructure (DB, OS, sockets)
```

Plugins load through a small manager and should talk to public service interfaces, not private UI widgets.

## Key packages

| Package | Role |
|---------|------|
| `app.core` | Config, logging, event bus, task engine, version |
| `app.database` | SQLAlchemy engine/session |
| `app.platform` | Windows/Linux adapters |
| `app.services.*` | Network, DNS, TLS, SSH, discovery, pcap, etc. |
| `app.ui` | Main window, theme, i18n, feature views |
| `app.security` | Credential store, audit log, scope helpers |

## Events

Long-running work publishes progress/completion on the event bus so the dashboard and monitors stay decoupled from individual tools.

## Packaging

- `packaging/shm.spec` — one-file PyInstaller build  
- `packaging/setup.iss` — Inno Setup 6 installer script  
