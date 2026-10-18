"""Secure credential storage – keyring if available, else process-memory fallback."""

from __future__ import annotations

from typing import Dict, Optional

from app.core.logging import get_logger
from app.core.version import APP_ID

logger = get_logger(__name__)

try:
    import keyring
    from keyring.errors import KeyringError
    HAS_KEYRING = True
except Exception:
    keyring = None  # type: ignore
    KeyringError = Exception  # type: ignore
    HAS_KEYRING = False
    logger.warning("keyring not available – using in-memory credential store (session only)")


class CredentialStore:
    """
    Prefer OS keyring. If missing, keep secrets only in process memory
    (cleared when app exits). Never writes secrets to SQLite/config.
    """

    SERVICE = APP_ID
    _memory: Dict[str, str] = {}

    def set_secret(self, name: str, secret: str) -> bool:
        if HAS_KEYRING:
            try:
                keyring.set_password(self.SERVICE, name, secret)
                logger.info("Secret stored for %s (keyring)", name)
                return True
            except Exception as exc:
                logger.error("keyring store failed: %s – using memory", exc)
        self._memory[name] = secret
        logger.info("Secret stored for %s (memory fallback)", name)
        return True

    def get_secret(self, name: str) -> Optional[str]:
        if HAS_KEYRING:
            try:
                val = keyring.get_password(self.SERVICE, name)
                if val is not None:
                    return val
            except Exception as exc:
                logger.error("keyring get failed: %s", exc)
        return self._memory.get(name)

    def delete_secret(self, name: str) -> bool:
        if HAS_KEYRING:
            try:
                keyring.delete_password(self.SERVICE, name)
            except Exception:
                pass
        self._memory.pop(name, None)
        return True
