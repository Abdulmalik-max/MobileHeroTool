"""Domain-driven Pydantic models shared across all MobileHeroTool layers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from mobileherotool.domain.statuses import (
    CompatibilityDecision,
    CompatibilityStatus,
    ConnectionTransport,
    DeviceMode,
    DiagnosticOutcome,
    FeatureStatus,
    LockCategory,
    LockType,
    OperationRiskLevel,
    RecoveryCaseStatus,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DeviceEndpoint(BaseModel):
    """Discovered hardware endpoint before full identification."""

    endpoint_id: str
    transport: ConnectionTransport
    serial_or_port: str
    mode: DeviceMode = DeviceMode.UNKNOWN
    usb_vid: str | None = None
    usb_pid: str | None = None
    com_port: str | None = None
    driver_status: str | None = None
    description: str | None = None
    is_simulated: bool = False


class DeviceIdentity(BaseModel):
    """Identified Android device metadata."""

    device_id: str
    manufacturer: str = "Unknown"
    brand: str = "Unknown"
    model: str = "Unknown"
    codename: str | None = None
    android_version: str | None = None
    security_patch: str | None = None
    build_fingerprint: str | None = None
    chipset: str | None = None
    transport: ConnectionTransport = ConnectionTransport.UNKNOWN
    mode: DeviceMode = DeviceMode.UNKNOWN


class CompatibilityResult(BaseModel):
    """Outcome of checking whether an operation is safe for a device."""

    status: CompatibilityStatus = CompatibilityStatus.UNKNOWN
    operation_id: str
    reasons: list[str] = Field(default_factory=list)
    required_risk_level: OperationRiskLevel = OperationRiskLevel.READ_ONLY


class OperationRequirements(BaseModel):
    """Policy requirements for executing a specific operation."""

    operation_id: str
    required_permissions: list[str] = Field(default_factory=list)
    required_dependencies: list[str] = Field(default_factory=list)
    requires_backup: bool = False
    risk_level: OperationRiskLevel = OperationRiskLevel.READ_ONLY


class CompatibilityEvaluationInput(BaseModel):
    """Full input context for the central Compatibility Engine."""

    manufacturer: str | None = None
    exact_model: str | None = None
    variant: str | None = None
    chipset: str | None = None
    android_version: str | None = None
    firmware: str | None = None
    connection_mode: str | None = None
    permissions: list[str] = Field(default_factory=list)
    available_dependencies: list[str] = Field(default_factory=list)
    backup_completed: bool = False
    operation_id: str


class CompatibilityEvaluation(BaseModel):
    """Detailed evaluation output from the central Compatibility Engine."""

    decision: CompatibilityDecision = CompatibilityDecision.UNKNOWN
    operation_id: str
    explanation: str
    evidence: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    checks: dict[str, bool] = Field(default_factory=dict)

    @property
    def is_executable(self) -> bool:
        """Return True only when the decision permits execution."""
        return self.decision in {
            CompatibilityDecision.SUPPORTED,
            CompatibilityDecision.EXPERIMENTAL,
        }


class DiagnosticResult(BaseModel):
    """Evidence-based diagnostic check result."""

    check_name: str
    outcome: DiagnosticOutcome = DiagnosticOutcome.UNKNOWN
    summary: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    checked_at: datetime = Field(default_factory=_utc_now)


class RecoveryCase(BaseModel):
    """Used Device Recovery Center case for authorized FRP/ownership workflows."""

    case_id: str
    device_id: str
    lock_type: LockType = LockType.UNKNOWN
    status: RecoveryCaseStatus = RecoveryCaseStatus.OPEN
    ownership_verified: bool = False
    notes: str = ""
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class OperationRequest(BaseModel):
    """Request to execute a device or diagnostic operation."""

    operation_id: str
    device_id: str
    risk_level: OperationRiskLevel = OperationRiskLevel.READ_ONLY
    user_confirmed: bool = False
    parameters: dict[str, Any] = Field(default_factory=dict)


class OperationResult(BaseModel):
    """Result of executing an operation."""

    operation_id: str
    outcome: DiagnosticOutcome = DiagnosticOutcome.UNKNOWN
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class PluginDescriptor(BaseModel):
    """Metadata describing a manufacturer plugin."""

    plugin_id: str
    name: str = ""
    manufacturer: str
    group: str = "generic"
    version: str
    status: FeatureStatus = FeatureStatus.NOT_AVAILABLE
    supported_models: list[str] = Field(default_factory=list)
    supported_chipsets: list[str] = Field(default_factory=list)
    connection_modes: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    available_capabilities: list[str] = Field(default_factory=list)
    diagnostic_operations: list[str] = Field(default_factory=list)
    backup_capabilities: list[str] = Field(default_factory=list)
    firmware_inspection_capabilities: list[str] = Field(default_factory=list)
    compatibility_evidence: list[str] = Field(default_factory=list)
    validation_status: str = "UNVERIFIED"
    is_mock: bool = False


class BackupManifest(BaseModel):
    """Metadata for an encrypted device backup."""

    backup_id: str
    device_id: str
    archive_path: str
    encrypted: bool = True
    created_at: datetime = Field(default_factory=_utc_now)
    items: list[str] = Field(default_factory=list)


class FirmwareSummary(BaseModel):
    """Read-only firmware and partition inspection summary."""

    source_path: str
    manufacturer: str = "Unknown"
    android_version: str | None = None
    partition_count: int = 0
    partitions: list[str] = Field(default_factory=list)
    outcome: DiagnosticOutcome = DiagnosticOutcome.UNKNOWN


class LicenseStatus(BaseModel):
    """Current application license status."""

    is_valid: bool = False
    tier: str = "community"
    expires_at: datetime | None = None
    status: FeatureStatus = FeatureStatus.NOT_AVAILABLE


class UpdateInfo(BaseModel):
    """Application update check result."""

    current_version: str
    latest_version: str | None = None
    update_available: bool = False
    release_notes: str | None = None
    status: FeatureStatus = FeatureStatus.NOT_AVAILABLE


class LockClassificationInput(BaseModel):
    """Multi-source evidence input for the Lock Classification Engine."""

    device_identity: DeviceIdentity | None = None
    usb_info: dict[str, str] = Field(default_factory=dict)
    android_properties: dict[str, str] = Field(default_factory=dict)
    user_lock_screen_text: str = ""
    setup_wizard_visible: bool = False
    adb_accessible: bool = False
    oem_doc_reference: str = ""


class LockClassificationResult(BaseModel):
    """Evidence-backed output from the Lock Classification Engine."""

    category: LockCategory = LockCategory.UNKNOWN
    evidence: list[str] = Field(default_factory=list)
    evidence_source: str = "insufficient_evidence"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    device_information: dict[str, str] = Field(default_factory=dict)
    observation_timestamp: datetime = Field(default_factory=_utc_now)
    explanation: str
    recommended_official_route: str
