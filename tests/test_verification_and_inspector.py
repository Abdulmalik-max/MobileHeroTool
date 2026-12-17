"""Comprehensive tests for Pre-Purchase Inspector, Recovery Verification, and 4-format reports."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import VerifiedCaseStatus
from mobileherotool.recovery.verification_inspector import (
    PrePurchaseInspectionInput,
    PrePurchaseInspectorService,
    RecoveryVerificationChecklist,
    RecoveryVerificationService,
)
from mobileherotool.reporting.inspection_report import InspectionReportExporter
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository


def test_all_11_verified_case_statuses_exist() -> None:
    expected = {
        "OPEN",
        "UNDER_DIAGNOSIS",
        "WAITING_FOR_SELLER",
        "WAITING_FOR_ACCOUNT_RECOVERY",
        "WAITING_FOR_OEM",
        "WAITING_FOR_REFUND",
        "VERIFICATION_PENDING",
        "RECOVERED",
        "RETURNED",
        "CLOSED",
        "UNRESOLVED",
    }
    assert {s.value for s in VerifiedCaseStatus} == expected


def test_pre_purchase_inspector_verified_risk_and_unknown_devices(
    isolated_settings: AppSettings,
    tmp_path: Path,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        catalog_repo = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        inspector = ctx.container.resolve(PrePurchaseInspectorService)
        exporter = ctx.container.resolve(InspectionReportExporter)

        model = catalog_repo.upsert_model(manufacturer_slug="samsung", name="Galaxy S23")
        catalog_repo.upsert_variant(
            device_model_id=model.id,
            model_number="SM-S911B",
            region="Global",
        )

        # 1. Verified low-risk purchase
        pass_report = inspector.inspect(
            PrePurchaseInspectionInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                model_variant="SM-S911B",
                diagnostic_info={"battery": "95%"},
                google_account_removed_by_seller=True,
                oem_account_restriction_clear=True,
                enterprise_enrollment_clear=True,
                sim_carrier_compatible=True,
                ownership_documents=["Original Retail Invoice"],
            )
        )
        assert pass_report.exact_model_verified is True
        assert pass_report.variant_identified is True
        assert pass_report.overall_recommendation == "PASS_LOW_RISK"
        assert "samsung.com" in pass_report.warranty_information.lower()

        # 2. High-risk enterprise-enrolled device
        risk_report = inspector.inspect(
            PrePurchaseInspectionInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                model_variant="SM-S911B",
                enterprise_enrollment_clear=False,
            )
        )
        assert risk_report.overall_recommendation == "DO_NOT_PURCHASE_RISK"

        # 3. Unknown device -> HOLD_VERIFY_PENDING
        unknown_report = inspector.inspect(
            PrePurchaseInspectionInput(
                manufacturer="Samsung",
                exact_model="Unknown Model",
                model_variant="SM-UNKNOWN",
            )
        )
        assert unknown_report.variant_identified is False
        assert unknown_report.oem_restriction_status == "UNKNOWN"
        assert unknown_report.overall_recommendation == "HOLD_VERIFY_PENDING"

        # 4. Export PDF, HTML, TXT, JSON
        pdf_p = exporter.export_pre_purchase_pdf(pass_report, tmp_path / "ppi.pdf")
        html_p = exporter.export_pre_purchase_html(pass_report, tmp_path / "ppi.html")
        txt_p = exporter.export_pre_purchase_txt(pass_report, tmp_path / "ppi.txt")
        json_p = exporter.export_pre_purchase_json(pass_report, tmp_path / "ppi.json")

        assert pdf_p.read_bytes().startswith(b"%PDF-1.4")
        assert "<html" in html_p.read_text(encoding="utf-8")
        assert "PASS_LOW_RISK" in txt_p.read_text(encoding="utf-8")
        assert json.loads(json_p.read_text(encoding="utf-8"))["overall_recommendation"] == "PASS_LOW_RISK"
    finally:
        ctx.shutdown()


def test_recovery_verification_requires_all_4_confirmations_never_seller_contact_alone(
    isolated_settings: AppSettings,
    tmp_path: Path,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        verifier = ctx.container.resolve(RecoveryVerificationService)
        exporter = ctx.container.resolve(InspectionReportExporter)

        # Seller contact alone must NEVER mark RECOVERED
        with pytest.raises(MobileHeroError) as exc_seller:
            verifier.verify_recovery(
                "CASE-001",
                RecoveryVerificationChecklist(
                    seller_contacted_only=True,
                    evidence_notes="Seller said they will check later.",
                ),
                requested_status=VerifiedCaseStatus.RECOVERED,
            )
        assert exc_seller.value.code == "MHT_RECOVERY_VERIFICATION_INCOMPLETE"

        # Missing any of the 4 confirmations must block RECOVERED
        with pytest.raises(MobileHeroError):
            verifier.verify_recovery(
                "CASE-001",
                RecoveryVerificationChecklist(
                    initial_setup_completed=True,
                    previous_account_not_requested=True,
                    buyer_can_use_own_account=False,
                    normal_functions_accessible=True,
                    evidence_notes="Partial check.",
                ),
                requested_status=VerifiedCaseStatus.RECOVERED,
            )

        # Non-RECOVERED intermediate status allowed cleanly
        pending = verifier.verify_recovery(
            "CASE-001",
            RecoveryVerificationChecklist(seller_contacted_only=True),
            requested_status=VerifiedCaseStatus.WAITING_FOR_SELLER,
        )
        assert pending.status == VerifiedCaseStatus.WAITING_FOR_SELLER
        assert pending.verified_recovered is False

        # All 4 confirmations + evidence -> RECOVERED
        verified = verifier.verify_recovery(
            "CASE-001",
            RecoveryVerificationChecklist(
                initial_setup_completed=True,
                previous_account_not_requested=True,
                buyer_can_use_own_account=True,
                normal_functions_accessible=True,
                evidence_notes="Buyer signed in with own Google account; calls/Wi-Fi verified.",
            ),
            requested_status=VerifiedCaseStatus.RECOVERED,
        )
        assert verified.status == VerifiedCaseStatus.RECOVERED
        assert verified.verified_recovered is True

        # Export all 4 formats
        assert exporter.export_verification_pdf(verified, tmp_path / "v.pdf").read_bytes().startswith(b"%PDF-1.4")
        assert "<html" in exporter.export_verification_html(verified, tmp_path / "v.html").read_text(encoding="utf-8")
        assert "RECOVERED" in exporter.export_verification_txt(verified, tmp_path / "v.txt").read_text(encoding="utf-8")
        assert json.loads(exporter.export_verification_json(verified, tmp_path / "v.json").read_text(encoding="utf-8"))["verified_recovered"] is True
    finally:
        ctx.shutdown()
