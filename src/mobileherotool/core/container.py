"""Lightweight thread-safe dependency injection container."""

from __future__ import annotations

from collections.abc import Callable
from threading import RLock
from typing import Any, TypeVar

from mobileherotool.core.exceptions import DependencyResolutionError

T = TypeVar("T")


class ServiceContainer:
    """Thread-safe dependency injection container supporting instances and factories."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._instances: dict[type[Any] | str, Any] = {}
        self._factories: dict[type[Any] | str, tuple[Callable[[], Any], bool]] = {}

    def register_instance(self, key: type[T] | str, instance: T) -> None:
        """Register a pre-built singleton instance."""
        with self._lock:
            self._instances[key] = instance

    def register_factory(
        self,
        key: type[T] | str,
        factory: Callable[[], T],
        *,
        singleton: bool = True,
    ) -> None:
        """Register a factory callable for lazy instantiation."""
        with self._lock:
            self._factories[key] = (factory, singleton)
            if key in self._instances:
                del self._instances[key]

    def has(self, key: type[Any] | str) -> bool:
        """Return True if a key is registered as an instance or factory."""
        with self._lock:
            return key in self._instances or key in self._factories

    def resolve(self, key: type[T] | str) -> T:
        """Resolve a registered dependency or raise DependencyResolutionError."""
        with self._lock:
            if key in self._instances:
                return self._instances[key]
            if key in self._factories:
                factory, is_singleton = self._factories[key]
                instance = factory()
                if is_singleton:
                    self._instances[key] = instance
                return instance
            raise DependencyResolutionError(f"Dependency '{key}' is not registered.")

    def clear(self) -> None:
        """Clear all registered instances and factories."""
        with self._lock:
            self._instances.clear()
            self._factories.clear()
