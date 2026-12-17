"""SQLAlchemy repository for Used Device Recovery Center cases, documents, and events."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.orm import selectinload

from mobileherotool.db.recovery_models import (
    RecoveryCaseEventRecord,
    RecoveryCaseRecord,
    RecoveryDocumentRecord,
)
from mobileherotool.db.session import DatabaseManager
from mobileherotool.domain.statuses import LockType, RecoveryCaseStatus
from mobileherotool.recovery.models import (
    RecoveryCaseCreate,
    RecoveryCaseDetail,
    RecoveryCaseEventInfo,
    RecoveryDocumentInfo,
)


def _generate_case_code() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"RC-{date_part}-{suffix}"


def _to_detail(rec: RecoveryCaseRecord) -> RecoveryCaseDetail:
    return RecoveryCaseDetail(
        id=rec.id,
        case_code=rec.case_code,
        manufacturer=rec.manufacturer,
        model=rec.model,
        model_code=rec.model_code,
        android_version=rec.android_version,
        purchase_date=rec.purchase_date,
        purchase_platform=rec.purchase_platform,
        seller_contact_status=rec.seller_contact_status,
        seller_notes=rec.seller_notes,
        lock_type=LockType(rec.lock_type),
        lock_screen_message=rec.lock_screen_message,
        evidence_summary=rec.evidence_summary,
        recovery_status=RecoveryCaseStatus(rec.recovery_status),
        progress_percent=rec.progress_percent,
        final_outcome=rec.final_outcome,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
        documents=[
            RecoveryDocumentInfo(
                id=d.id,
                original_filename=d.original_filename,
                document_type=d.document_type,
                encrypted_path=d.encrypted_path,
                is_encrypted=d.is_encrypted,
                sha256_hash=d.sha256_hash,
                size_bytes=d.size_bytes,
                created_at=d.created_at,
            )
            for d in rec.documents
        ],
        events=[
            RecoveryCaseEventInfo(
                id=e.id,
                event_type=e.event_type,
                actor=e.actor,
                summary=e.summary,
                status_snapshot=e.status_snapshot,
                created_at=e.created_at,
            )
            for e in sorted(rec.events, key=lambda x: x.created_at, reverse=True)
        ],
    )


class SqlAlchemyRecoveryCaseRepository:
    """Persists recovery cases, encrypted document metadata, and case history."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def create(self, payload: RecoveryCaseCreate) -> RecoveryCaseDetail:
        """Create a new recovery case and initial CASE_CREATED event."""
        with self._db.session_scope() as session:
            rec = RecoveryCaseRecord(
                case_code=_generate_case_code(),
                manufacturer=payload.manufacturer.strip() or "Unknown",
                model=payload.model.strip() or "Unknown",
                model_code=payload.model_code.strip(),
                android_version=payload.android_version.strip(),
                purchase_date=payload.purchase_date.strip(),
                purchase_platform=payload.purchase_platform.strip(),
                seller_contact_status=payload.seller_contact_status.strip() or "NOT_CONTACTED",
                seller_notes=payload.seller_notes.strip(),
                lock_type=payload.lock_type.value,
                lock_screen_message=payload.lock_screen_message.strip(),
                evidence_summary=payload.evidence_summary.strip(),
                recovery_status=RecoveryCaseStatus.OPEN.value,
                progress_percent=10,
                final_outcome="PENDING",
            )
            session.add(rec)
            session.flush()
            session.add(
                RecoveryCaseEventRecord(
                    recovery_case_id=rec.id,
                    event_type="CASE_CREATED",
                    actor="user",
                    summary=f"Created recovery case {rec.case_code} for {rec.manufacturer} {rec.model}.",
                    status_snapshot=rec.recovery_status,
                )
            )
            session.flush()
            loaded = session.scalar(
                select(RecoveryCaseRecord)
                .options(
                    selectinload(RecoveryCaseRecord.documents),
                    selectinload(RecoveryCaseRecord.events),
                )
                .where(RecoveryCaseRecord.id == rec.id)
            )
            assert loaded is not None
            return _to_detail(loaded)

    def list_all(self, *, status: RecoveryCaseStatus | None = None) -> list[RecoveryCaseDetail]:
        """List recovery cases ordered newest-first."""
        with self._db.session_scope() as session:
            stmt = (
                select(RecoveryCaseRecord)
                .options(
                    selectinload(RecoveryCaseRecord.documents),
                    selectinload(RecoveryCaseRecord.events),
                )
                .order_by(desc(RecoveryCaseRecord.created_at))
            )
            if status is not None:
                stmt = stmt.where(RecoveryCaseRecord.recovery_status == status.value)
            return [_to_detail(r) for r in session.scalars(stmt).all()]

    def get_by_id(self, case_id: str) -> RecoveryCaseDetail | None:
        """Fetch a single recovery case by UUID."""
        with self._db.session_scope() as session:
            stmt = (
                select(RecoveryCaseRecord)
                .options(
                    selectinload(RecoveryCaseRecord.documents),
                    selectinload(RecoveryCaseRecord.events),
                )
                .where(RecoveryCaseRecord.id == case_id)
            )
            rec = session.scalar(stmt)
            return _to_detail(rec) if rec else None

    def update_fields(
        self,
        case_id: str,
        *,
        event_type: str = "CASE_UPDATED",
        event_summary: str = "Updated case details.",
        actor: str = "user",
        **fields: object,
    ) -> RecoveryCaseDetail:
        """Update allowed fields on a recovery case and append a history event."""
        with self._db.session_scope() as session:
            rec = session.scalar(
                select(RecoveryCaseRecord)
                .options(
                    selectinload(RecoveryCaseRecord.documents),
                    selectinload(RecoveryCaseRecord.events),
                )
                .where(RecoveryCaseRecord.id == case_id)
            )
            if rec is None:
                raise KeyError(f"Recovery case '{case_id}' not found.")

            for key, value in fields.items():
                if hasattr(rec, key) and value is not None:
                    setattr(rec, key, value)

            session.add(
                RecoveryCaseEventRecord(
                    recovery_case_id=rec.id,
                    event_type=event_type,
                    actor=actor,
                    summary=event_summary,
                    status_snapshot=rec.recovery_status,
                )
            )
            session.flush()
            session.refresh(rec)
            return _to_detail(rec)

    def add_document(
        self,
        *,
        case_id: str,
        original_filename: str,
        document_type: str,
        encrypted_path: str,
        sha256_hash: str,
        size_bytes: int,
    ) -> RecoveryCaseDetail:
        """Record an encrypted supporting document on a recovery case."""
        with self._db.session_scope() as session:
            rec = session.scalar(
                select(RecoveryCaseRecord)
                .options(
                    selectinload(RecoveryCaseRecord.documents),
                    selectinload(RecoveryCaseRecord.events),
                )
                .where(RecoveryCaseRecord.id == case_id)
            )
            if rec is None:
                raise KeyError(f"Recovery case '{case_id}' not found.")

            doc = RecoveryDocumentRecord(
                recovery_case_id=rec.id,
                original_filename=original_filename,
                document_type=document_type,
                encrypted_path=encrypted_path,
                is_encrypted=True,
                sha256_hash=sha256_hash,
                size_bytes=size_bytes,
            )
            session.add(doc)
            session.add(
                RecoveryCaseEventRecord(
                    recovery_case_id=rec.id,
                    event_type="DOCUMENT_ATTACHED",
                    actor="user",
                    summary=f"Encrypted document attached: {original_filename} ({document_type}).",
                    status_snapshot=rec.recovery_status,
                )
            )
            session.flush()
            session.refresh(rec)
            return _to_detail(rec)
