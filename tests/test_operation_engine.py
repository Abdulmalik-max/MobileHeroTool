"""Comprehensive tests for the central MobileHeroTool OperationEngine."""

from __future__ import annotations

import time

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.domain.models import CompatibilityEvaluationInput, OperationResult
from mobileherotool.domain.statuses import (
    DiagnosticOutcome,
    OperationExecutionState,
    OperationRiskLevel,
)
from mobileherotool.services.operation_engine import (
    OperationContext,
    OperationDefinition,
    OperationEngine,
    OperationSubmission,
)


def test_operation_engine_all_states_and_risk_levels(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        engine = ctx.container.resolve(OperationEngine)

        # 1. READ_ONLY -> QUEUED -> VALIDATING -> RUNNING -> SUCCEEDED (with progress & masking)
        observed_states: list[OperationExecutionState] = []

        def _read_handler(op_ctx: OperationContext, _params: dict) -> OperationResult:
            rec_during = engine.get_record(op_ctx.execution_id)
            assert rec_during is not None
            observed_states.append(rec_during.state)
            op_ctx.report_progress(50, "Reading IMEI 354809104567891")
            return OperationResult(
                operation_id="diag.read",
                outcome=DiagnosticOutcome.VERIFIED,
                message="Completed for 354809104567891",
            )

        engine.register_operation(
            OperationDefinition(
                operation_id="diag.read",
                name="Read Diagnostics",
                risk_level=OperationRiskLevel.READ_ONLY,
                handler=_read_handler,
                required_permissions=["device_read"],
            )
        )
        queued = engine.enqueue(
            OperationSubmission(
                operation_id="diag.read",
                device_id="adb:354809104567891",
                permissions=["device_read"],
            )
        )
        assert queued.state == OperationExecutionState.QUEUED
        assert "354809104567891" not in queued.device_id

        done = engine.run_next()
        assert done is not None
        assert observed_states == [OperationExecutionState.RUNNING]
        assert done.state == OperationExecutionState.SUCCEEDED
        assert done.progress_percent == 100
        assert "354809104567891" not in done.message

        # 2. PROTECTED -> BLOCKED
        engine.register_operation(
            OperationDefinition(
                operation_id="sec.protected",
                name="Protected Partition Op",
                risk_level=OperationRiskLevel.PROTECTED,
                handler=lambda _c, _p: OperationResult(
                    operation_id="sec.protected",
                    outcome=DiagnosticOutcome.VERIFIED,
                    message="Should never run",
                ),
            )
        )
        prot_rec = engine.enqueue(
            OperationSubmission(operation_id="sec.protected", device_id="adb:1", user_approved=True)
        )
        prot_done = engine.execute_by_id(prot_rec.execution_id)
        assert prot_done.state == OperationExecutionState.BLOCKED
        assert prot_done.error_code == "MHT_OP_PROTECTED_BLOCKED"

        # 3. DESTRUCTIVE without approval -> BLOCKED; with approval -> runs ONCE (never auto-retried)
        attempts = {"count": 0}

        def _destructive_fail(_c: OperationContext, _p: dict) -> OperationResult:
            attempts["count"] += 1
            raise RuntimeError("Hardware write failed")

        engine.register_operation(
            OperationDefinition(
                operation_id="dev.wipe",
                name="Authorized Reset",
                risk_level=OperationRiskLevel.DESTRUCTIVE,
                handler=_destructive_fail,
                cancellable=False,
            )
        )
        unapproved = engine.enqueue(
            OperationSubmission(operation_id="dev.wipe", device_id="adb:1", user_approved=False)
        )
        assert engine.execute_by_id(unapproved.execution_id).state == OperationExecutionState.BLOCKED

        approved = engine.enqueue(
            OperationSubmission(operation_id="dev.wipe", device_id="adb:1", user_approved=True)
        )
        failed = engine.execute_by_id(approved.execution_id)
        assert failed.state == OperationExecutionState.FAILED
        assert attempts["count"] == 1  # Never automatically retried

        # 4. CANCELLED while queued
        engine.register_operation(
            OperationDefinition(
                operation_id="low.check",
                name="Low Risk Check",
                risk_level=OperationRiskLevel.LOW_RISK,
                handler=lambda _c, _p: OperationResult(
                    operation_id="low.check",
                    outcome=DiagnosticOutcome.VERIFIED,
                    message="OK",
                ),
            )
        )
        to_cancel = engine.enqueue(OperationSubmission(operation_id="low.check", device_id="adb:1"))
        assert engine.cancel(to_cancel.execution_id) is True
        assert engine.get_record(to_cancel.execution_id).state == OperationExecutionState.CANCELLED  # type: ignore[union-attr]

        # 5. TIMED_OUT
        def _slow_handler(op_ctx: OperationContext, _p: dict) -> OperationResult:
            while not op_ctx.is_cancelled():
                time.sleep(0.05)
            return OperationResult(
                operation_id="slow.op",
                outcome=DiagnosticOutcome.UNKNOWN,
                message="Stopped",
            )

        engine.register_operation(
            OperationDefinition(
                operation_id="slow.op",
                name="Slow Op",
                risk_level=OperationRiskLevel.MODIFYING,
                handler=_slow_handler,
                timeout_seconds=0.1,
            )
        )
        slow_rec = engine.enqueue(OperationSubmission(operation_id="slow.op", device_id="adb:1"))
        timed_out = engine.execute_by_id(slow_rec.execution_id)
        assert timed_out.state == OperationExecutionState.TIMED_OUT
        assert timed_out.error_code == "MHT_OP_TIMEOUT"

        # 6. Simulated operation must be flagged is_simulated=True & [SIMULATED]
        engine.register_operation(
            OperationDefinition(
                operation_id="sim.diag",
                name="Simulated Diag",
                risk_level=OperationRiskLevel.READ_ONLY,
                is_simulated=True,
                handler=lambda _c, _p: OperationResult(
                    operation_id="sim.diag",
                    outcome=DiagnosticOutcome.VERIFIED,
                    message="Device OK",
                ),
            )
        )
        _, fut = engine.submit_async(OperationSubmission(operation_id="sim.diag", device_id="sim:1"))
        sim_done = fut.result(timeout=5.0)
        assert sim_done.state == OperationExecutionState.SUCCEEDED
        assert sim_done.is_simulated is True
        assert sim_done.message.startswith("[SIMULATED]")

        # 7. CompatibilityEngine block -> BLOCKED
        compat_blocked = engine.enqueue(
            OperationSubmission(
                operation_id="low.check",
                device_id="adb:unknown",
                compatibility_input=CompatibilityEvaluationInput(
                    manufacturer="Samsung",
                    operation_id="low.check",
                ),
            )
        )
        assert engine.execute_by_id(compat_blocked.execution_id).state == OperationExecutionState.BLOCKED
        assert len(engine.list_history()) >= 7
    finally:
        ctx.shutdown()
