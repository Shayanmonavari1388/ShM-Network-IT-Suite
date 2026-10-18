"""Simple Dependency Injection container."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Type, TypeVar

T = TypeVar("T")


class Container:
    """
    Lightweight service locator / DI container.
    Supports singleton and factory registrations.
    """

    def __init__(self) -> None:
        self._singletons: Dict[Type, Any] = {}
        self._factories: Dict[Type, Callable[[], Any]] = {}
        self._instances: Dict[Type, Any] = {}

    def register_singleton(self, interface: Type[T], instance: T) -> None:
        self._singletons[interface] = instance
        self._instances[interface] = instance

    def register_factory(self, interface: Type[T], factory: Callable[[], T]) -> None:
        self._factories[interface] = factory

    def resolve(self, interface: Type[T]) -> T:
        if interface in self._instances:
            return self._instances[interface]  # type: ignore

        if interface in self._singletons:
            return self._singletons[interface]  # type: ignore

        if interface in self._factories:
            instance = self._factories[interface]()
            self._instances[interface] = instance
            return instance  # type: ignore

        raise KeyError(f"No registration for {interface}")

    def has(self, interface: Type) -> bool:
        return (
            interface in self._instances
            or interface in self._singletons
            or interface in self._factories
        )


_container: Optional[Container] = None


def get_container() -> Container:
    global _container
    if _container is None:
        _container = Container()
    return _container
