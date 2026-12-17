"""Application services layer interfaces."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import (
    CompatibilityResult,
    DeviceEndpoint,
    DeviceIdentity,
    OperationRequest,
    OperationResult,
)


@runtime_checkable
class DeviceService(Protocol):
    """Coordinates device discovery, identification, and compatibility checks."""

    def discover_endpoints(self) -> list[DeviceEndpoint]:
        """Scan all enabled transports for connected device endpoints."""
        ...

    def identify_device(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        """Query basic read-only properties to identify a discovered endpoint."""
        ...

    def check_compatibility(
        self,
        device: DeviceIdentity,
        operation_id: str,
    ) -> CompatibilityResult:
        """Validate whether an operation is compatible and safe for the device."""
        ...


@runtime_checkable
class OperationOrchestrator(Protocol):
    """Executes validated, policy-checked operations against a device."""

    def execute(self, request: OperationRequest) -> OperationResult:
        """Validate security policy, compatibility, and execute the operation."""
        ...
