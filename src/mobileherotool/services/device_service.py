"""Default application DeviceService coordinating discovery and identification."""

from __future__ import annotations

from collections.abc import Sequence

from mobileherotool.adapters.interfaces import (
    DeviceDiscoveryAdapter,
    DeviceTransportAdapter,
)
from mobileherotool.core.state import AppStateManager
from mobileherotool.domain.models import (
    CompatibilityResult,
    DeviceEndpoint,
    DeviceIdentity,
)
from mobileherotool.domain.statuses import CompatibilityStatus, ConnectionTransport
from mobileherotool.plugins.interfaces import PluginRegistry


class DefaultDeviceService:
    """Coordinates registered discovery/transport adapters and plugin compatibility."""

    def __init__(
        self,
        state_manager: AppStateManager,
        *,
        discovery_adapters: Sequence[DeviceDiscoveryAdapter] = (),
        transport_adapters: Sequence[DeviceTransportAdapter] = (),
        plugin_registry: PluginRegistry | None = None,
    ) -> None:
        self._state_manager = state_manager
        self._discovery_adapters = list(discovery_adapters)
        self._transport_map: dict[ConnectionTransport, DeviceTransportAdapter] = {
            adapter.transport: adapter for adapter in transport_adapters
        }
        self._plugin_registry = plugin_registry

    def discover_endpoints(self) -> list[DeviceEndpoint]:
        """Scan all registered discovery adapters and update connected device count."""
        endpoints: list[DeviceEndpoint] = []
        for adapter in self._discovery_adapters:
            try:
                endpoints.extend(adapter.scan())
            except Exception:
                # Never let a single adapter or mid-scan disconnection crash discovery
                continue
        self._state_manager.set_connected_devices(len(endpoints))
        return endpoints

    def identify_device(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        """Identify an endpoint via its transport adapter or return Unknown identity."""
        adapter = self._transport_map.get(endpoint.transport)
        if adapter is None:
            return DeviceIdentity(
                device_id=endpoint.endpoint_id,
                transport=endpoint.transport,
                mode=endpoint.mode,
            )
        return adapter.identify(endpoint)

    def check_compatibility(
        self,
        device: DeviceIdentity,
        operation_id: str,
    ) -> CompatibilityResult:
        """Check compatibility using PluginRegistry if available."""
        if self._plugin_registry is not None:
            plugin = self._plugin_registry.resolve_for_device(device)
            if plugin is not None:
                return plugin.check_operation_compatibility(device, operation_id)
        return CompatibilityResult(
            status=CompatibilityStatus.UNKNOWN,
            operation_id=operation_id,
            reasons=["No matching manufacturer plugin loaded for this device."],
        )
