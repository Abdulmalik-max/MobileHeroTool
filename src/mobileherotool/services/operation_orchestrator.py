"""Operation orchestrator enforcing CompatibilityEngine checks before execution."""

from __future__ import annotations

from collections.abc import Callable

from mobileherotool.domain.models import (
    CompatibilityEvaluationInput,
    OperationRequest,
    OperationResult,
)
from mobileherotool.domain.statuses import (
    CompatibilityDecision,
    DiagnosticOutcome,
    OperationRiskLevel,
)
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.services.compatibility_engine import CompatibilityEngine

OperationHandler = Callable[[OperationRequest], OperationResult]


class DefaultOperationOrchestrator:
    """Executes servicing operations only after CompatibilityEngine approval."""

    def __init__(
        self,
        compatibility_engine: CompatibilityEngine,
        audit_repository: SqlAlchemyAuditLogRepository,
    ) -> None:
        self._engine = compatibility_engine
        self._audit = audit_repository
        self._handlers: dict[str, OperationHandler] = {}

    def register_handler(self, operation_id: str, handler: OperationHandler) -> None:
        """Register an operation execution handler."""
        self._handlers[operation_id] = handler

    def execute(self, request: OperationRequest) -> OperationResult:
        """Evaluate compatibility, enforce confirmation for destructive ops, and run handler."""
        params = request.parameters
        eval_input = CompatibilityEvaluationInput(
            manufacturer=params.get("manufacturer"),
            exact_model=params.get("exact_model"),
            variant=params.get("variant"),
            chipset=params.get("chipset"),
            android_version=params.get("android_version"),
            firmware=params.get("firmware"),
            connection_mode=params.get("connection_mode"),
            permissions=list(params.get("permissions", [])),
            available_dependencies=list(params.get("available_dependencies", [])),
            backup_completed=bool(params.get("backup_completed", False)),
            operation_id=request.operation_id,
        )

        evaluation = self._engine.evaluate(eval_input)
        if not evaluation.is_executable:
            outcome = (
                DiagnosticOutcome.UNKNOWN
                if evaluation.decision == CompatibilityDecision.UNKNOWN
                else DiagnosticOutcome.NOT_APPLICABLE
            )
            self._audit.record(
                event_type="OPERATION_BLOCKED",
                actor="compatibility_engine",
                target=request.device_id,
                outcome=outcome,
                details={
                    "operation_id": request.operation_id,
                    "decision": evaluation.decision.value,
                    "missing_requirements": evaluation.missing_requirements,
                },
            )
            return OperationResult(
                operation_id=request.operation_id,
                outcome=outcome,
                message=evaluation.explanation,
                data={
                    "decision": evaluation.decision.value,
                    "evidence": evaluation.evidence,
                    "missing_requirements": evaluation.missing_requirements,
                },
            )

        if (
            request.risk_level == OperationRiskLevel.DESTRUCTIVE
            and not request.user_confirmed
        ):
            self._audit.record(
                event_type="OPERATION_BLOCKED",
                actor="security_gate",
                target=request.device_id,
                outcome=DiagnosticOutcome.NOT_APPLICABLE,
                details={
                    "operation_id": request.operation_id,
                    "reason": "Destructive operation requires explicit user confirmation.",
                },
            )
            return OperationResult(
                operation_id=request.operation_id,
                outcome=DiagnosticOutcome.NOT_APPLICABLE,
                message="Destructive operation requires explicit user confirmation.",
            )

        handler = self._handlers.get(request.operation_id)
        if handler is None:
            return OperationResult(
                operation_id=request.operation_id,
                outcome=DiagnosticOutcome.NOT_APPLICABLE,
                message=f"No execution handler registered for '{request.operation_id}'.",
                data={"decision": evaluation.decision.value},
            )

        result = handler(request)
        self._audit.record(
            event_type="OPERATION_EXECUTED",
            actor="orchestrator",
            target=request.device_id,
            outcome=result.outcome,
            details={
                "operation_id": request.operation_id,
                "decision": evaluation.decision.value,
            },
        )
        return result
