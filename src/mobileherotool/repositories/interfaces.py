"""Database repository layer interfaces."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from mobileherotool.domain.models import RecoveryCase
from mobileherotool.domain.statuses import DiagnosticOutcome, RecoveryCaseStatus


@runtime_checkable
class AppSettingRepository(Protocol):
    """Persistence contract for key-value application settings."""

    def get(self, key: str) -> str | None:
        """Retrieve a setting value by key."""
        ...

    def set(self, key: str, value: str, *, description: str | None = None) -> None:
        """Create or update a setting value."""
        ...


@runtime_checkable
class AuditLogRepository(Protocol):
    """Persistence contract for immutable audit log entries."""

    def record(
        self,
        *,
        event_type: str,
        actor: str,
        target: str | None,
        outcome: DiagnosticOutcome,
        details: dict[str, Any] | None = None,
    ) -> str:
        """Persist an audit log record and return its ID."""
        ...


@runtime_checkable
class RecoveryCaseRepository(Protocol):
    """Persistence contract for Used Device Recovery Center cases."""

    def save(self, case: RecoveryCase) -> None:
        """Create or update a recovery case."""
        ...

    def get_by_id(self, case_id: str) -> RecoveryCase | None:
        """Fetch a recovery case by ID."""
        ...

    def list_by_status(self, status: RecoveryCaseStatus | None = None) -> list[RecoveryCase]:
        """List recovery cases, optionally filtered by status."""
        ...
