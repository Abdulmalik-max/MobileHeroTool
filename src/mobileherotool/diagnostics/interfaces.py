"""Android and network diagnostics layer interfaces."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import DeviceIdentity, DiagnosticResult


@runtime_checkable
class AndroidDiagnosticsService(Protocol):
    """Runs read-only Android hardware, battery, storage, and OS checks."""

    def run_health_checks(self, device: DeviceIdentity) -> list[DiagnosticResult]:
        """Execute authorized Android diagnostic checks."""
        ...


@runtime_checkable
class NetworkDiagnosticsService(Protocol):
    """Runs read-only network, Wi-Fi, and connectivity diagnostics."""

    def run_network_checks(self, device: DeviceIdentity) -> list[DiagnosticResult]:
        """Execute connectivity and network diagnostic checks."""
        ...
