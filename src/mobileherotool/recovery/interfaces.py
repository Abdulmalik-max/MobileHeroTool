"""Recovery workflows layer interfaces (Used Device Recovery Center & FRP)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import (
    DeviceIdentity,
    DiagnosticResult,
    RecoveryCase,
)
from mobileherotool.domain.statuses import LockType, RecoveryCaseStatus


@runtime_checkable
class FRPDiagnosticEngine(Protocol):
    """Evidence-based FRP and lock classification engine (no bypass exploits)."""

    def classify_lock(self, device: DeviceIdentity) -> LockType:
        """Classify active lock type from verified diagnostic evidence."""
        ...

    def diagnose_frp_state(self, device: DeviceIdentity) -> DiagnosticResult:
        """Return verified FRP diagnostic state, or UNKNOWN if inaccessible."""
        ...


@runtime_checkable
class RecoveryWorkflowService(Protocol):
    """Manages authorized Used Device Recovery Center cases and guidance."""

    def create_case(self, device: DeviceIdentity, *, notes: str = "") -> RecoveryCase:
        """Open a new recovery case for an identified device."""
        ...

    def record_ownership_verification(
        self,
        case_id: str,
        *,
        verified: bool,
        evidence_summary: str,
    ) -> RecoveryCase:
        """Record ownership verification outcome for a recovery case."""
        ...

    def transition_case(
        self,
        case_id: str,
        new_status: RecoveryCaseStatus,
        *,
        notes: str = "",
    ) -> RecoveryCase:
        """Advance a recovery case through its authorized lifecycle."""
        ...

    def get_recovery_guidance(self, device: DeviceIdentity, lock_type: LockType) -> list[str]:
        """Return authorized Google, previous-owner, OEM, or enterprise recovery steps."""
        ...
