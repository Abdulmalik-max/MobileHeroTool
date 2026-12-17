"""Mock manufacturer plugins for testing registry isolation and compatibility."""

from __future__ import annotations

from mobileherotool.domain.models import (
    CompatibilityResult,
    DeviceIdentity,
    DiagnosticResult,
    PluginDescriptor,
)
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class MockManufacturerPlugin(BaseManufacturerPlugin):
    """Mock plugin explicitly flagged as is_mock=True for automated tests."""

    def __init__(self, *, manufacturer: str = "MockOEM", plugin_id: str = "mock.oem") -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id=plugin_id,
                name=f"[MOCK] {manufacturer} Plugin",
                manufacturer=manufacturer,
                group="mock",
                version="0.0.1-mock",
                status=FeatureStatus.EXPERIMENTAL,
                supported_models=["MockPhone X1"],
                supported_chipsets=["MockSoC"],
                connection_modes=["ADB"],
                dependencies=[],
                available_capabilities=["mock_diagnostics"],
                diagnostic_operations=["diag.device_info"],
                backup_capabilities=[],
                firmware_inspection_capabilities=[],
                compatibility_evidence=["[MOCK] In-memory test plugin."],
                validation_status="MOCK_TEST",
                is_mock=True,
            ),
            matched_manufacturers=frozenset({manufacturer}),
        )


class FailingMockPlugin:
    """Mock plugin that raises exceptions to test fault isolation in PluginRegistry."""

    def __init__(self, *, fail_on_load: bool = False) -> None:
        if fail_on_load:
            raise RuntimeError("Simulated plugin initialization failure")
        self._descriptor = PluginDescriptor(
            plugin_id="mock.failing",
            name="[MOCK] Failing Plugin",
            manufacturer="BrokenOEM",
            group="mock",
            version="0.0.1-broken",
            status=FeatureStatus.EXPERIMENTAL,
            is_mock=True,
        )

    @property
    def descriptor(self) -> PluginDescriptor:
        return self._descriptor

    def supports_device(self, device: DeviceIdentity) -> bool:
        del device
        raise RuntimeError("Simulated crash inside supports_device")

    def check_operation_compatibility(
        self,
        device: DeviceIdentity,
        operation_id: str,
    ) -> CompatibilityResult:
        del device, operation_id
        raise RuntimeError("Simulated crash inside check_operation_compatibility")

    def run_oem_diagnostics(self, device: DeviceIdentity) -> list[DiagnosticResult]:
        del device
        raise RuntimeError("Simulated crash inside run_oem_diagnostics")
