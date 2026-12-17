"""Security layer interfaces (validation, allowlists, masking, confirmation, audit)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from mobileherotool.domain.models import OperationRequest
from mobileherotool.domain.statuses import DiagnosticOutcome


@runtime_checkable
class SecurityPolicyService(Protocol):
    """Enforces security boundaries across paths, subprocesses, and operations."""

    def validate_safe_path(self, target_path: Path, *, allowed_root: Path | None = None) -> Path:
        """Resolve and validate a file path, rejecting traversal or protected system paths."""
        ...

    def validate_command_args(self, executable: str, args: Sequence[str]) -> list[str]:
        """Verify executable and arguments against an explicit allowlist (never shell=True)."""
        ...

    def require_operation_confirmation(self, request: OperationRequest) -> None:
        """Raise an error if a destructive operation lacks explicit user confirmation."""
        ...

    def mask_identifier(self, value: str) -> str:
        """Mask sensitive identifiers (IMEI, serial, tokens) for logs and UI."""
        ...


@runtime_checkable
class AuditLogger(Protocol):
    """Records immutable security and diagnostic audit events."""

    def log_event(
        self,
        *,
        event_type: str,
        actor: str,
        target: str | None,
        outcome: DiagnosticOutcome,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Persist an audit log entry."""
        ...
