"""Enterprise Device Recovery service with admin permission verification and audit logs."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.core.logging_setup import mask_sensitive_text
from mobileherotool.db.enterprise_models import (
    EnterpriseAdminRecord,
    EnterpriseDeviceRecord,
    EnterpriseEnrollmentEventRecord,
    EnterpriseOrganizationRecord,
    EnterpriseReassignmentRecord,
    EnterpriseSupportCaseRecord,
)
from mobileherotool.db.session import DatabaseManager
from mobileherotool.domain.statuses import DiagnosticOutcome
from mobileherotool.enterprise.emm_connector import EMMActionResult, EMMAuthToken, EMMConnector
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository


class EnterpriseRecoveryService:
    """Manages enterprise organizations, admins, ownership, reassignments, and EMM workflows."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        audit_repository: SqlAlchemyAuditLogRepository,
        *,
        emm_connector: EMMConnector | None = None,
    ) -> None:
        self._db = db_manager
        self._audit = audit_repository
        self._emm = emm_connector

    def register_organization(
        self,
        *,
        name: str,
        domain: str,
        emm_provider: str = "AndroidManagementAPI",
        policy_documentation: str = "",
        contact_email: str = "",
    ) -> EnterpriseOrganizationRecord:
        with self._db.session_scope() as session:
            org = EnterpriseOrganizationRecord(
                name=name.strip(),
                domain=domain.strip(),
                emm_provider=emm_provider.strip(),
                policy_documentation=policy_documentation.strip(),
                contact_email=contact_email.strip(),
            )
            session.add(org)
            session.flush()
            session.refresh(org)
            return org

    def register_admin(
        self,
        *,
        organization_id: str,
        full_name: str,
        email: str,
        role: str = "IT_ADMIN",
        permissions: list[str] | None = None,
        is_verified: bool = False,
    ) -> EnterpriseAdminRecord:
        with self._db.session_scope() as session:
            admin = EnterpriseAdminRecord(
                organization_id=organization_id,
                full_name=full_name.strip(),
                email=email.strip(),
                role=role.strip(),
                permissions_json=json.dumps(permissions or []),
                is_verified=is_verified,
            )
            session.add(admin)
            session.flush()
            session.refresh(admin)
            return admin

    def verify_admin_permission(
        self,
        admin_id: str,
        required_permission: str,
    ) -> EnterpriseAdminRecord:
        """Verify that an administrator is verified and holds the required permission."""
        with self._db.session_scope() as session:
            admin = session.scalar(
                select(EnterpriseAdminRecord).where(EnterpriseAdminRecord.id == admin_id)
            )
            if admin is not None:
                session.expunge(admin)

        if admin is None:
            self._audit.record(
                event_type="ENTERPRISE_AUTH_DENIED",
                actor="unknown_admin",
                target=admin_id,
                outcome=DiagnosticOutcome.ERROR,
                details={"reason": "Administrator record not found"},
            )
            raise MobileHeroError(
                "Administrator record not found.",
                code="MHT_ENTERPRISE_UNAUTHORIZED",
            )

        perms = set(json.loads(admin.permissions_json or "[]"))
        if not admin.is_verified or required_permission not in perms:
            self._audit.record(
                event_type="ENTERPRISE_AUTH_DENIED",
                actor=admin.email,
                target=required_permission,
                outcome=DiagnosticOutcome.NOT_APPLICABLE,
                details={
                    "is_verified": admin.is_verified,
                    "required_permission": required_permission,
                },
            )
            raise MobileHeroError(
                f"Administrator '{admin.email}' lacks verified permission '{required_permission}'.",
                code="MHT_ENTERPRISE_UNAUTHORIZED",
            )
        return admin

    def register_device(
        self,
        *,
        organization_id: str,
        asset_tag: str,
        serial_or_imei: str,
        model: str,
        current_assignee: str = "",
        emm_reference: str = "",
    ) -> EnterpriseDeviceRecord:
        masked = mask_sensitive_text(serial_or_imei.strip())
        with self._db.session_scope() as session:
            dev = EnterpriseDeviceRecord(
                organization_id=organization_id,
                asset_tag=asset_tag.strip(),
                serial_or_imei_masked=masked,
                model=model.strip(),
                enrollment_status="ENROLLED",
                current_assignee=current_assignee.strip(),
            )
            session.add(dev)
            session.flush()
            session.add(
                EnterpriseEnrollmentEventRecord(
                    enterprise_device_id=dev.id,
                    event_type="ENROLLED",
                    emm_reference=emm_reference,
                    details=f"Registered corporate asset {dev.asset_tag} ({dev.model}).",
                )
            )
            session.flush()
            session.refresh(dev)
            return dev

    def reassign_device(
        self,
        *,
        device_id: str,
        admin_id: str,
        new_assignee: str,
        reason: str,
    ) -> EnterpriseReassignmentRecord:
        """Reassign a corporate device after verifying administrator permissions."""
        admin = self.verify_admin_permission(admin_id, "enterprise.device.reassign")
        with self._db.session_scope() as session:
            dev = session.scalar(
                select(EnterpriseDeviceRecord).where(EnterpriseDeviceRecord.id == device_id)
            )
            if dev is None:
                raise KeyError(f"Enterprise device '{device_id}' not found.")
            prev = dev.current_assignee
            dev.current_assignee = new_assignee.strip()
            reassignment = EnterpriseReassignmentRecord(
                enterprise_device_id=dev.id,
                previous_assignee=prev,
                new_assignee=new_assignee.strip(),
                approved_by_admin_id=admin.id,
                reason=reason.strip(),
            )
            session.add(reassignment)
            session.flush()
            session.refresh(reassignment)

        self._audit.record(
            event_type="ENTERPRISE_DEVICE_REASSIGNED",
            actor=admin.email,
            target=device_id,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"new_assignee": new_assignee.strip()},
        )
        return reassignment

    def release_device_via_emm(
        self,
        *,
        device_id: str,
        admin_id: str,
        auth: EMMAuthToken,
        reason: str,
    ) -> EMMActionResult:
        """Release a managed device via documented EMM API after admin verification."""
        admin = self.verify_admin_permission(admin_id, "enterprise.device.release")
        if self._emm is None:
            raise MobileHeroError(
                "No EMMConnector configured.",
                code="MHT_EMM_NOT_CONFIGURED",
            )

        with self._db.session_scope() as session:
            dev = session.scalar(
                select(EnterpriseDeviceRecord).where(EnterpriseDeviceRecord.id == device_id)
            )
            if dev is None:
                raise KeyError(f"Enterprise device '{device_id}' not found.")
            asset_tag = dev.asset_tag

        result = self._emm.release_managed_device(asset_tag, auth, reason=reason)

        with self._db.session_scope() as session:
            dev = session.scalar(
                select(EnterpriseDeviceRecord).where(EnterpriseDeviceRecord.id == device_id)
            )
            assert dev is not None
            dev.enrollment_status = "RELEASED"
            session.add(
                EnterpriseEnrollmentEventRecord(
                    enterprise_device_id=dev.id,
                    event_type="EMM_RELEASED",
                    emm_reference=result.emm_reference,
                    details=result.message,
                )
            )

        self._audit.record(
            event_type="ENTERPRISE_EMM_RELEASE",
            actor=admin.email,
            target=asset_tag,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"emm_reference": result.emm_reference, "is_mock": result.is_mock},
        )
        return result

    def create_support_case(
        self,
        *,
        organization_id: str,
        device_id: str,
        admin_id: str,
        workflow_type: str,
        notes: str = "",
    ) -> EnterpriseSupportCaseRecord:
        """Open an authorized enterprise support case."""
        admin = self.verify_admin_permission(admin_id, "enterprise.case.manage")
        code = f"ENT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
        with self._db.session_scope() as session:
            case = EnterpriseSupportCaseRecord(
                case_code=code,
                organization_id=organization_id,
                enterprise_device_id=device_id,
                admin_id=admin.id,
                workflow_type=workflow_type.strip(),
                status="OPEN",
                notes=notes.strip(),
            )
            session.add(case)
            session.flush()
            session.refresh(case)

        self._audit.record(
            event_type="ENTERPRISE_CASE_CREATED",
            actor=admin.email,
            target=code,
            outcome=DiagnosticOutcome.VERIFIED,
            details={"workflow_type": workflow_type},
        )
        return case

    def list_enrollment_history(self, device_id: str) -> list[EnterpriseEnrollmentEventRecord]:
        with self._db.session_scope() as session:
            stmt = (
                select(EnterpriseEnrollmentEventRecord)
                .where(EnterpriseEnrollmentEventRecord.enterprise_device_id == device_id)
                .order_by(desc(EnterpriseEnrollmentEventRecord.created_at))
            )
            return list(session.scalars(stmt).all())

    def list_support_cases(self, organization_id: str) -> list[EnterpriseSupportCaseRecord]:
        with self._db.session_scope() as session:
            stmt = (
                select(EnterpriseSupportCaseRecord)
                .where(EnterpriseSupportCaseRecord.organization_id == organization_id)
                .order_by(desc(EnterpriseSupportCaseRecord.created_at))
            )
            return list(session.scalars(stmt).all())
