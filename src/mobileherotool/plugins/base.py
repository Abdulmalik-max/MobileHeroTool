"""Base class for MobileHeroTool manufacturer plugins."""

from __future__ import annotations

from mobileherotool.domain.models import (
    CompatibilityResult,
    DeviceIdentity,
    DiagnosticResult,
    PluginDescriptor,
)
from mobileherotool.domain.statuses import (
    CompatibilityStatus,
    DiagnosticOutcome,
    FeatureStatus,
    OperationRiskLevel,
)


class BaseManufacturerPlugin:
    """Shared base implementation for manufacturer plugins."""

    def __init__(
        self,
        descriptor: PluginDescriptor,
        *,
        matched_manufacturers: frozenset[str] = frozenset(),
        matched_chipsets: frozenset[str] = frozenset(),
    ) -> None:
        self._descriptor = descriptor
        self._matched_manufacturers = {m.lower() for m in matched_manufacturers}
        self._matched_chipsets = {c.lower() for c in matched_chipsets}

    @property
    def descriptor(self) -> PluginDescriptor:
        return self._descriptor

    def supports_device(self, device: DeviceIdentity) -> bool:
        """Return True if device manufacturer or chipset matches this plugin."""
        mfr = (device.manufacturer or "").strip().lower()
        brand = (device.brand or "").strip().lower()
        chip = (device.chipset or "").strip().lower()
        if mfr and mfr in self._matched_manufacturers:
            return True
        if brand and brand in self._matched_manufacturers:
            return True
        if chip and any(token in chip for token in self._matched_chipsets):
            return True
        return False

    def check_operation_compatibility(
        self,
        device: DeviceIdentity,
        operation_id: str,
    ) -> CompatibilityResult:
        """Evaluate plugin-level compatibility without inventing proprietary support."""
        if not self.supports_device(device):
            return CompatibilityResult(
                status=CompatibilityStatus.UNKNOWN,
                operation_id=operation_id,
                reasons=[f"Device '{device.model}' is outside plugin '{self._descriptor.plugin_id}'."],
            )
        if self._descriptor.status == FeatureStatus.NOT_AVAILABLE:
            return CompatibilityResult(
                status=CompatibilityStatus.UNKNOWN,
                operation_id=operation_id,
                reasons=[
                    f"Plugin '{self._descriptor.name}' proprietary operations require "
                    "documented, authorized, and tested interfaces."
                ],
                required_risk_level=OperationRiskLevel.READ_ONLY,
            )
        if operation_id in self._descriptor.diagnostic_operations:
            return CompatibilityResult(
                status=CompatibilityStatus.COMPATIBLE,
                operation_id=operation_id,
                reasons=list(self._descriptor.compatibility_evidence)
                or [f"Supported by {self._descriptor.name} ({self._descriptor.validation_status})."],
                required_risk_level=OperationRiskLevel.READ_ONLY,
            )
        return CompatibilityResult(
            status=CompatibilityStatus.UNKNOWN,
            operation_id=operation_id,
            reasons=[
                f"Operation '{operation_id}' is not declared by '{self._descriptor.plugin_id}'."
            ],
        )

    def run_oem_diagnostics(self, device: DeviceIdentity) -> list[DiagnosticResult]:
        """Return honest diagnostic status (never fakes proprietary hardware success)."""
        if self._descriptor.status == FeatureStatus.NOT_AVAILABLE:
            return [
                DiagnosticResult(
                    check_name=f"{self._descriptor.plugin_id}.oem_diagnostics",
                    outcome=DiagnosticOutcome.NOT_APPLICABLE,
                    summary=(
                        f"{self._descriptor.name} proprietary diagnostics are not available "
                        "without documented, authorized interfaces."
                    ),
                    evidence={"validation_status": self._descriptor.validation_status},
                )
            ]
        return [
            DiagnosticResult(
                check_name=f"{self._descriptor.plugin_id}.identity_check",
                outcome=DiagnosticOutcome.VERIFIED,
                summary=f"Matched device {device.manufacturer} {device.model}.",
                evidence={
                    "plugin": self._descriptor.plugin_id,
                    "validation_status": self._descriptor.validation_status,
                },
            )
        ]
