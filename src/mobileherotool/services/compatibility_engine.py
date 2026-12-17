"""Central MobileHeroTool Compatibility Engine."""

from __future__ import annotations

from mobileherotool.domain.models import (
    CompatibilityEvaluation,
    CompatibilityEvaluationInput,
    OperationRequirements,
)
from mobileherotool.domain.statuses import (
    CompatibilityDecision,
    CompatibilityStatus,
    OperationRiskLevel,
)
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository

DEFAULT_OPERATION_REQUIREMENTS: dict[str, OperationRequirements] = {
    "diag.device_info": OperationRequirements(
        operation_id="diag.device_info",
        required_permissions=["device_read"],
        required_dependencies=[],
        requires_backup=False,
        risk_level=OperationRiskLevel.READ_ONLY,
    ),
    "diag.frp_status": OperationRequirements(
        operation_id="diag.frp_status",
        required_permissions=["device_read"],
        required_dependencies=[],
        requires_backup=False,
        risk_level=OperationRiskLevel.READ_ONLY,
    ),
    "diag.network_check": OperationRequirements(
        operation_id="diag.network_check",
        required_permissions=["device_read"],
        required_dependencies=[],
        requires_backup=False,
        risk_level=OperationRiskLevel.READ_ONLY,
    ),
    "backup.create": OperationRequirements(
        operation_id="backup.create",
        required_permissions=["device_read", "storage_write"],
        required_dependencies=[],
        requires_backup=False,
        risk_level=OperationRiskLevel.STANDARD,
    ),
    "firmware.inspect": OperationRequirements(
        operation_id="firmware.inspect",
        required_permissions=["device_read"],
        required_dependencies=[],
        requires_backup=False,
        risk_level=OperationRiskLevel.READ_ONLY,
    ),
}


class CompatibilityEngine:
    """Independently evaluates whether an operation is supported on a device."""

    def __init__(
        self,
        catalog_repository: SqlAlchemyDeviceCatalogRepository,
        *,
        operation_requirements: dict[str, OperationRequirements] | None = None,
    ) -> None:
        self._repo = catalog_repository
        self._op_reqs = dict(DEFAULT_OPERATION_REQUIREMENTS)
        if operation_requirements:
            self._op_reqs.update(operation_requirements)

    def register_operation_requirements(self, reqs: OperationRequirements) -> None:
        """Register or update policy requirements for an operation."""
        self._op_reqs[reqs.operation_id] = reqs

    def evaluate(self, ctx: CompatibilityEvaluationInput) -> CompatibilityEvaluation:
        """Evaluate all 9 compatibility checks and return an evidence-backed decision."""
        evidence: list[str] = []
        missing: list[str] = []
        checks: dict[str, bool] = {
            "exact_model": False,
            "hardware_variant": False,
            "firmware": False,
            "android_version": False,
            "chipset": False,
            "connection_mode": False,
            "permissions": False,
            "dependencies": False,
            "required_backup": False,
        }

        # 1. Hardware variant lookup (never infer compatibility from manufacturer alone)
        if not ctx.variant or not ctx.variant.strip():
            missing.append("Hardware variant (exact model number) is required.")
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNKNOWN,
                operation_id=ctx.operation_id,
                explanation=(
                    "Cannot infer compatibility from manufacturer alone; "
                    "exact hardware variant is missing."
                ),
                evidence=["No hardware variant provided for catalog lookup."],
                missing_requirements=missing,
                checks=checks,
            )

        variant_rec = self._repo.find_variant_by_exact_model_number(ctx.variant)
        if variant_rec is None:
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNKNOWN,
                operation_id=ctx.operation_id,
                explanation=(
                    f"Hardware variant '{ctx.variant}' is not present in the device catalog. "
                    "Unknown devices remain UNKNOWN."
                ),
                evidence=[
                    f"Catalog lookup for model_number='{ctx.variant}' returned no match."
                ],
                missing_requirements=[],
                checks=checks,
            )

        checks["hardware_variant"] = True
        model_rec = variant_rec.device_model
        mfr_rec = model_rec.manufacturer
        evidence.append(
            f"Matched catalog variant '{variant_rec.model_number}' "
            f"({mfr_rec.name} {model_rec.name})."
        )

        # 2. Exact device model & manufacturer consistency check
        if not ctx.exact_model or not ctx.exact_model.strip():
            missing.append("Exact device model name is required.")
        elif ctx.exact_model.strip().lower() != model_rec.name.strip().lower():
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNSUPPORTED,
                operation_id=ctx.operation_id,
                explanation=(
                    f"Exact model '{ctx.exact_model}' does not match catalog model "
                    f"'{model_rec.name}' for variant '{variant_rec.model_number}'."
                ),
                evidence=evidence,
                missing_requirements=[],
                checks=checks,
            )
        elif ctx.manufacturer and ctx.manufacturer.strip().lower() not in {
            mfr_rec.name.strip().lower(),
            mfr_rec.slug.strip().lower(),
        }:
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNSUPPORTED,
                operation_id=ctx.operation_id,
                explanation=(
                    f"Manufacturer '{ctx.manufacturer}' does not match catalog manufacturer "
                    f"'{mfr_rec.name}' for variant '{variant_rec.model_number}'."
                ),
                evidence=evidence,
                missing_requirements=[],
                checks=checks,
            )
        else:
            checks["exact_model"] = True

        # 3. Chipset validation
        if variant_rec.chipset is not None:
            if not ctx.chipset or not ctx.chipset.strip():
                missing.append(f"Chipset verification required (expected '{variant_rec.chipset.name}').")
            else:
                expected_tokens = {
                    variant_rec.chipset.name.strip().lower(),
                    (variant_rec.chipset.model_code or "").strip().lower(),
                }
                if ctx.chipset.strip().lower() not in expected_tokens:
                    return CompatibilityEvaluation(
                        decision=CompatibilityDecision.UNSUPPORTED,
                        operation_id=ctx.operation_id,
                        explanation=(
                            f"Chipset '{ctx.chipset}' does not match catalog chipset "
                            f"'{variant_rec.chipset.name}'."
                        ),
                        evidence=evidence,
                        missing_requirements=[],
                        checks=checks,
                    )
                checks["chipset"] = True
                evidence.append(f"Chipset verified: {variant_rec.chipset.name}.")
        else:
            checks["chipset"] = True
            evidence.append("No chipset restriction recorded for this variant.")

        # 4 & 5. Firmware and Android version validation
        builds = variant_rec.firmware_builds
        if builds:
            if not ctx.firmware or not ctx.firmware.strip():
                missing.append("Firmware build number is required for this variant.")
            else:
                matched_build = next(
                    (
                        b
                        for b in builds
                        if b.build_number.strip().lower() == ctx.firmware.strip().lower()
                    ),
                    None,
                )
                if matched_build is None:
                    return CompatibilityEvaluation(
                        decision=CompatibilityDecision.UNSUPPORTED,
                        operation_id=ctx.operation_id,
                        explanation=(
                            f"Firmware build '{ctx.firmware}' is not in the verified builds "
                            f"for '{variant_rec.model_number}'."
                        ),
                        evidence=evidence,
                        missing_requirements=[],
                        checks=checks,
                    )
                checks["firmware"] = True
                evidence.append(f"Firmware build verified: {matched_build.build_number}.")

                if matched_build.android_version is not None:
                    if not ctx.android_version or not ctx.android_version.strip():
                        missing.append(
                            f"Android version '{matched_build.android_version.version_name}' "
                            "must be specified."
                        )
                    elif (
                        ctx.android_version.strip().lower()
                        != matched_build.android_version.version_name.strip().lower()
                    ):
                        return CompatibilityEvaluation(
                            decision=CompatibilityDecision.UNSUPPORTED,
                            operation_id=ctx.operation_id,
                            explanation=(
                                f"Android version '{ctx.android_version}' does not match "
                                f"firmware build Android version "
                                f"'{matched_build.android_version.version_name}'."
                            ),
                            evidence=evidence,
                            missing_requirements=[],
                            checks=checks,
                        )
                    else:
                        checks["android_version"] = True
                        evidence.append(
                            f"Android version verified: {matched_build.android_version.version_name}."
                        )
                else:
                    checks["android_version"] = bool(ctx.android_version and ctx.android_version.strip())
                    if not checks["android_version"]:
                        missing.append("Android version is required.")
        else:
            # No firmware builds recorded in catalog yet; require caller to supply values
            if ctx.firmware and ctx.firmware.strip():
                checks["firmware"] = True
                evidence.append(f"Firmware reported: {ctx.firmware} (no catalog build restriction).")
            else:
                missing.append("Firmware build number is required.")

            if ctx.android_version and ctx.android_version.strip():
                checks["android_version"] = True
                evidence.append(
                    f"Android version reported: {ctx.android_version} (no catalog restriction)."
                )
            else:
                missing.append("Android version is required.")

        # 6. Permissions, Dependencies, and Required Backup validation
        op_reqs = self._op_reqs.get(
            ctx.operation_id,
            OperationRequirements(operation_id=ctx.operation_id),
        )

        provided_perms = {p.strip() for p in ctx.permissions if p.strip()}
        missing_perms = [p for p in op_reqs.required_permissions if p not in provided_perms]
        if missing_perms:
            missing.append(f"Missing permissions: {', '.join(missing_perms)}.")
        else:
            checks["permissions"] = True

        provided_deps = {d.strip() for d in ctx.available_dependencies if d.strip()}
        missing_deps = [d for d in op_reqs.required_dependencies if d not in provided_deps]
        if missing_deps:
            missing.append(f"Missing dependencies: {', '.join(missing_deps)}.")
        else:
            checks["dependencies"] = True

        if op_reqs.requires_backup and not ctx.backup_completed:
            missing.append("Pre-operation encrypted backup is required.")
        else:
            checks["required_backup"] = True

        # 7. Connection mode & catalog compatibility evidence lookup
        if not ctx.connection_mode or not ctx.connection_mode.strip():
            missing.append("Connection mode is required.")
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.MISSING_REQUIREMENT,
                operation_id=ctx.operation_id,
                explanation="Missing required connection mode and/or prerequisites.",
                evidence=evidence,
                missing_requirements=missing,
                checks=checks,
            )

        mode_code = ctx.connection_mode.strip().upper()
        compats = self._repo.list_compatibilities_for_variant(variant_rec.model_number)
        matched_compat = next(
            (
                c
                for c in compats
                if c.supported_operation.code == ctx.operation_id
                and c.connection_mode.code.upper() == mode_code
            ),
            None,
        )
        if matched_compat is None or not matched_compat.evidences:
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNKNOWN,
                operation_id=ctx.operation_id,
                explanation=(
                    f"No verified compatibility evidence for '{ctx.operation_id}' "
                    f"on '{variant_rec.model_number}' over '{mode_code}'."
                ),
                evidence=evidence,
                missing_requirements=missing,
                checks=checks,
            )

        checks["connection_mode"] = True
        for ev in matched_compat.evidences:
            evidence.append(
                f"Evidence [{ev.evidence_type} | {ev.source} | {matched_compat.validation_status}]: "
                f"{ev.summary}"
            )

        raw_status = matched_compat.compatibility_status.upper()
        if raw_status in {CompatibilityStatus.INCOMPATIBLE.value, "UNSUPPORTED"}:
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNSUPPORTED,
                operation_id=ctx.operation_id,
                explanation=(
                    f"Operation '{ctx.operation_id}' is UNSUPPORTED on "
                    f"'{variant_rec.model_number}' over '{mode_code}'."
                ),
                evidence=evidence,
                missing_requirements=missing,
                checks=checks,
            )

        if raw_status == CompatibilityStatus.UNKNOWN.value:
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.UNKNOWN,
                operation_id=ctx.operation_id,
                explanation=(
                    f"Compatibility for '{ctx.operation_id}' on '{variant_rec.model_number}' "
                    "is recorded as UNKNOWN."
                ),
                evidence=evidence,
                missing_requirements=missing,
                checks=checks,
            )

        if missing:
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.MISSING_REQUIREMENT,
                operation_id=ctx.operation_id,
                explanation="One or more required prerequisites are missing.",
                evidence=evidence,
                missing_requirements=missing,
                checks=checks,
            )

        if raw_status == "EXPERIMENTAL":
            return CompatibilityEvaluation(
                decision=CompatibilityDecision.EXPERIMENTAL,
                operation_id=ctx.operation_id,
                explanation=(
                    f"Operation '{ctx.operation_id}' is EXPERIMENTAL on "
                    f"'{variant_rec.model_number}' over '{mode_code}'."
                ),
                evidence=evidence,
                missing_requirements=[],
                checks=checks,
            )

        return CompatibilityEvaluation(
            decision=CompatibilityDecision.SUPPORTED,
            operation_id=ctx.operation_id,
            explanation=(
                f"Operation '{ctx.operation_id}' is SUPPORTED on "
                f"'{variant_rec.model_number}' over '{mode_code}'."
            ),
            evidence=evidence,
            missing_requirements=[],
            checks=checks,
        )
