"""Comprehensive unit tests for the central CompatibilityEngine and orchestrator."""

from __future__ import annotations

from mobileherotool.core.bootstrap import ApplicationContext, bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.domain.models import (
    CompatibilityEvaluationInput,
    OperationRequest,
    OperationRequirements,
    OperationResult,
)
from mobileherotool.domain.statuses import (
    CompatibilityDecision,
    CompatibilityStatus,
    DiagnosticOutcome,
    OperationRiskLevel,
)
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository
from mobileherotool.services.compatibility_engine import CompatibilityEngine
from mobileherotool.services.operation_orchestrator import DefaultOperationOrchestrator


def _seed_verified_s23(ctx: ApplicationContext) -> None:
    repo = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
    chip = repo.upsert_chipset(
        vendor="Qualcomm",
        name="Snapdragon 8 Gen 2",
        model_code="SM8550",
        architecture="arm64-v8a",
    )
    model = repo.upsert_model(
        manufacturer_slug="samsung",
        name="Galaxy S23",
        codename="dm1q",
        release_year=2023,
    )
    variant = repo.upsert_variant(
        device_model_id=model.id,
        model_number="SM-S911B",
        region="Global",
        chipset_name=chip.name,
    )
    repo.add_firmware_build(
        device_variant_id=variant.id,
        build_number="S911BXXU3BWJM",
        android_version_name="14",
        security_patch="2024-01-01",
    )
    repo.record_compatibility_with_evidence(
        model_number="SM-S911B",
        operation_code="diag.device_info",
        connection_mode_code="ADB",
        compatibility_status=CompatibilityStatus.COMPATIBLE.value,
        validation_status="VERIFIED",
        evidence_type="LAB_TEST",
        source="MobileHero Lab",
        summary="Verified ADB getprop read-only diagnostics.",
    )
    repo.record_compatibility_with_evidence(
        model_number="SM-S911B",
        operation_code="backup.create",
        connection_mode_code="ADB",
        compatibility_status="EXPERIMENTAL",
        validation_status="LAB_PREVIEW",
        evidence_type="LAB_TEST",
        source="MobileHero Lab",
        summary="Experimental encrypted backup over ADB.",
    )
    repo.record_compatibility_with_evidence(
        model_number="SM-S911B",
        operation_code="diag.frp_status",
        connection_mode_code="FASTBOOT",
        compatibility_status=CompatibilityStatus.INCOMPATIBLE.value,
        validation_status="VERIFIED",
        evidence_type="SPEC_CHECK",
        source="Samsung Bootloader Spec",
        summary="Samsung retail devices do not expose standard Fastboot.",
    )


def test_never_infers_compatibility_from_manufacturer_alone(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        _seed_verified_s23(ctx)
        engine = ctx.container.resolve(CompatibilityEngine)

        # Missing variant -> UNKNOWN
        res_missing = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                operation_id="diag.device_info",
            )
        )
        assert res_missing.decision == CompatibilityDecision.UNKNOWN
        assert "manufacturer alone" in res_missing.explanation.lower()

        # Unknown variant under known manufacturer -> UNKNOWN
        res_unknown = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S99",
                variant="SM-S999Z",
                operation_id="diag.device_info",
            )
        )
        assert res_unknown.decision == CompatibilityDecision.UNKNOWN
        assert len(res_unknown.evidence) >= 1
    finally:
        ctx.shutdown()


def test_supported_experimental_and_unsupported_decisions(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        _seed_verified_s23(ctx)
        engine = ctx.container.resolve(CompatibilityEngine)

        supported = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="Snapdragon 8 Gen 2",
                android_version="14",
                firmware="S911BXXU3BWJM",
                connection_mode="ADB",
                permissions=["device_read"],
                operation_id="diag.device_info",
            )
        )
        assert supported.decision == CompatibilityDecision.SUPPORTED
        assert supported.is_executable is True
        assert all(supported.checks.values())

        experimental = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="SM8550",
                android_version="14",
                firmware="S911BXXU3BWJM",
                connection_mode="ADB",
                permissions=["device_read", "storage_write"],
                operation_id="backup.create",
            )
        )
        assert experimental.decision == CompatibilityDecision.EXPERIMENTAL
        assert experimental.is_executable is True

        unsupported_mode = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="Snapdragon 8 Gen 2",
                android_version="14",
                firmware="S911BXXU3BWJM",
                connection_mode="FASTBOOT",
                permissions=["device_read"],
                operation_id="diag.frp_status",
            )
        )
        assert unsupported_mode.decision == CompatibilityDecision.UNSUPPORTED
        assert unsupported_mode.is_executable is False
    finally:
        ctx.shutdown()


def test_mismatched_chipset_firmware_android_return_unsupported(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        _seed_verified_s23(ctx)
        engine = ctx.container.resolve(CompatibilityEngine)

        bad_chip = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="Exynos 2200",
                android_version="14",
                firmware="S911BXXU3BWJM",
                connection_mode="ADB",
                permissions=["device_read"],
                operation_id="diag.device_info",
            )
        )
        assert bad_chip.decision == CompatibilityDecision.UNSUPPORTED

        bad_fw = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="Snapdragon 8 Gen 2",
                android_version="14",
                firmware="UNKNOWN_BUILD_000",
                connection_mode="ADB",
                permissions=["device_read"],
                operation_id="diag.device_info",
            )
        )
        assert bad_fw.decision == CompatibilityDecision.UNSUPPORTED

        bad_android = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="Snapdragon 8 Gen 2",
                android_version="12",
                firmware="S911BXXU3BWJM",
                connection_mode="ADB",
                permissions=["device_read"],
                operation_id="diag.device_info",
            )
        )
        assert bad_android.decision == CompatibilityDecision.UNSUPPORTED
    finally:
        ctx.shutdown()


def test_missing_permissions_dependencies_and_backup_return_missing_requirement(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        _seed_verified_s23(ctx)
        engine = ctx.container.resolve(CompatibilityEngine)
        engine.register_operation_requirements(
            OperationRequirements(
                operation_id="diag.device_info",
                required_permissions=["device_read"],
                required_dependencies=["adb"],
                requires_backup=True,
                risk_level=OperationRiskLevel.READ_ONLY,
            )
        )

        missing = engine.evaluate(
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                variant="SM-S911B",
                chipset="Snapdragon 8 Gen 2",
                android_version="14",
                firmware="S911BXXU3BWJM",
                connection_mode="ADB",
                permissions=[],
                available_dependencies=[],
                backup_completed=False,
                operation_id="diag.device_info",
            )
        )
        assert missing.decision == CompatibilityDecision.MISSING_REQUIREMENT
        assert missing.is_executable is False
        assert missing.checks["permissions"] is False
        assert missing.checks["dependencies"] is False
        assert missing.checks["required_backup"] is False
    finally:
        ctx.shutdown()


def test_orchestrator_enforces_compatibility_engine_before_execution(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        _seed_verified_s23(ctx)
        orchestrator = ctx.container.resolve(DefaultOperationOrchestrator)
        executed = {"called": False}

        def _handler(req: OperationRequest) -> OperationResult:
            executed["called"] = True
            return OperationResult(
                operation_id=req.operation_id,
                outcome=DiagnosticOutcome.VERIFIED,
                message="Executed!",
            )

        orchestrator.register_handler("diag.device_info", _handler)

        # Blocked when variant is unknown
        blocked = orchestrator.execute(
            OperationRequest(
                operation_id="diag.device_info",
                device_id="unknown-1",
                parameters={"manufacturer": "Samsung"},
            )
        )
        assert blocked.outcome == DiagnosticOutcome.UNKNOWN
        assert executed["called"] is False

        # Allowed when all compatibility checks pass
        allowed = orchestrator.execute(
            OperationRequest(
                operation_id="diag.device_info",
                device_id="SM-S911B",
                parameters={
                    "manufacturer": "Samsung",
                    "exact_model": "Galaxy S23",
                    "variant": "SM-S911B",
                    "chipset": "Snapdragon 8 Gen 2",
                    "android_version": "14",
                    "firmware": "S911BXXU3BWJM",
                    "connection_mode": "ADB",
                    "permissions": ["device_read"],
                },
            )
        )
        assert allowed.outcome == DiagnosticOutcome.VERIFIED
        assert executed["called"] is True
    finally:
        ctx.shutdown()
