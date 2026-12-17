"""Tests for PreviousOwnerRecoveryService and bilingual PreviousOwnerWizard."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import (
    DiagnosticOutcome,
    RecoveryCaseStatus,
    SellerRecoveryScenario,
)
from mobileherotool.recovery.models import RecoveryCaseCreate
from mobileherotool.recovery.previous_owner_service import PreviousOwnerRecoveryService
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService
from mobileherotool.ui.previous_owner_wizard import PreviousOwnerWizard


@pytest.mark.parametrize("scenario", list(SellerRecoveryScenario))
@pytest.mark.parametrize("language", ["en", "ar"])
def test_all_8_scenarios_have_bilingual_guidance(
    scenario: SellerRecoveryScenario,
    language: str,
) -> None:
    service = PreviousOwnerRecoveryService()
    guidance = service.get_guidance(scenario, manufacturer="Samsung", language=language)
    assert guidance.scenario == scenario
    assert guidance.language == language
    assert guidance.title
    assert len(guidance.seller_actions) >= 1
    assert guidance.official_google_recovery
    assert guidance.android_settings_removal
    assert guidance.proper_factory_reset
    assert "Samsung" in guidance.manufacturer_guidance or "سامسونج" in guidance.manufacturer_guidance
    assert guidance.security_notice


def test_rejects_passwords_and_verification_codes() -> None:
    service = PreviousOwnerRecoveryService()
    with pytest.raises(MobileHeroError):
        service.record_progress(
            scenario=SellerRecoveryScenario.SELLER_HAS_ACCESS,
            seller_status="IN_PROGRESS",
            notes="Seller sent password=MySecret123",
        )
    with pytest.raises(MobileHeroError):
        service.record_progress(
            scenario=SellerRecoveryScenario.SELLER_FORGOT_PASSWORD,
            seller_status="IN_PROGRESS",
            notes="OTP: 482910",
        )


def test_progress_and_final_verification_persist_to_recovery_case(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        recovery = ctx.container.resolve(DefaultRecoveryWorkflowService)
        wizard_svc = ctx.container.resolve(PreviousOwnerRecoveryService)

        case = recovery.create_case(
            RecoveryCaseCreate(manufacturer="Xiaomi", model="Redmi Note 13")
        )
        wizard_svc.record_progress(
            scenario=SellerRecoveryScenario.SELLER_RECENT_PASSWORD_CHANGE,
            seller_status="WAITING_COOLDOWN",
            notes="Seller reset password; waiting 24-72h cooldown.",
            case_id=case.id,
        )

        # Incomplete verification returns UNKNOWN
        assert (
            wizard_svc.verify_final_setup(
                setup_completed=False,
                evidence_summary="",
                case_id=case.id,
            )
            == DiagnosticOutcome.UNKNOWN
        )

        # Verified setup updates case to RESOLVED_VERIFIED (100%)
        assert (
            wizard_svc.verify_final_setup(
                setup_completed=True,
                evidence_summary="Seller removed device remotely; setup completed cleanly.",
                case_id=case.id,
            )
            == DiagnosticOutcome.VERIFIED
        )
        updated = recovery.get_case(case.id)
        assert updated is not None
        assert updated.recovery_status == RecoveryCaseStatus.RESOLVED_VERIFIED
        assert updated.progress_percent == 100
    finally:
        ctx.shutdown()


def test_previous_owner_wizard_ui_bilingual_and_secret_guard(
    qtbot: QtBot,
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        wizard_svc = ctx.container.resolve(PreviousOwnerRecoveryService)
        wizard = PreviousOwnerWizard(wizard_svc, language="en", manufacturer="Samsung")
        qtbot.addWidget(wizard)
        wizard.show()

        assert wizard.layoutDirection() == Qt.LayoutDirection.LeftToRight
        wizard.toggle_language()
        assert wizard.current_language == "ar"
        assert wizard.layoutDirection() == Qt.LayoutDirection.RightToLeft

        wizard.toggle_language()
        assert wizard.current_language == "en"

        # Secret guard blocks saving password in progress notes
        wizard._progress_notes.setPlainText("password=badsecret")  # noqa: SLF001
        assert wizard.save_progress_step() is False
        assert "must never be stored" in wizard._progress_error_lbl.text()  # noqa: SLF001

        # Clean progress + verified setup succeed
        wizard._progress_notes.setPlainText("Seller removed device via Google Account.")  # noqa: SLF001
        assert wizard.save_progress_step() is True
        wizard._verify_chk.setChecked(True)  # noqa: SLF001
        wizard._verify_evidence.setPlainText("Setup wizard completed cleanly.")  # noqa: SLF001
        assert wizard.verify_final_step() == DiagnosticOutcome.VERIFIED

        wizard.close()
    finally:
        ctx.shutdown()
