"""Sample plugin for Sh.M Network & IT Suite."""

PLUGIN_ID = "sample_hello"
PLUGIN_NAME = "Hello Sample Plugin"
PLUGIN_VERSION = "1.0.0"


def register(api) -> None:
    """Called by PluginManager when loading. api may be None in early phases."""
    print(f"[plugin] {PLUGIN_NAME} v{PLUGIN_VERSION} registered")


def health() -> dict:
    return {"ok": True, "plugin": PLUGIN_ID}
