"""Device communication layer interfaces (ADB, Fastboot, USB, Serial)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import DeviceEndpoint, DeviceIdentity
from mobileherotool.domain.statuses import ConnectionTransport


@runtime_checkable
class DeviceDiscoveryAdapter(Protocol):
    """Discovers connected hardware endpoints for a specific transport."""

    @property
    def transport(self) -> ConnectionTransport:
        """Return the transport handled by this adapter."""
        ...

    def scan(self) -> list[DeviceEndpoint]:
        """Scan for currently attached endpoints without modifying device state."""
        ...


@runtime_checkable
class DeviceTransportAdapter(Protocol):
    """Executes allowlisted, read-only or authorized commands over a transport."""

    @property
    def transport(self) -> ConnectionTransport:
        """Return the transport handled by this adapter."""
        ...

    def identify(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        """Read device identity properties from the endpoint."""
        ...

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        """Execute an allowlisted command without shell=True."""
        ...
