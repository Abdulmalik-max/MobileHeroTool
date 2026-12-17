"""Reliable, idempotent application shutdown management."""

from __future__ import annotations

import logging
from collections.abc import Callable
from threading import RLock


class ShutdownManager:
    """Coordinates ordered, idempotent cleanup on application exit."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._lock = RLock()
        self._hooks: list[tuple[str, Callable[[], None]]] = []
        self._has_run = False
        self._logger = logger or logging.getLogger("mobileherotool")

    @property
    def has_run(self) -> bool:
        """Return True if shutdown has already been executed."""
        with self._lock:
            return self._has_run

    def register(self, name: str, callback: Callable[[], None]) -> None:
        """Register a cleanup hook. Hooks execute in LIFO order."""
        with self._lock:
            self._hooks.append((name, callback))

    def shutdown(self) -> list[tuple[str, Exception]]:
        """Execute all registered shutdown hooks once in LIFO order.

        Returns a list of (hook_name, exception) for any hooks that failed.
        """
        with self._lock:
            if self._has_run:
                return []
            self._has_run = True
            hooks_to_run = list(reversed(self._hooks))

        errors: list[tuple[str, Exception]] = []
        for name, callback in hooks_to_run:
            try:
                callback()
            except Exception as exc:
                errors.append((name, exc))
                try:
                    self._logger.error("Shutdown hook '%s' failed: %s", name, exc)
                except Exception:
                    pass
        return errors
