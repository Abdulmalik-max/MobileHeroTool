"""Reporting layer interfaces."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import (
    DeviceIdentity,
    DiagnosticResult,
    RecoveryCase,
)


@runtime_checkable
class ReportGenerator(Protocol):
    """Generates structured diagnostic and recovery case reports."""

    def generate_diagnostic_report(
        self,
        device: DeviceIdentity,
        results: list[DiagnosticResult],
        output_path: Path,
        *,
        language: str = "en",
    ) -> Path:
        """Export an evidence-based diagnostic report to a validated path."""
        ...

    def generate_recovery_case_report(
        self,
        case: RecoveryCase,
        device: DeviceIdentity,
        output_path: Path,
        *,
        language: str = "en",
    ) -> Path:
        """Export a recovery case summary with masked sensitive identifiers."""
        ...
