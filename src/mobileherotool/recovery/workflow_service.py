"""Used Device Recovery Center workflow service."""

from __future__ import annotations

from pathlib import Path

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import DiagnosticOutcome, LockType, RecoveryCaseStatus
from mobileherotool.recovery.knowledge_base import ManufacturerKnowledgeBase
from mobileherotool.recovery.models import RecoveryCaseCreate, RecoveryCaseDetail
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.repositories.recovery_repository import SqlAlchemyRecoveryCaseRepository
from mobileherotool.security.document_vault import DocumentVault

STATUS_PROGRESS_MAP: dict[RecoveryCaseStatus, int] = {
    RecoveryCaseStatus.OPEN: 10,
    RecoveryCaseStatus.OWNERSHIP_PENDING: 30,
    RecoveryCaseStatus.OWNERSHIP_VERIFIED: 50,
    RecoveryCaseStatus.GUIDANCE_IN_PROGRESS: 70,
    RecoveryCaseStatus.OEM_ESCALATED: 85,
    RecoveryCaseStatus.RESOLVED_VERIFIED: 100,
    RecoveryCaseStatus.CLOSED_UNRESOLVED: 100,
}

MANUFACTURER_SUPPORT_CHANNELS: dict[str, str] = {
    "samsung": "Samsung Support / Authorized Service Center (bring original purchase receipt & ID).",
    "google pixel": "Google Pixel Support — official proof-of-purchase verification.",
    "xiaomi": "Xiaomi / Mi Account Support — official ownership & Mi Account appeal portal.",
    "redmi": "Xiaomi / Mi Account Support — official ownership & Mi Account appeal portal.",
    "poco": "Xiaomi / Mi Account Support — official ownership & Mi Account appeal portal.",
    "huawei": "Huawei Customer Service — official Huawei ID proof-of-purchase workflow.",
    "honor": "Honor Support — official Honor ID ownership verification.",
    "oppo": "OPPO Service Center — official HeyTap / ColorOS ownership verification.",
    "realme": "Realme Service Center — official ownership verification.",
    "vivo": "Vivo Service Center — official Vivo account ownership verification.",
    "oneplus": "OnePlus Support — official proof-of-purchase verification.",
    "motorola": "Motorola Support — official Lenovo/Motorola service workflow.",
}


class DefaultRecoveryWorkflowService:
    """Manages second-hand Android recovery cases, encrypted docs, and authorized guidance."""

    def __init__(
        self,
        repository: SqlAlchemyRecoveryCaseRepository,
        vault: DocumentVault,
        audit_repository: SqlAlchemyAuditLogRepository,
        *,
        knowledge_base: ManufacturerKnowledgeBase | None = None,
    ) -> None:
        self._repo = repository
        self._vault = vault
        self._audit = audit_repository
        self._kb = knowledge_base

    def create_case(self, payload: RecoveryCaseCreate) -> RecoveryCaseDetail:
        """Create a new recovery case and record an audit log."""
        if payload.lock_type == LockType.UNKNOWN and (
            payload.lock_screen_message or payload.evidence_summary
        ):
            classified = self.classify_lock(
                payload.lock_screen_message,
                payload.evidence_summary,
            )
            payload = payload.model_copy(update={"lock_type": classified})

        case = self._repo.create(payload)
        self._audit.record(
            event_type="RECOVERY_CASE_CREATED",
            actor="user",
            target=case.case_code,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"manufacturer": case.manufacturer, "model": case.model},
        )
        return case

    def list_cases(self, *, status: RecoveryCaseStatus | None = None) -> list[RecoveryCaseDetail]:
        return self._repo.list_all(status=status)

    def get_case(self, case_id: str) -> RecoveryCaseDetail | None:
        return self._repo.get_by_id(case_id)

    def classify_lock(self, lock_screen_message: str, evidence_summary: str = "") -> LockType:
        """Evidence-based lock classification from observed screen text & diagnostics."""
        text = f"{lock_screen_message} {evidence_summary}".lower().strip()
        if not text:
            return LockType.UNKNOWN

        if any(
            k in text
            for k in (
                "this device was reset",
                "sign in with a google account",
                "verify your account",
                "previously synced",
                "frp",
            )
        ):
            return LockType.FRP_GOOGLE
        if any(
            k in text
            for k in ("mi account", "samsung account", "huawei id", "find my device", "oem lock")
        ):
            return LockType.OEM_ACCOUNT
        if any(
            k in text
            for k in ("managed by your organization", "it admin", "mdm", "enterprise", "work profile")
        ):
            return LockType.MDM_ENTERPRISE
        if any(k in text for k in ("sim network unlock", "carrier lock", "network pin")):
            return LockType.CARRIER_SIM
        if any(k in text for k in ("enter pin", "draw pattern", "screen lock", "enter password")):
            return LockType.SCREEN_LOCK
        return LockType.UNKNOWN

    def update_case_details(
        self,
        case_id: str,
        *,
        manufacturer: str | None = None,
        model: str | None = None,
        model_code: str | None = None,
        android_version: str | None = None,
        purchase_date: str | None = None,
        purchase_platform: str | None = None,
        seller_contact_status: str | None = None,
        seller_notes: str | None = None,
        lock_type: LockType | None = None,
        lock_screen_message: str | None = None,
        evidence_summary: str | None = None,
    ) -> RecoveryCaseDetail:
        """Update case fields and log a history event."""
        updates: dict[str, object] = {}
        for key, val in {
            "manufacturer": manufacturer,
            "model": model,
            "model_code": model_code,
            "android_version": android_version,
            "purchase_date": purchase_date,
            "purchase_platform": purchase_platform,
            "seller_contact_status": seller_contact_status,
            "seller_notes": seller_notes,
            "lock_screen_message": lock_screen_message,
            "evidence_summary": evidence_summary,
        }.items():
            if val is not None:
                updates[key] = val
        if lock_type is not None:
            updates["lock_type"] = lock_type.value

        return self._repo.update_fields(
            case_id,
            event_type="CASE_UPDATED",
            event_summary="Updated device, purchase, seller, or lock classification details.",
            **updates,
        )

    def attach_document(
        self,
        case_id: str,
        source_file: Path,
        *,
        document_type: str = "receipt",
    ) -> RecoveryCaseDetail:
        """Encrypt and attach a supporting purchase/ownership document to a case."""
        stored = self._vault.store_encrypted(case_id, source_file)
        updated = self._repo.add_document(
            case_id=case_id,
            original_filename=stored.original_filename,
            document_type=document_type,
            encrypted_path=str(stored.encrypted_path),
            sha256_hash=stored.sha256_hash,
            size_bytes=stored.size_bytes,
        )
        self._audit.record(
            event_type="RECOVERY_DOCUMENT_ATTACHED",
            actor="user",
            target=updated.case_code,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"document_type": document_type, "encrypted": True},
        )
        return updated

    def decrypt_document(self, encrypted_path: Path) -> bytes:
        """Decrypt an attached document from the vault."""
        return self._vault.read_decrypted(encrypted_path)

    def transition_case(
        self,
        case_id: str,
        new_status: RecoveryCaseStatus,
        *,
        final_outcome: str | None = None,
        evidence_summary: str | None = None,
    ) -> RecoveryCaseDetail:
        """Advance case status, enforcing verified evidence before RESOLVED_VERIFIED."""
        existing = self._repo.get_by_id(case_id)
        if existing is None:
            raise KeyError(f"Recovery case '{case_id}' not found.")

        effective_evidence = (
            evidence_summary.strip()
            if evidence_summary is not None
            else existing.evidence_summary
        )
        if new_status == RecoveryCaseStatus.RESOLVED_VERIFIED and not effective_evidence:
            raise MobileHeroError(
                "Cannot mark case RESOLVED_VERIFIED without verified evidence.",
                code="MHT_RECOVERY_EVIDENCE_REQUIRED",
            )

        progress = STATUS_PROGRESS_MAP[new_status]
        updates: dict[str, object] = {
            "recovery_status": new_status.value,
            "progress_percent": progress,
        }
        if evidence_summary is not None:
            updates["evidence_summary"] = effective_evidence
        if final_outcome is not None:
            updates["final_outcome"] = final_outcome.strip()

        updated = self._repo.update_fields(
            case_id,
            event_type="STATUS_TRANSITION",
            event_summary=f"Status changed to {new_status.value} ({progress}%).",
            **updates,
        )
        self._audit.record(
            event_type="RECOVERY_STATUS_CHANGED",
            actor="user",
            target=updated.case_code,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"status": new_status.value, "progress": progress},
        )
        return updated

    def get_recovery_guidance(self, lock_type: LockType) -> list[str]:
        """Return authorized, non-exploit recovery guidance steps."""
        if lock_type == LockType.FRP_GOOGLE:
            return [
                "1. Contact the previous owner/seller to sign out of the Google account or remove the device at myaccount.google.com/device-activity.",
                "2. If you are the original account holder, use https://accounts.google.com/signin/recovery (never share passwords with third-party tools).",
                "3. If bought through a marketplace (e.g., eBay/Amazon/Swappa), open a buyer protection dispute if the seller cannot remove FRP.",
                "4. Present proof of purchase and ID to an authorized OEM service center for official verification.",
            ]
        if lock_type == LockType.OEM_ACCOUNT:
            return [
                "1. Request the previous owner to remove the device from their OEM cloud portal (Samsung Find, Mi Cloud, Huawei Cloud).",
                "2. Prepare invoice/receipt and government ID for an official OEM account appeal.",
            ]
        if lock_type == LockType.MDM_ENTERPRISE:
            return [
                "1. Identify the managing organization shown on the lock screen.",
                "2. Contact the organization's IT administrator to release the device from their MDM/Zero-Touch enrollment.",
                "3. If sold without authorization, return the device to the seller under marketplace buyer protection.",
            ]
        if lock_type == LockType.CARRIER_SIM:
            return [
                "1. Request an official SIM network unlock code from the original carrier.",
            ]
        if lock_type == LockType.SCREEN_LOCK:
            return [
                "1. Verify ownership documentation.",
                "2. Note that factory resetting an Android device with an active Google account triggers FRP; coordinate with the previous owner first.",
            ]
        return [
            "1. Gather lock-screen wording and authorized diagnostic output before classifying.",
            "2. Collect purchase receipt and seller contact records in Ownership Documentation.",
        ]

    def get_manufacturer_support(self, manufacturer: str) -> str:
        """Return official OEM support guidance from the dynamic knowledge base."""
        if self._kb is not None:
            entry = self._kb.get_by_manufacturer(manufacturer)
            if entry is not None:
                freshness = entry.freshness_status()
                return (
                    f"{entry.manufacturer} Official Support: {entry.official_support_url} | "
                    f"Account Recovery: {entry.official_account_recovery_url} | "
                    f"Verified: {entry.last_verified_date.isoformat()} ({freshness})"
                )
        key = manufacturer.strip().lower()
        return MANUFACTURER_SUPPORT_CHANNELS.get(
            key,
            f"Contact {manufacturer or 'the manufacturer'}'s official customer support with your purchase receipt and serial/IMEI proof.",
        )
