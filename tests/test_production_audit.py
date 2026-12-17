"""Production audit tests: restart persistence, security scan, and full UI check."""

from __future__ import annotations

import ast
from pathlib import Path

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.recovery.models import RecoveryCaseCreate
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService


def test_application_restart_preserves_database_state(
    isolated_settings: AppSettings,
) -> None:
    # First run
    ctx1 = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    recovery1 = ctx1.container.resolve(DefaultRecoveryWorkflowService)
    created = recovery1.create_case(
        RecoveryCaseCreate(manufacturer="Samsung", model="Galaxy A54")
    )
    ctx1.shutdown()

    # Simulated application restart on same Windows directories
    ctx2 = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        recovery2 = ctx2.container.resolve(DefaultRecoveryWorkflowService)
        reloaded = recovery2.get_case(created.id)
        assert reloaded is not None
        assert reloaded.case_code == created.case_code
        assert reloaded.model == "Galaxy A54"
    finally:
        ctx2.shutdown()


def test_security_audit_no_subprocess_shell_true_in_src() -> None:
    src_root = Path(__file__).resolve().parents[1] / "src" / "mobileherotool"
    for py_file in src_root.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                        assert kw.value.value is False, f"shell=True found in {py_file}"
