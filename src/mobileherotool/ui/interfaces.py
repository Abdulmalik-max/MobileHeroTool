"""Presentation layer interfaces (PySide6 views and background worker contracts)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from mobileherotool.domain.models import DeviceIdentity, OperationResult


@runtime_checkable
class MainView(Protocol):
    """Contract for the primary desktop window."""

    def show_status_message(self, message: str) -> None:
        """Display a status message in the status bar."""
        ...

    def update_connected_devices(self, devices: list[DeviceIdentity]) -> None:
        """Refresh the UI list of connected devices."""
        ...


@runtime_checkable
class WorkerRunner(Protocol):
    """Contract for executing long-running operations off the Qt UI thread."""

    def submit(
        self,
        task_name: str,
        fn: Callable[[], OperationResult],
        *,
        on_success: Callable[[OperationResult], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> Any:
        """Schedule a callable on a background worker thread."""
        ...
