"""Database, encryption vault, workflow, and PySide6 UI tests for Used Device Recovery Center."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import LockType, RecoveryCaseStatus
from mobileherotool.recovery.models import RecoveryCaseCreate
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService
from mobileherotool.ui.main_window import MainWindow


def test_recovery_case_lifecycle_lock_classification_and_encrypted_vault(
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
        service = ctx.container.resolve(DefaultRecoveryWorkflowService)

        case = service.create_case(
            RecoveryCaseCreate(
                manufacturer="Samsung",
                model="Galaxy S23",
                model_code="SM-S911B",
                android_version="14",
                purchase_date="2026-12-01",
                purchase_platform="eBay",
                seller_contact_status="CONTACTED",
                lock_screen_message="This device was reset. To continue, sign in with a Google Account.",
            )
        )
        assert case.case_code.startswith("RC-")
        assert case.lock_type == LockType.FRP_GOOGLE
        assert case.recovery_status == RecoveryCaseStatus.OPEN
        assert case.progress_percent == 10
        assert len(case.events) == 1

        # Attach sensitive purchase receipt and verify encryption on disk
        receipt = tmp_path / "receipt.txt"
        secret_text = b"INVOICE #998811 - Buyer: Test User - Paid $450"
        receipt.write_bytes(secret_text)

        updated = service.attach_document(case.id, receipt, document_type="receipt")
        assert len(updated.documents) == 1
        doc = updated.documents[0]
        assert doc.is_encrypted is True

        enc_bytes = Path(doc.encrypted_path).read_bytes()
        assert b"INVOICE #998811" not in enc_bytes
        assert service.decrypt_document(Path(doc.encrypted_path)) == secret_text

        # Cannot resolve without verified evidence
        with pytest.raises(MobileHeroError):
            service.transition_case(case.id, RecoveryCaseStatus.RESOLVED_VERIFIED)

        # Resolve with verified evidence
        resolved = service.transition_case(
            case.id,
            RecoveryCaseStatus.RESOLVED_VERIFIED,
            final_outcome="Previous owner removed device from Google account.",
            evidence_summary="Verified setup wizard passed without FRP prompt.",
        )
        assert resolved.recovery_status == RecoveryCaseStatus.RESOLVED_VERIFIED
        assert resolved.progress_percent == 100
        assert len(resolved.events) >= 3

        # Guidance & manufacturer support
        guidance = service.get_recovery_guidance(LockType.FRP_GOOGLE)
        assert any("myaccount.google.com" in step for step in guidance)
        assert "Samsung" in service.get_manufacturer_support("Samsung")
    finally:
        ctx.shutdown()


def test_used_device_recovery_ui_workflow(
    qtbot: QtBot,
    isolated_settings: AppSettings,
    tmp_path: Path,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.show()

    # Navigate to Used Device Recovery (index 1)
    window.sidebar.setCurrentRow(1)
    page = window._recovery_page  # noqa: SLF001

    page._mfr_input.setText("Google Pixel")  # noqa: SLF001
    page._model_input.setText("Pixel 8")  # noqa: SLF001
    page._model_code_input.setText("GKWS6")  # noqa: SLF001
    page._android_input.setText("14")  # noqa: SLF001
    page._lock_msg_input.setPlainText("Managed by your organization IT admin")  # noqa: SLF001
    page._evidence_input.setPlainText("Enterprise enrollment screen observed.")  # noqa: SLF001
    page._purchase_date_input.setText("2026-12-10")  # noqa: SLF001
    page._purchase_platform_input.setText("Local Shop")  # noqa: SLF001

    page.classify_current_lock()
    assert page._lock_type_combo.currentData() == LockType.MDM_ENTERPRISE  # noqa: SLF001

    page.save_current_case()
    assert page._case_list.count() == 1  # noqa: SLF001
    assert page._progress_bar.value() == 10  # noqa: SLF001

    proof = tmp_path / "shop_invoice.pdf"
    proof.write_bytes(b"%PDF-1.4 mock invoice")
    page.attach_document_path(proof)
    assert page._docs_table.rowCount() == 1  # noqa: SLF001
    assert page._history_table.rowCount() >= 2  # noqa: SLF001

    window.close()
