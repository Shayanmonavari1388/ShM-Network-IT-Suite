"""Core package: application bootstrap, config, events, DI, tasks."""

from .version import __version__, APP_NAME, APP_ORG
from .config import AppConfig, get_config, load_config
from .logging import setup_logging, get_logger
from .events import EventBus, Event, get_event_bus
from .exceptions import AppError, ErrorCode
from .container import Container, get_container

__all__ = [
    "__version__",
    "APP_NAME",
    "APP_ORG",
    "AppConfig",
    "get_config",
    "load_config",
    "setup_logging",
    "get_logger",
    "EventBus",
    "Event",
    "get_event_bus",
    "AppError",
    "ErrorCode",
    "Container",
    "get_container",
]
