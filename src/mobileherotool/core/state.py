"""Thread-safe application state management."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock
from typing import Any

from mobileherotool.domain.statuses import AppLifecycleState


@dataclass(frozen=True)
class AppStateSnapshot:
    """Immutable snapshot of current application state."""

    lifecycle_state: AppLifecycleState
    connected_devices: int
    last_error: str | None


StateObserver = Callable[[AppStateSnapshot], None]


class AppStateManager:
    """Manages application lifecycle state and notifies registered observers."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._lifecycle_state = AppLifecycleState.UNINITIALIZED
        self._connected_devices = 0
        self._last_error: str | None = None
        self._observers: list[StateObserver] = []

    @property
    def lifecycle_state(self) -> AppLifecycleState:
        with self._lock:
            return self._lifecycle_state

    @property
    def connected_devices(self) -> int:
        with self._lock:
            return self._connected_devices

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    def snapshot(self) -> AppStateSnapshot:
        """Return an immutable snapshot of the current state."""
        with self._lock:
            return AppStateSnapshot(
                lifecycle_state=self._lifecycle_state,
                connected_devices=self._connected_devices,
                last_error=self._last_error,
            )

    def transition_to(
        self,
        new_state: AppLifecycleState,
        *,
        error: str | None = None,
    ) -> AppStateSnapshot:
        """Transition lifecycle state and notify observers."""
        with self._lock:
            self._lifecycle_state = new_state
            if error is not None:
                self._last_error = error
            elif new_state != AppLifecycleState.ERROR:
                self._last_error = None
            snap = self.snapshot()
            observers = list(self._observers)

        for observer in observers:
            observer(snap)
        return snap

    def set_connected_devices(self, count: int) -> AppStateSnapshot:
        """Update the count of connected devices (0 when no phone is attached)."""
        if count < 0:
            raise ValueError("connected_devices cannot be negative.")
        with self._lock:
            self._connected_devices = count
            snap = self.snapshot()
            observers = list(self._observers)

        for observer in observers:
            observer(snap)
        return snap

    def subscribe(self, observer: StateObserver) -> None:
        """Subscribe a callback to state changes."""
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def unsubscribe(self, observer: StateObserver) -> None:
        """Unsubscribe a previously registered callback."""
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def to_dict(self) -> dict[str, Any]:
        """Serialize current state for diagnostics/UI."""
        snap = self.snapshot()
        return {
            "lifecycle_state": snap.lifecycle_state.value,
            "connected_devices": snap.connected_devices,
            "last_error": snap.last_error,
        }
