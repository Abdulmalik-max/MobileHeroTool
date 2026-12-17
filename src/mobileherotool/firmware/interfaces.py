"""Firmware and partition inspection layer interfaces."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import DeviceIdentity, FirmwareSummary


@runtime_checkable
class FirmwareInspector(Protocol):
    """Inspects local firmware packages and connected device partition tables."""

    def inspect_package(self, package_path: Path) -> FirmwareSummary:
        """Validate path and inspect a firmware archive without modifying it."""
        ...

    def inspect_device_partitions(self, device: DeviceIdentity) -> FirmwareSummary:
        """Read partition layout from an accessible device."""
        ...
