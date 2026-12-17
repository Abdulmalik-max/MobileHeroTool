"""Pydantic models for the Used Device Recovery Center."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from mobileherotool.domain.statuses import (
    LockType,
    RecoveryCaseStatus,
    SellerRecoveryScenario,
)


class RecoveryCaseCreate(BaseModel):
    """Input payload for creating a new second-hand device recovery case."""

    manufacturer: str = "Unknown"
    model: str = "Unknown"
    model_code: str = ""
    android_version: str = ""
    purchase_date: str = ""
    purchase_platform: str = ""
    seller_contact_status: str = "NOT_CONTACTED"
    seller_notes: str = ""
    lock_type: LockType = LockType.UNKNOWN
    lock_screen_message: str = ""
    evidence_summary: str = ""


class RecoveryDocumentInfo(BaseModel):
    """DTO for an encrypted supporting document."""

    id: str
    original_filename: str
    document_type: str
    encrypted_path: str
    is_encrypted: bool
    sha256_hash: str
    size_bytes: int
    created_at: datetime


class RecoveryCaseEventInfo(BaseModel):
    """DTO for a recovery case history event."""

    id: str
    event_type: str
    actor: str
    summary: str
    status_snapshot: str
    created_at: datetime


class RecoveryCaseDetail(BaseModel):
    """Complete recovery case view including documents and chronological history."""

    id: str
    case_code: str
    manufacturer: str
    model: str
    model_code: str
    android_version: str
    purchase_date: str
    purchase_platform: str
    seller_contact_status: str
    seller_notes: str
    lock_type: LockType
    lock_screen_message: str
    evidence_summary: str
    recovery_status: RecoveryCaseStatus
    progress_percent: int
    final_outcome: str
    created_at: datetime
    updated_at: datetime
    documents: list[RecoveryDocumentInfo] = Field(default_factory=list)
    events: list[RecoveryCaseEventInfo] = Field(default_factory=list)


class PreviousOwnerGuidance(BaseModel):
    """Bilingual structured guidance for a previous-owner recovery scenario."""

    scenario: SellerRecoveryScenario
    language: str
    title: str
    seller_actions: list[str]
    official_google_recovery: str
    android_settings_removal: str
    proper_factory_reset: str
    manufacturer_guidance: str
    security_notice: str
