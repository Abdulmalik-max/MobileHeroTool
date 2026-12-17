"""Pre-Purchase Inspector and Recovery Verification services."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import DiagnosticOutcome, VerifiedCaseStatus
from mobileherotool.recovery.knowledge_base import ManufacturerKnowledgeBase
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PrePurchaseInspectionInput(BaseModel):
    """Input for Pre-Purchase Inspector."""

    manufacturer: str
    exact_model: str
    model_variant: str
    diagnostic_info: dict[str, str] = Field(default_factory=dict)
    google_account_removed_by_seller: bool = False
    oem_account_restriction_clear: bool | None = None
    enterprise_enrollment_clear: bool | None = None
    sim_carrier_compatible: bool | None = None
    warranty_notes: str = ""
    ownership_documents: list[str] = Field(default_factory=list)


class PrePurchaseInspectionReport(BaseModel):
    """Structured Pre-Purchase Inspection output."""

    inspection_id: str = Field(default_factory=lambda: f"PPI-{uuid.uuid4().hex[:8].upper()}")
    inspected_at: datetime = Field(default_factory=_utc_now)
    manufacturer: str
    exact_model: str
    model_variant: str
    exact_model_verified: bool
    variant_identified: bool
    diagnostic_summary: dict[str, str] = Field(default_factory=dict)
    google_account_status: str
    oem_restriction_status: str
    enterprise_enrollment_status: str
    sim_carrier_status: str
    warranty_information: str
    ownership_checklist: list[str] = Field(default_factory=list)
    overall_recommendation: str


class RecoveryVerificationChecklist(BaseModel):
    """User-confirmed verification checklist required before marking RECOVERED."""

    initial_setup_completed: bool = False
    previous_account_not_requested: bool = False
    buyer_can_use_own_account: bool = False
    normal_functions_accessible: bool = False
    seller_contacted_only: bool = False
    evidence_notes: str = ""


class RecoveryVerificationResult(BaseModel):
    """Result of evaluating recovery verification."""

    case_id: str
    status: VerifiedCaseStatus
    verified_recovered: bool
    missing_confirmations: list[str] = Field(default_factory=list)
    evidence_notes: str
    verified_at: datetime = Field(default_factory=_utc_now)


class PrePurchaseInspectorService:
    """Evaluates second-hand Android devices prior to purchase."""

    def __init__(
        self,
        catalog_repository: SqlAlchemyDeviceCatalogRepository | None = None,
        knowledge_base: ManufacturerKnowledgeBase | None = None,
        audit_repository: SqlAlchemyAuditLogRepository | None = None,
    ) -> None:
        self._catalog = catalog_repository
        self._kb = knowledge_base
        self._audit = audit_repository

    def inspect(self, data: PrePurchaseInspectionInput) -> PrePurchaseInspectionReport:
        """Run all 10 pre-purchase verification checks without guessing unknown states."""
        variant_rec = (
            self._catalog.find_variant_by_exact_model_number(data.model_variant)
            if self._catalog is not None and data.model_variant.strip()
            else None
        )
        variant_identified = variant_rec is not None
        exact_model_verified = bool(
            variant_rec is not None
            and variant_rec.device_model.name.strip().lower() == data.exact_model.strip().lower()
        )

        warranty_info = data.warranty_notes.strip()
        if not warranty_info and self._kb is not None:
            kb_entry = self._kb.get_by_manufacturer(data.manufacturer)
            if kb_entry is not None:
                warranty_info = kb_entry.warranty_information.en
        if not warranty_info:
            warranty_info = "UNKNOWN (no warranty record or OEM lookup available)"

        google_status = (
            "CONFIRMED_REMOVED"
            if data.google_account_removed_by_seller
            else "NOT_CONFIRMED"
        )
        oem_status = (
            "CLEAR"
            if data.oem_account_restriction_clear is True
            else ("RESTRICTED" if data.oem_account_restriction_clear is False else "UNKNOWN")
        )
        ent_status = (
            "CLEAR"
            if data.enterprise_enrollment_clear is True
            else ("ENROLLED_RESTRICTED" if data.enterprise_enrollment_clear is False else "UNKNOWN")
        )
        sim_status = (
            "COMPATIBLE"
            if data.sim_carrier_compatible is True
            else ("INCOMPATIBLE" if data.sim_carrier_compatible is False else "UNKNOWN")
        )

        if (
            data.oem_account_restriction_clear is False
            or data.enterprise_enrollment_clear is False
            or data.sim_carrier_compatible is False
        ):
            recommendation = "DO_NOT_PURCHASE_RISK"
        elif (
            exact_model_verified
            and variant_identified
            and data.google_account_removed_by_seller
            and data.oem_account_restriction_clear is True
            and data.enterprise_enrollment_clear is True
            and data.sim_carrier_compatible is True
            and len(data.ownership_documents) > 0
        ):
            recommendation = "PASS_LOW_RISK"
        else:
            recommendation = "HOLD_VERIFY_PENDING"

        report = PrePurchaseInspectionReport(
            manufacturer=data.manufacturer,
            exact_model=data.exact_model,
            model_variant=data.model_variant,
            exact_model_verified=exact_model_verified,
            variant_identified=variant_identified,
            diagnostic_summary=data.diagnostic_info,
            google_account_status=google_status,
            oem_restriction_status=oem_status,
            enterprise_enrollment_status=ent_status,
            sim_carrier_status=sim_status,
            warranty_information=warranty_info,
            ownership_checklist=data.ownership_documents,
            overall_recommendation=recommendation,
        )

        if self._audit is not None:
            self._audit.record(
                event_type="PRE_PURCHASE_INSPECTION",
                actor="inspector",
                target=data.model_variant or data.exact_model,
                outcome=(
                    DiagnosticOutcome.VERIFIED
                    if variant_identified
                    else DiagnosticOutcome.UNKNOWN
                ),
                details={"recommendation": recommendation},
            )
        return report


class RecoveryVerificationService:
    """Enforces strict 4-point user confirmation before marking a device RECOVERED."""

    def __init__(self, audit_repository: SqlAlchemyAuditLogRepository | None = None) -> None:
        self._audit = audit_repository

    def verify_recovery(
        self,
        case_id: str,
        checklist: RecoveryVerificationChecklist,
        *,
        requested_status: VerifiedCaseStatus = VerifiedCaseStatus.RECOVERED,
    ) -> RecoveryVerificationResult:
        """Evaluate checklist; raise MobileHeroError if RECOVERED is requested without full proof."""
        missing: list[str] = []
        if checklist.seller_contacted_only:
            missing.append("Cannot infer successful recovery from seller contact alone.")
        if not checklist.initial_setup_completed:
            missing.append("Initial setup completion must be confirmed.")
        if not checklist.previous_account_not_requested:
            missing.append("Confirmation that previous account verification is no longer requested.")
        if not checklist.buyer_can_use_own_account:
            missing.append("Confirmation that buyer can sign in with their own account.")
        if not checklist.normal_functions_accessible:
            missing.append("Confirmation that normal device functions are accessible.")
        if not checklist.evidence_notes.strip():
            missing.append("Observed verification evidence notes are required.")

        if requested_status == VerifiedCaseStatus.RECOVERED and missing:
            if self._audit is not None:
                self._audit.record(
                    event_type="RECOVERY_VERIFICATION_BLOCKED",
                    actor="verification_gate",
                    target=case_id,
                    outcome=DiagnosticOutcome.NOT_APPLICABLE,
                    details={"missing": missing},
                )
            raise MobileHeroError(
                "Device cannot be marked RECOVERED: " + " ".join(missing),
                code="MHT_RECOVERY_VERIFICATION_INCOMPLETE",
            )

        final_status = (
            VerifiedCaseStatus.RECOVERED
            if (requested_status == VerifiedCaseStatus.RECOVERED and not missing)
            else requested_status
        )
        if self._audit is not None:
            self._audit.record(
                event_type="RECOVERY_VERIFICATION_RECORDED",
                actor="user",
                target=case_id,
                outcome=(
                    DiagnosticOutcome.VERIFIED
                    if final_status == VerifiedCaseStatus.RECOVERED
                    else DiagnosticOutcome.UNKNOWN
                ),
                details={"status": final_status.value},
            )
        return RecoveryVerificationResult(
            case_id=case_id,
            status=final_status,
            verified_recovered=(final_status == VerifiedCaseStatus.RECOVERED),
            missing_confirmations=missing,
            evidence_notes=checklist.evidence_notes.strip(),
        )
