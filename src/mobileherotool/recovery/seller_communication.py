"""Used Phone Seller Communication service with EN/AR templates, vault, and PDF export."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from sqlalchemy import desc, select
from sqlalchemy.orm import selectinload

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.db.seller_comm_models import (
    SellerCommunicationLogRecord,
    SellerContactRecord,
    SellerPaymentEvidenceRecord,
)
from mobileherotool.db.session import DatabaseManager
from mobileherotool.domain.statuses import DiagnosticOutcome
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.security.document_vault import DocumentVault


class SellerMessageTemplate(StrEnum):
    """Available seller communication templates."""

    RECOVERY_REQUEST = "RECOVERY_REQUEST"
    RETURN_REQUEST = "RETURN_REQUEST"
    REFUND_REQUEST = "REFUND_REQUEST"
    MARKETPLACE_DISPUTE = "MARKETPLACE_DISPUTE"


def _write_simple_pdf(lines: list[str], output_path: Path) -> Path:
    """Write a valid standards-compliant PDF 1.4 document with text lines."""
    target = output_path.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    # Escape PDF literal string characters and encode safely for Helvetica WinAnsi
    def _esc(text: str) -> str:
        ascii_safe = text.encode("latin-1", errors="replace").decode("latin-1")
        return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream_lines = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
    for idx, line in enumerate(lines[:48]):
        if idx == 0:
            stream_lines.append(f"({_esc(line)}) Tj")
        else:
            stream_lines.append(f"T* ({_esc(line)}) Tj")
    stream_lines.append("ET")
    stream_bytes = "\n".join(stream_lines).encode("latin-1")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    target.write_bytes(bytes(out))
    return target


class SellerCommunicationService:
    """Manages seller records, encrypted payment proofs, EN/AR templates, and PDF export."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        vault: DocumentVault,
        audit_repository: SqlAlchemyAuditLogRepository,
    ) -> None:
        self._db = db_manager
        self._vault = vault
        self._audit = audit_repository

    def create_seller_record(
        self,
        *,
        seller_name: str,
        phone_or_handle: str = "",
        email: str = "",
        purchase_source: str = "",
        purchase_date: str = "",
        case_notes: str = "",
        recovery_case_id: str | None = None,
    ) -> SellerContactRecord:
        with self._db.session_scope() as session:
            rec = SellerContactRecord(
                recovery_case_id=recovery_case_id,
                seller_name=seller_name.strip(),
                phone_or_handle=phone_or_handle.strip(),
                email=email.strip(),
                purchase_source=purchase_source.strip(),
                purchase_date=purchase_date.strip(),
                case_notes=case_notes.strip(),
            )
            session.add(rec)
            session.flush()
            session.refresh(rec)
            return rec

    def get_seller_record(self, seller_contact_id: str) -> SellerContactRecord | None:
        with self._db.session_scope() as session:
            stmt = (
                select(SellerContactRecord)
                .options(
                    selectinload(SellerContactRecord.payment_evidences),
                    selectinload(SellerContactRecord.communications),
                )
                .where(SellerContactRecord.id == seller_contact_id)
            )
            rec = session.scalar(stmt)
            if rec is not None:
                session.expunge(rec)
            return rec

    def update_case_notes(self, seller_contact_id: str, notes: str) -> SellerContactRecord:
        with self._db.session_scope() as session:
            rec = session.scalar(
                select(SellerContactRecord).where(SellerContactRecord.id == seller_contact_id)
            )
            if rec is None:
                raise KeyError(f"Seller contact '{seller_contact_id}' not found.")
            rec.case_notes = notes.strip()
            session.flush()
            session.refresh(rec)
            return rec

    def attach_payment_evidence(
        self,
        seller_contact_id: str,
        source_file: Path,
        *,
        notes: str = "",
    ) -> SellerPaymentEvidenceRecord:
        """Encrypt and attach payment proof using DocumentVault."""
        stored = self._vault.store_encrypted(f"seller-{seller_contact_id}", source_file)
        with self._db.session_scope() as session:
            rec = SellerPaymentEvidenceRecord(
                seller_contact_id=seller_contact_id,
                original_filename=stored.original_filename,
                encrypted_path=str(stored.encrypted_path),
                is_encrypted=True,
                sha256_hash=stored.sha256_hash,
                size_bytes=stored.size_bytes,
                notes=notes.strip(),
            )
            session.add(rec)
            session.flush()
            session.refresh(rec)

        self._audit.record(
            event_type="SELLER_PAYMENT_EVIDENCE_ATTACHED",
            actor="user",
            target=seller_contact_id,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"encrypted": True, "filename": stored.original_filename},
        )
        return rec

    def generate_message(
        self,
        template_type: SellerMessageTemplate,
        *,
        language: str = "en",
        seller_name: str = "",
        device_label: str = "Android device",
        purchase_date: str = "",
        purchase_source: str = "",
    ) -> str:
        """Generate a professional English or Arabic seller communication message."""
        lang = "ar" if language == "ar" else "en"
        greeting_en = f"Hello {seller_name or 'Seller'},"
        greeting_ar = f"مرحباً {seller_name or 'البائع الكريم'}،"
        ref_en = (
            f"regarding the {device_label} purchased on {purchase_date or 'N/A'} "
            f"via {purchase_source or 'our transaction'}"
        )
        ref_ar = (
            f"بخصوص جهاز {device_label} الذي تم شراؤه بتاريخ {purchase_date or 'غير محدد'} "
            f"عبر {purchase_source or 'عملية البيع'}"
        )

        if template_type == SellerMessageTemplate.RECOVERY_REQUEST:
            if lang == "ar":
                return (
                    f"{greeting_ar}\n\n"
                    f"{ref_ar}، يطلب الجهاز حالياً التحقق من الحساب السابق (FRP / حساب الشركة المصنعة).\n"
                    "يجب على المالك السابق شخصياً إتمام التحقق من الحساب وإزالة حساباته من الجهاز "
                    "عبر myaccount.google.com/device-activity أو حساب الشركة المصنعة.\n"
                    "ملاحظة مهمة: يُرجى عدم مشاركة كلمة المرور أو رموز التحقق الخاصة بك أبداً."
                )
            return (
                f"{greeting_en}\n\n"
                f"Writing {ref_en}. The device is currently requesting previous-owner account verification.\n"
                "As the previous owner, you must personally resolve account verification and remove your "
                "accounts from the device (for example via myaccount.google.com/device-activity or your OEM portal).\n"
                "Please do not share your password or verification codes."
            )

        if template_type == SellerMessageTemplate.RETURN_REQUEST:
            if lang == "ar":
                return (
                    f"{greeting_ar}\n\n"
                    f"{ref_ar}، نظراً لبقاء قفل الحساب السابق على الجهاز، أطلب رسمياً إرجاع الجهاز "
                    "وفق شروط البيع المتفق عليها."
                )
            return (
                f"{greeting_en}\n\n"
                f"Writing {ref_en}. Because the device remains locked to the previous owner's account, "
                "I am formally requesting to return the device."
            )

        if template_type == SellerMessageTemplate.REFUND_REQUEST:
            if lang == "ar":
                return (
                    f"{greeting_ar}\n\n"
                    f"{ref_ar}، أرفق إثبات الدفع وأطلب استرداد المبلغ كاملاً لتعذر استخدام الجهاز بسبب قفل الحساب."
                )
            return (
                f"{greeting_en}\n\n"
                f"Writing {ref_en}. With payment evidence on file, I am requesting a full refund "
                "as the device cannot be activated due to an active account lock."
            )

        # MARKETPLACE_DISPUTE
        if lang == "ar":
            return (
                f"ملخص نزاع منصة الشراء ({purchase_source or 'المنصة'}):\n"
                f"الجهاز: {device_label} | تاريخ الشراء: {purchase_date or 'غير محدد'}.\n"
                "الجهاز مقفل بحساب المالك السابق ولم يتم تحريره رغم التواصل مع البائع."
            )
        return (
            f"Marketplace Buyer Protection Dispute Summary ({purchase_source or 'Marketplace'}):\n"
            f"Device: {device_label} | Purchase Date: {purchase_date or 'N/A'}.\n"
            "The device is locked to the previous owner's account and remains unusable."
        )

    def save_draft_message(
        self,
        *,
        seller_contact_id: str,
        template_type: SellerMessageTemplate,
        language: str,
        message_body: str,
    ) -> SellerCommunicationLogRecord:
        """Save a message as DRAFT (never sent automatically)."""
        with self._db.session_scope() as session:
            log = SellerCommunicationLogRecord(
                seller_contact_id=seller_contact_id,
                template_type=template_type.value,
                language="ar" if language == "ar" else "en",
                message_body=message_body,
                user_approved=False,
                delivery_status="DRAFT",
            )
            session.add(log)
            session.flush()
            session.refresh(log)
            return log

    def approve_and_mark_sent(
        self,
        message_id: str,
        *,
        user_approved: bool,
    ) -> SellerCommunicationLogRecord:
        """Mark a message as approved and sent ONLY with explicit user approval."""
        if not user_approved:
            raise MobileHeroError(
                "Messages cannot be sent without explicit user approval.",
                code="MHT_USER_APPROVAL_REQUIRED",
            )

        with self._db.session_scope() as session:
            log = session.scalar(
                select(SellerCommunicationLogRecord).where(
                    SellerCommunicationLogRecord.id == message_id
                )
            )
            if log is None:
                raise KeyError(f"Communication message '{message_id}' not found.")
            log.user_approved = True
            log.delivery_status = "SENT_BY_USER"
            session.flush()
            session.refresh(log)

        self._audit.record(
            event_type="SELLER_MESSAGE_APPROVED",
            actor="user",
            target=message_id,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"delivery_status": "SENT_BY_USER"},
        )
        return log

    def list_communications(self, seller_contact_id: str) -> list[SellerCommunicationLogRecord]:
        with self._db.session_scope() as session:
            stmt = (
                select(SellerCommunicationLogRecord)
                .where(SellerCommunicationLogRecord.seller_contact_id == seller_contact_id)
                .order_by(desc(SellerCommunicationLogRecord.created_at))
            )
            return list(session.scalars(stmt).all())

    def export_case_pdf(self, seller_contact_id: str, output_path: Path) -> Path:
        """Export seller contact, encrypted payment proofs, notes, and history to PDF."""
        rec = self.get_seller_record(seller_contact_id)
        if rec is None:
            raise KeyError(f"Seller contact '{seller_contact_id}' not found.")

        lines = [
            "MobileHeroTool - Seller Communication & Dispute Case Report",
            "------------------------------------------------------------",
            f"Seller Name: {rec.seller_name}",
            f"Contact: {rec.phone_or_handle} | Email: {rec.email}",
            f"Purchase Source: {rec.purchase_source} | Date: {rec.purchase_date}",
            f"Case Notes: {rec.case_notes}",
            "",
            f"Encrypted Payment Evidence ({len(rec.payment_evidences)}):",
        ]
        for ev in rec.payment_evidences:
            lines.append(
                f"  - {ev.original_filename} (Encrypted={ev.is_encrypted}, SHA256={ev.sha256_hash[:16]}...)"
            )
        lines.append("")
        lines.append(f"Communication History ({len(rec.communications)}):")
        for msg in rec.communications:
            lines.append(
                f"  - [{msg.template_type} | {msg.language} | {msg.delivery_status}]"
            )
        return _write_simple_pdf(lines, output_path)
