"""Central MobileHeroTool Operation Engine."""

from __future__ import annotations

import logging
import threading
import uuid
from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.core.logging_setup import mask_sensitive_text
from mobileherotool.domain.models import CompatibilityEvaluationInput, OperationResult
from mobileherotool.domain.statuses import (
    DiagnosticOutcome,
    OperationExecutionState,
    OperationRiskLevel,
)
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.services.compatibility_engine import CompatibilityEngine


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class OperationContext:
    """Execution context passed to an operation handler."""

    execution_id: str
    cancel_event: threading.Event
    progress_callback: Callable[[int, str], None]

    def is_cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def report_progress(self, percent: int, message: str = "") -> None:
        clamped = max(0, min(100, percent))
        self.progress_callback(clamped, message)


OperationFn = Callable[[OperationContext, dict[str, Any]], OperationResult]


@dataclass(frozen=True)
class OperationDefinition:
    """Registered operation metadata and handler."""

    operation_id: str
    name: str
    risk_level: OperationRiskLevel
    handler: OperationFn
    required_permissions: list[str] = field(default_factory=list)
    timeout_seconds: float = 30.0
    cancellable: bool = True
    is_simulated: bool = False


class OperationSubmission(BaseModel):
    """Request to enqueue an operation in the OperationEngine."""

    operation_id: str
    device_id: str
    permissions: list[str] = Field(default_factory=list)
    user_approved: bool = False
    parameters: dict[str, Any] = Field(default_factory=dict)
    compatibility_input: CompatibilityEvaluationInput | None = None


class OperationExecutionRecord(BaseModel):
    """Tracked state, progress, and outcome of an operation execution."""

    execution_id: str
    operation_id: str
    device_id: str
    risk_level: OperationRiskLevel
    state: OperationExecutionState = OperationExecutionState.QUEUED
    progress_percent: int = 0
    message: str = "Queued"
    error_code: str | None = None
    is_simulated: bool = False
    result: OperationResult | None = None
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class OperationEngine:
    """Central engine managing operation registry, queue, validation, execution, and audit."""

    def __init__(
        self,
        *,
        compatibility_engine: CompatibilityEngine | None = None,
        audit_repository: SqlAlchemyAuditLogRepository | None = None,
        max_workers: int = 2,
        logger: logging.Logger | None = None,
    ) -> None:
        self._compat = compatibility_engine
        self._audit = audit_repository
        self._logger = logger or logging.getLogger("mobileherotool.operations")
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="mht-op")
        self._lock = threading.RLock()
        self._registry: dict[str, OperationDefinition] = {}
        self._queue: deque[str] = deque()
        self._records: dict[str, OperationExecutionRecord] = {}
        self._submissions: dict[str, OperationSubmission] = {}
        self._cancel_events: dict[str, threading.Event] = {}

    def register_operation(self, definition: OperationDefinition) -> None:
        with self._lock:
            self._registry[definition.operation_id] = definition

    def get_operation(self, operation_id: str) -> OperationDefinition | None:
        with self._lock:
            return self._registry.get(operation_id)

    def list_operations(self) -> list[OperationDefinition]:
        with self._lock:
            return list(self._registry.values())

    def enqueue(self, submission: OperationSubmission) -> OperationExecutionRecord:
        """Add an operation to the queue in QUEUED state."""
        with self._lock:
            defn = self._registry.get(submission.operation_id)
            if defn is None:
                raise MobileHeroError(
                    f"Operation '{submission.operation_id}' is not registered.",
                    code="MHT_OP_NOT_REGISTERED",
                )
            exec_id = f"OP-{uuid.uuid4().hex[:10].upper()}"
            masked_dev = mask_sensitive_text(submission.device_id)
            record = OperationExecutionRecord(
                execution_id=exec_id,
                operation_id=submission.operation_id,
                device_id=masked_dev,
                risk_level=defn.risk_level,
                state=OperationExecutionState.QUEUED,
                is_simulated=defn.is_simulated,
            )
            self._records[exec_id] = record
            self._submissions[exec_id] = submission
            self._cancel_events[exec_id] = threading.Event()
            self._queue.append(exec_id)
            return record.model_copy()

    def get_record(self, execution_id: str) -> OperationExecutionRecord | None:
        with self._lock:
            rec = self._records.get(execution_id)
            return rec.model_copy() if rec else None

    def list_history(self) -> list[OperationExecutionRecord]:
        with self._lock:
            return [r.model_copy() for r in self._records.values()]

    def cancel(self, execution_id: str) -> bool:
        """Cancel a queued or safely cancellable running operation."""
        with self._lock:
            rec = self._records.get(execution_id)
            if rec is None:
                return False
            if rec.state == OperationExecutionState.QUEUED:
                self._cancel_events[execution_id].set()
                self._update_record(
                    execution_id,
                    state=OperationExecutionState.CANCELLED,
                    message="Cancelled while queued.",
                )
                return True
            if rec.state in {OperationExecutionState.VALIDATING, OperationExecutionState.RUNNING}:
                defn = self._registry[rec.operation_id]
                if not defn.cancellable or defn.risk_level == OperationRiskLevel.DESTRUCTIVE:
                    return False
                self._cancel_events[execution_id].set()
                return True
            return False

    def submit_async(self, submission: OperationSubmission) -> tuple[str, Future[OperationExecutionRecord]]:
        """Enqueue and execute an operation asynchronously on the background worker pool."""
        rec = self.enqueue(submission)
        future = self._executor.submit(self.execute_by_id, rec.execution_id)
        return rec.execution_id, future

    def run_next(self) -> OperationExecutionRecord | None:
        """Pop and execute the next queued operation synchronously."""
        with self._lock:
            if not self._queue:
                return None
            exec_id = self._queue.popleft()
        return self.execute_by_id(exec_id)

    def execute_by_id(self, execution_id: str) -> OperationExecutionRecord:
        """Validate and execute a queued operation with timeout, cancellation, and audit."""
        with self._lock:
            rec = self._records.get(execution_id)
            submission = self._submissions.get(execution_id)
            if rec is None or submission is None:
                raise KeyError(f"Execution '{execution_id}' not found.")
            if rec.state == OperationExecutionState.CANCELLED:
                return rec.model_copy()
            defn = self._registry[rec.operation_id]
            cancel_event = self._cancel_events[execution_id]

        self._update_record(
            execution_id,
            state=OperationExecutionState.VALIDATING,
            progress_percent=5,
            message="Validating risk level, permissions, preconditions, and compatibility.",
        )

        # 1. Protected operations must NEVER be executed
        if defn.risk_level == OperationRiskLevel.PROTECTED:
            return self._block(
                execution_id,
                code="MHT_OP_PROTECTED_BLOCKED",
                message="Protected operations cannot be executed.",
            )

        # 2. Destructive operations require explicit user approval
        if defn.risk_level == OperationRiskLevel.DESTRUCTIVE and not submission.user_approved:
            return self._block(
                execution_id,
                code="MHT_OP_APPROVAL_REQUIRED",
                message="Destructive operation requires explicit user approval.",
            )

        # 3. Authorization / permission checks
        provided_perms = set(submission.permissions)
        missing_perms = [p for p in defn.required_permissions if p not in provided_perms]
        if missing_perms:
            return self._block(
                execution_id,
                code="MHT_OP_UNAUTHORIZED",
                message=f"Missing required permissions: {', '.join(missing_perms)}.",
            )

        # 4. Compatibility validation
        if submission.compatibility_input is not None and self._compat is not None:
            eval_res = self._compat.evaluate(submission.compatibility_input)
            if not eval_res.is_executable:
                return self._block(
                    execution_id,
                    code="MHT_OP_INCOMPATIBLE",
                    message=eval_res.explanation,
                )

        if cancel_event.is_set():
            return self._update_record(
                execution_id,
                state=OperationExecutionState.CANCELLED,
                message="Cancelled before execution.",
            )

        # 5. Execute handler with timeout & progress reporting (never auto-retry destructive/modifying)
        self._update_record(
            execution_id,
            state=OperationExecutionState.RUNNING,
            progress_percent=10,
            message=f"Running {defn.name}...",
        )

        op_ctx = OperationContext(
            execution_id=execution_id,
            cancel_event=cancel_event,
            progress_callback=lambda pct, msg: self._update_record(
                execution_id,
                progress_percent=pct,
                message=mask_sensitive_text(msg) if msg else None,
            ),
        )

        inner_pool = ThreadPoolExecutor(max_workers=1)
        try:
            fut = inner_pool.submit(defn.handler, op_ctx, dict(submission.parameters))
            raw_result = fut.result(timeout=defn.timeout_seconds)
        except FuturesTimeoutError:
            cancel_event.set()
            return self._finish_failure(
                execution_id,
                state=OperationExecutionState.TIMED_OUT,
                code="MHT_OP_TIMEOUT",
                message=f"Operation timed out after {defn.timeout_seconds}s.",
            )
        except MobileHeroError as exc:
            return self._finish_failure(
                execution_id,
                state=OperationExecutionState.FAILED,
                code=exc.code,
                message=mask_sensitive_text(exc.message),
            )
        except Exception as exc:
            return self._finish_failure(
                execution_id,
                state=OperationExecutionState.FAILED,
                code="MHT_OP_EXECUTION_ERROR",
                message=mask_sensitive_text(f"Operation failed: {exc}"),
            )
        finally:
            inner_pool.shutdown(wait=False, cancel_futures=True)

        if cancel_event.is_set():
            return self._update_record(
                execution_id,
                state=OperationExecutionState.CANCELLED,
                message="Operation cancelled.",
            )

        masked_msg = mask_sensitive_text(raw_result.message)
        if defn.is_simulated and not masked_msg.startswith("[SIMULATED]"):
            masked_msg = f"[SIMULATED] {masked_msg}"
        final_result = raw_result.model_copy(update={"message": masked_msg})

        final_rec = self._update_record(
            execution_id,
            state=OperationExecutionState.SUCCEEDED,
            progress_percent=100,
            message=masked_msg,
            result=final_result,
        )
        self._record_audit(final_rec, DiagnosticOutcome.VERIFIED)
        return final_rec

    def _block(self, execution_id: str, *, code: str, message: str) -> OperationExecutionRecord:
        rec = self._update_record(
            execution_id,
            state=OperationExecutionState.BLOCKED,
            error_code=code,
            message=mask_sensitive_text(message),
        )
        self._record_audit(rec, DiagnosticOutcome.NOT_APPLICABLE)
        return rec

    def _finish_failure(
        self,
        execution_id: str,
        *,
        state: OperationExecutionState,
        code: str,
        message: str,
    ) -> OperationExecutionRecord:
        rec = self._update_record(
            execution_id,
            state=state,
            error_code=code,
            message=mask_sensitive_text(message),
        )
        self._record_audit(rec, DiagnosticOutcome.ERROR)
        return rec

    def _update_record(
        self,
        execution_id: str,
        *,
        state: OperationExecutionState | None = None,
        progress_percent: int | None = None,
        message: str | None = None,
        error_code: str | None = None,
        result: OperationResult | None = None,
    ) -> OperationExecutionRecord:
        with self._lock:
            rec = self._records[execution_id]
            updates: dict[str, Any] = {"updated_at": _utc_now()}
            if state is not None:
                updates["state"] = state
            if progress_percent is not None:
                updates["progress_percent"] = progress_percent
            if message is not None:
                updates["message"] = message
            if error_code is not None:
                updates["error_code"] = error_code
            if result is not None:
                updates["result"] = result
            updated = rec.model_copy(update=updates)
            self._records[execution_id] = updated
            return updated.model_copy()

    def _record_audit(self, rec: OperationExecutionRecord, outcome: DiagnosticOutcome) -> None:
        masked_msg = mask_sensitive_text(rec.message)
        self._logger.info(
            "Operation %s [%s] state=%s msg=%s",
            rec.execution_id,
            rec.operation_id,
            rec.state.value,
            masked_msg,
        )
        if self._audit is not None:
            self._audit.record(
                event_type=f"OP_{rec.state.value}",
                actor="operation_engine",
                target=rec.device_id,
                outcome=outcome,
                details={
                    "execution_id": rec.execution_id,
                    "operation_id": rec.operation_id,
                    "risk_level": rec.risk_level.value,
                    "is_simulated": rec.is_simulated,
                    "error_code": rec.error_code,
                },
            )

    def shutdown(self) -> None:
        """Shut down background worker pool cleanly."""
        self._executor.shutdown(wait=False, cancel_futures=True)
