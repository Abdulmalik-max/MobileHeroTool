"""Manufacturer plugin layer interfaces."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import (
    CompatibilityResult,
    DeviceIdentity,
    DiagnosticResult,
    PluginDescriptor,
)


@runtime_checkable
class ManufacturerPlugin(Protocol):
    """Contract implemented by each independent manufacturer plugin."""

    @property
    def descriptor(self) -> PluginDescriptor:
        """Return plugin metadata and supported models."""
        ...

    def supports_device(self, device: DeviceIdentity) -> bool:
        """Return True if this plugin handles the identified device."""
        ...

    def check_operation_compatibility(
        self,
        device: DeviceIdentity,
        operation_id: str,
    ) -> CompatibilityResult:
        """Evaluate manufacturer-specific compatibility for an operation."""
        ...

    def run_oem_diagnostics(self, device: DeviceIdentity) -> list[DiagnosticResult]:
        """Run authorized, read-only OEM diagnostic checks."""
        ...


@runtime_checkable
class PluginRegistry(Protocol):
    """Discovers, validates, enables/disables, and resolves manufacturer plugins."""

    def load_plugins(self) -> list[PluginDescriptor]:
        """Discover and register available manufacturer plugins."""
        ...

    def enable_plugin(self, plugin_id: str) -> None:
        """Enable a registered plugin by ID."""
        ...

    def disable_plugin(self, plugin_id: str) -> None:
        """Disable a registered plugin by ID."""
        ...

    def is_enabled(self, plugin_id: str) -> bool:
        """Return True if the plugin is currently enabled."""
        ...

    def resolve_for_device(self, device: DeviceIdentity) -> ManufacturerPlugin | None:
        """Return the best matching enabled plugin for a device, or None."""
        ...

    def list_descriptors(self, *, include_disabled: bool = True) -> list[PluginDescriptor]:
        """Return descriptors of loaded plugins."""
        ...
