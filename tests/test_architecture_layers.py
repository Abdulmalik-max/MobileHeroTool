"""Architecture, dependency boundary, and layer interface tests."""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

from mobileherotool.domain import (
    DeviceEndpoint,
    DeviceIdentity,
    DiagnosticOutcome,
    FeatureStatus,
    LockType,
    OperationRequest,
    OperationRiskLevel,
    RecoveryCase,
    RecoveryCaseStatus,
)
from mobileherotool.domain.statuses import ConnectionTransport

LAYER_INTERFACE_MODULES = [
    "mobileherotool.ui.interfaces",
    "mobileherotool.services.interfaces",
    "mobileherotool.domain.models",
    "mobileherotool.repositories.interfaces",
    "mobileherotool.adapters.interfaces",
    "mobileherotool.plugins.interfaces",
    "mobileherotool.recovery.interfaces",
    "mobileherotool.diagnostics.interfaces",
    "mobileherotool.backup.interfaces",
    "mobileherotool.firmware.interfaces",
    "mobileherotool.security.interfaces",
    "mobileherotool.reporting.interfaces",
    "mobileherotool.licensing.interfaces",
    "mobileherotool.updates.interfaces",
]


@pytest.mark.parametrize("module_name", LAYER_INTERFACE_MODULES)
def test_all_14_layer_modules_import_without_circular_errors(module_name: str) -> None:
    mod = importlib.import_module(module_name)
    assert mod is not None


def test_domain_layer_has_no_internal_dependencies_outside_domain() -> None:
    domain_dir = Path(__file__).resolve().parents[1] / "src" / "mobileherotool" / "domain"
    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not (
                        alias.name.startswith("mobileherotool.")
                        and not alias.name.startswith("mobileherotool.domain")
                    ), f"{py_file.name} must not import {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not (
                    node.module.startswith("mobileherotool.")
                    and not node.module.startswith("mobileherotool.domain")
                ), f"{py_file.name} must not import from {node.module}"


def test_domain_models_defaults_and_safety() -> None:
    ep = DeviceEndpoint(
        endpoint_id="usb-1",
        transport=ConnectionTransport.USB,
        serial_or_port="0001",
    )
    assert ep.transport == ConnectionTransport.USB

    ident = DeviceIdentity(device_id="dev-1")
    assert ident.manufacturer == "Unknown"

    case = RecoveryCase(case_id="case-1", device_id="dev-1")
    assert case.lock_type == LockType.UNKNOWN
    assert case.status == RecoveryCaseStatus.OPEN
    assert case.ownership_verified is False

    req = OperationRequest(operation_id="diag.info", device_id="dev-1")
    assert req.risk_level == OperationRiskLevel.READ_ONLY
    assert req.user_confirmed is False
    assert DiagnosticOutcome.UNKNOWN.value == "UNKNOWN"
    assert FeatureStatus.NOT_AVAILABLE.value == "NOT_AVAILABLE"
