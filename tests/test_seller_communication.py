"""Tests for Used Phone Seller Communication module."""

from __future__ import annotations

from pathlib import Path

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.recovery.seller_communication import (
    SellerCommunicationService,
    SellerMessageTemplate,
)


@pytest.mark.parametrize("template", list(SellerMessageTemplate))
@pytest.mark.parametrize("language", ["en", "ar"])
def test_all_templates_generate_en_and_ar_without_password_requests(
    isolated_settings: AppSettings,
    template: SellerMessageTemplate,
    language: str,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        svc = ctx.container.resolve(SellerCommunicationService)
        msg = svc.generate_message(
            template,
            language=language,
            seller_name="Alex",
            device_label="Samsung Galaxy S23",
            purchase_date="2026-12-01",
            purchase_source="eBay",
        )
        assert msg
        assert "send your password" not in msg.lower()
        if template == SellerMessageTemplate.RECOVERY_REQUEST:
            if language == "en":
                assert "personally resolve account verification" in msg.lower()
                assert "do not share your password" in msg.lower()
            else:
                assert "شخصياً" in msg
    finally:
        ctx.shutdown()


def test_seller_record_encrypted_payment_approval_gate_and_pdf_export(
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
        svc = ctx.container.resolve(SellerCommunicationService)
        seller = svc.create_seller_record(
            seller_name="Jordan Seller",
            phone_or_handle="@jordan_phones",
            email="jordan@example.com",
            purchase_source="Swappa",
            purchase_date="2026-12-05",
            case_notes="Initial inquiry sent.",
        )
        svc.update_case_notes(seller.id, "Seller acknowledged receipt.")

        # Attach encrypted payment proof
        proof = tmp_path / "bank_transfer.txt"
        proof.write_bytes(b"TXN-774411 - Amount: $420")
        ev = svc.attach_payment_evidence(seller.id, proof, notes="Bank transfer confirmation")
        assert ev.is_encrypted is True
        assert b"TXN-774411" not in Path(ev.encrypted_path).read_bytes()

        # Draft message cannot be marked sent without explicit user approval
        body = svc.generate_message(
            SellerMessageTemplate.RECOVERY_REQUEST,
            language="en",
            seller_name=seller.seller_name,
            device_label="Pixel 8",
            purchase_date=seller.purchase_date,
            purchase_source=seller.purchase_source,
        )
        draft = svc.save_draft_message(
            seller_contact_id=seller.id,
            template_type=SellerMessageTemplate.RECOVERY_REQUEST,
            language="en",
            message_body=body,
        )
        assert draft.user_approved is False
        assert draft.delivery_status == "DRAFT"

        with pytest.raises(MobileHeroError) as exc_info:
            svc.approve_and_mark_sent(draft.id, user_approved=False)
        assert exc_info.value.code == "MHT_USER_APPROVAL_REQUIRED"

        sent = svc.approve_and_mark_sent(draft.id, user_approved=True)
        assert sent.user_approved is True
        assert sent.delivery_status == "SENT_BY_USER"

        # Export PDF report
        pdf_path = svc.export_case_pdf(seller.id, tmp_path / "reports" / "seller_case.pdf")
        assert pdf_path.exists()
        pdf_bytes = pdf_path.read_bytes()
        assert pdf_bytes.startswith(b"%PDF-1.4")
        assert b"Jordan Seller" in pdf_bytes
    finally:
        ctx.shutdown()
