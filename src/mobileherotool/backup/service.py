"""MobileHeroTool Backup and Restore management service."""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any

from sqlalchemy import desc, select

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.core.logging_setup import mask_sensitive_text
from mobileherotool.db.backup_models import BackupRecord, RestorePlanRecord
from mobileherotool.db.session import DatabaseManager
from mobileherotool.domain.models import (
    CompatibilityEvaluationInput,
    OperationResult,
)
from mobileherotool.domain.statuses import CompatibilityDecision, DiagnosticOutcome
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.security.document_vault import DocumentVault
from mobileherotool.services.compatibility_engine import CompatibilityEngine

_SENSITIVE_RADIO_CATEGORIES = frozenset({"AUTHORIZED_QCN_EFS", "SUPPORTED_NV_CONFIG"})
_FORBIDDEN_IDENTITY_KEYS = frozenset({"imei", "meid", "imsi", "iccid", "serial"})


class BackupCategory(StrEnum):
    """Supported MobileHeroTool backup categories."""

    SUPPORTED_SETTINGS = "SUPPORTED_SETTINGS"
    SUPPORTED_FILES = "SUPPORTED_FILES"
    APPLICATION = "APPLICATION"
    FIRMWARE_PACKAGE = "FIRMWARE_PACKAGE"
    AUTHORIZED_PARTITION = "AUTHORIZED_PARTITION"
    AUTHORIZED_QCN_EFS = "AUTHORIZED_QCN_EFS"
    SUPPORTED_NV_CONFIG = "SUPPORTED_NV_CONFIG"


def _generate_backup_code() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"BKP-{date_part}-{uuid.uuid4().hex[:6].upper()}"


class DefaultBackupManager:
    """Manages encrypted backups, SHA-256 verification, import/export, and restore planning."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        vault: DocumentVault,
        compatibility_engine: CompatibilityEngine,
        audit_repository: SqlAlchemyAuditLogRepository,
    ) -> None:
        self._db = db_manager
        self._vault = vault
        self._compat = compatibility_engine
        self._audit = audit_repository

    def create_backup(
        self,
        *,
        device_id: str,
        device_model: str,
        model_variant: str,
        category: BackupCategory,
        payload: bytes,
        filename: str = "backup.bin",
        is_supported_on_device: bool,
        metadata: dict[str, Any] | None = None,
    ) -> BackupRecord:
        """Create an encrypted, SHA-256-verified backup. Rejects unsupported backups."""
        masked_id = mask_sensitive_text(device_id)
        if not is_supported_on_device:
            self._audit.record(
                event_type="BACKUP_REJECTED_UNSUPPORTED",
                actor="backup_manager",
                target=masked_id,
                outcome=DiagnosticOutcome.NOT_APPLICABLE,
                details={"category": category.value},
            )
            raise MobileHeroError(
                f"Backup category '{category.value}' is not supported on this device.",
                code="MHT_BACKUP_UNSUPPORTED",
            )

        is_sensitive = category.value in _SENSITIVE_RADIO_CATEGORIES
        stored = self._vault.store_bytes_encrypted(
            f"backup-{uuid.uuid4().hex[:8]}",
            filename,
            payload,
        )
        code = _generate_backup_code()
        with self._db.session_scope() as session:
            rec = BackupRecord(
                backup_code=code,
                device_id=masked_id,
                device_model=device_model.strip() or "Unknown",
                model_variant=model_variant.strip(),
                category=category.value,
                archive_path=str(stored.encrypted_path),
                is_encrypted=True,
                sha256_hash=stored.sha256_hash,
                size_bytes=stored.size_bytes,
                metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
                is_sensitive_radio=is_sensitive,
                outcome=DiagnosticOutcome.VERIFIED.value,
            )
            session.add(rec)
            session.flush()
            session.refresh(rec)

        self._audit.record(
            event_type="BACKUP_CREATED",
            actor="user",
            target=code,
            outcome=DiagnosticOutcome.VERIFIED,
            details={
                "category": category.value,
                "encrypted": True,
                "sensitive_radio": is_sensitive,
                "sha256": stored.sha256_hash[:16],
            },
        )
        return rec

    def verify_backup(self, backup_id: str) -> bool:
        """Decrypt archive and verify SHA-256 matches recorded digest."""
        with self._db.session_scope() as session:
            rec = session.scalar(select(BackupRecord).where(BackupRecord.id == backup_id))
            if rec is None:
                raise KeyError(f"Backup '{backup_id}' not found.")
            archive_path = Path(rec.archive_path)
            expected_hash = rec.sha256_hash

        plaintext = self._vault.read_decrypted(archive_path)
        actual_hash = hashlib.sha256(plaintext).hexdigest()
        return actual_hash == expected_hash

    def list_backups(self, *, device_id: str | None = None) -> list[BackupRecord]:
        with self._db.session_scope() as session:
            stmt = select(BackupRecord).order_by(desc(BackupRecord.created_at))
            if device_id:
                stmt = stmt.where(BackupRecord.device_id == mask_sensitive_text(device_id))
            return list(session.scalars(stmt).all())

    def export_backup_bundle(self, backup_id: str, output_path: Path) -> Path:
        """Export an encrypted backup bundle (.mhtbkp) with metadata and SHA-256."""
        with self._db.session_scope() as session:
            rec = session.scalar(select(BackupRecord).where(BackupRecord.id == backup_id))
            if rec is None:
                raise KeyError(f"Backup '{backup_id}' not found.")
            session.expunge(rec)

        enc_bytes = Path(rec.archive_path).read_bytes()
        bundle = {
            "bundle_version": "1.0",
            "backup_code": rec.backup_code,
            "device_id": rec.device_id,
            "device_model": rec.device_model,
            "model_variant": rec.model_variant,
            "category": rec.category,
            "sha256_hash": rec.sha256_hash,
            "size_bytes": rec.size_bytes,
            "is_sensitive_radio": rec.is_sensitive_radio,
            "metadata": json.loads(rec.metadata_json or "{}"),
            "encrypted_payload_b64": base64.b64encode(enc_bytes).decode("ascii"),
        }
        target = output_path.expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
        return target

    def import_backup_bundle(self, bundle_path: Path) -> BackupRecord:
        """Import an encrypted .mhtbkp bundle and verify integrity."""
        src = bundle_path.expanduser().resolve()
        if not src.exists():
            raise MobileHeroError(f"Backup bundle not found: '{src}'.")
        data = json.loads(src.read_text(encoding="utf-8"))
        enc_bytes = base64.b64decode(data["encrypted_payload_b64"])

        # Decrypt to verify key/integrity and re-store in vault
        dest_dir = (self._vault._vault_dir / f"import-{uuid.uuid4().hex[:8]}").resolve()  # noqa: SLF001
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / f"{uuid.uuid4()}.enc"
        dest_file.write_bytes(enc_bytes)

        plaintext = self._vault.read_decrypted(dest_file)
        if hashlib.sha256(plaintext).hexdigest() != data["sha256_hash"]:
            dest_file.unlink(missing_ok=True)
            raise MobileHeroError(
                "Imported backup failed SHA-256 integrity verification.",
                code="MHT_BACKUP_CORRUPT",
            )

        with self._db.session_scope() as session:
            rec = BackupRecord(
                backup_code=f"{data['backup_code']}-IMP-{uuid.uuid4().hex[:4].upper()}",
                device_id=data["device_id"],
                device_model=data["device_model"],
                model_variant=data["model_variant"],
                category=data["category"],
                archive_path=str(dest_file),
                is_encrypted=True,
                sha256_hash=data["sha256_hash"],
                size_bytes=data["size_bytes"],
                metadata_json=json.dumps(data.get("metadata", {})),
                is_sensitive_radio=bool(data.get("is_sensitive_radio", False)),
                outcome=DiagnosticOutcome.VERIFIED.value,
            )
            session.add(rec)
            session.flush()
            session.refresh(rec)
            return rec

    def plan_restore(
        self,
        backup_id: str,
        target_eval_input: CompatibilityEvaluationInput,
        *,
        is_authorized_recovery: bool,
        restore_params: dict[str, Any] | None = None,
    ) -> RestorePlanRecord:
        """Verify integrity, sensitivity restrictions, and compatibility before planning restore."""
        if restore_params:
            for k in restore_params:
                if any(bad in k.lower() for bad in _FORBIDDEN_IDENTITY_KEYS):
                    raise MobileHeroError(
                        "Restore operations must never alter device identity values (IMEI/MEID/serial).",
                        code="MHT_FORBIDDEN_IDENTITY_WRITE",
                    )

        with self._db.session_scope() as session:
            rec = session.scalar(select(BackupRecord).where(BackupRecord.id == backup_id))
            if rec is None:
                raise KeyError(f"Backup '{backup_id}' not found.")
            session.expunge(rec)

        if not self.verify_backup(backup_id):
            raise MobileHeroError(
                "Backup failed SHA-256 verification; restore aborted.",
                code="MHT_BACKUP_CORRUPT",
            )

        if rec.is_sensitive_radio and not is_authorized_recovery:
            self._audit.record(
                event_type="RESTORE_RESTRICTED_BLOCKED",
                actor="backup_manager",
                target=rec.backup_code,
                outcome=DiagnosticOutcome.NOT_APPLICABLE,
                details={"category": rec.category},
            )
            raise MobileHeroError(
                "Sensitive radio/QCN/EFS/NV restoration is restricted to verified, authorized recovery scenarios.",
                code="MHT_RESTORE_RESTRICTED",
            )

        evaluation = self._compat.evaluate(
            target_eval_input.model_copy(update={"backup_completed": True})
        )
        if not evaluation.is_executable:
            raise MobileHeroError(
                f"Restore compatibility check failed ({evaluation.decision.value}): {evaluation.explanation}",
                code="MHT_RESTORE_INCOMPATIBLE",
            )

        steps = [
            f"1. Verify SHA-256 digest ({rec.sha256_hash[:16]}...) on {rec.backup_code}.",
            f"2. Confirm compatibility decision={evaluation.decision.value} for {rec.model_variant}.",
            f"3. Obtain explicit user confirmation prior to restoring {rec.category}.",
            "4. Preserve all existing device identity values (IMEI/MEID/serial unchanged).",
        ]

        with self._db.session_scope() as session:
            plan = RestorePlanRecord(
                backup_id=rec.id,
                target_device_id=mask_sensitive_text(target_eval_input.variant or "unknown"),
                compatibility_decision=evaluation.decision.value,
                is_authorized_recovery=is_authorized_recovery,
                user_confirmed=False,
                plan_steps_json=json.dumps(steps),
                outcome=DiagnosticOutcome.UNKNOWN.value,
            )
            session.add(plan)
            session.flush()
            session.refresh(plan)
            return plan

    def execute_restore_plan(
        self,
        plan_id: str,
        *,
        user_confirmed: bool,
    ) -> OperationResult:
        """Execute a validated restore plan only after explicit user confirmation."""
        if not user_confirmed:
            raise MobileHeroError(
                "Restoration requires explicit user confirmation.",
                code="MHT_CONFIRM_REQUIRED",
            )

        with self._db.session_scope() as session:
            plan = session.scalar(
                select(RestorePlanRecord).where(RestorePlanRecord.id == plan_id)
            )
            if plan is None:
                raise KeyError(f"Restore plan '{plan_id}' not found.")
            if plan.compatibility_decision not in {
                CompatibilityDecision.SUPPORTED.value,
                CompatibilityDecision.EXPERIMENTAL.value,
            }:
                raise MobileHeroError(
                    "Cannot execute restore plan without compatible decision.",
                    code="MHT_RESTORE_INCOMPATIBLE",
                )
            plan.user_confirmed = True
            plan.outcome = DiagnosticOutcome.VERIFIED.value
            backup_id = plan.backup_id

        self._audit.record(
            event_type="RESTORE_PLAN_CONFIRMED",
            actor="user",
            target=backup_id,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"plan_id": plan_id},
        )
        return OperationResult(
            operation_id="backup.restore",
            outcome=DiagnosticOutcome.VERIFIED,
            message=f"Restore plan {plan_id} confirmed and verified.",
        )
