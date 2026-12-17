"""Integration tests for the Enterprise Device Recovery module."""

from __future__ import annotations

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.enterprise import (
    EMMAuthToken,
    EnterpriseRecoveryService,
    MockEMMConnector,
)
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository


def test_enterprise_recovery_full_authorized_workflow(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        audit_repo = ctx.container.resolve(SqlAlchemyAuditLogRepository)
        mock_emm = MockEMMConnector()
        mock_emm.seed_mock_device("CORP-1001", policy_name="Corp-ZeroTouch")

        service = EnterpriseRecoveryService(
            db_manager=ctx.database_manager,
            audit_repository=audit_repo,
            emm_connector=mock_emm,
        )

        org = service.register_organization(
            name="Acme Logistics",
            domain="acmelogistics.example",
            emm_provider="AndroidManagementAPI",
            policy_documentation="Devices must be released by IT before resale.",
            contact_email="it-support@acmelogistics.example",
        )
        admin = service.register_admin(
            organization_id=org.id,
            full_name="Sara Admin",
            email="sara@acmelogistics.example",
            role="IT_ADMIN",
            permissions=[
                "enterprise.device.reassign",
                "enterprise.device.release",
                "enterprise.case.manage",
            ],
            is_verified=True,
        )
        device = service.register_device(
            organization_id=org.id,
            asset_tag="CORP-1001",
            serial_or_imei="354809104567891",
            model="Pixel 8",
            current_assignee="field-team-1",
            emm_reference="emm-init-01",
        )
        assert "354809104567891" not in device.serial_or_imei_masked

        # Reassign device
        reassigned = service.reassign_device(
            device_id=device.id,
            admin_id=admin.id,
            new_assignee="warehouse-ops",
            reason="Employee offboarding transfer",
        )
        assert reassigned.previous_assignee == "field-team-1"
        assert reassigned.new_assignee == "warehouse-ops"

        # Open enterprise support case
        case = service.create_support_case(
            organization_id=org.id,
            device_id=device.id,
            admin_id=admin.id,
            workflow_type="OFFBOARDING_RELEASE",
            notes="Authorized IT release prior to device retirement.",
        )
        assert case.case_code.startswith("ENT-")
        assert len(service.list_support_cases(org.id)) == 1

        # Authorized EMM release
        token = EMMAuthToken(
            provider="MockAndroidManagementAPI",
            access_token="valid-oauth-token-1234",
            scopes=["androidmanagement"],
        )
        status_before = mock_emm.get_device_enrollment("CORP-1001", token)
        assert status_before.enrolled is True
        assert status_before.is_mock is True

        release_res = service.release_device_via_emm(
            device_id=device.id,
            admin_id=admin.id,
            auth=token,
            reason="Device retired from corporate fleet.",
        )
        assert release_res.success is True
        assert release_res.is_mock is True

        history = service.list_enrollment_history(device.id)
        assert [h.event_type for h in history] == ["EMM_RELEASED", "ENROLLED"]

        # Audit trail recorded all actions
        audits = audit_repo.list_recent(limit=20)
        event_types = {a.event_type for a in audits}
        assert "ENTERPRISE_DEVICE_REASSIGNED" in event_types
        assert "ENTERPRISE_CASE_CREATED" in event_types
        assert "ENTERPRISE_EMM_RELEASE" in event_types
    finally:
        ctx.shutdown()


def test_enterprise_blocks_unverified_admin_and_bypass_attempts(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        audit_repo = ctx.container.resolve(SqlAlchemyAuditLogRepository)
        mock_emm = MockEMMConnector()
        service = EnterpriseRecoveryService(
            db_manager=ctx.database_manager,
            audit_repository=audit_repo,
            emm_connector=mock_emm,
        )
        org = service.register_organization(name="Beta Corp", domain="beta.example")
        unverified_admin = service.register_admin(
            organization_id=org.id,
            full_name="Unverified User",
            email="unverified@beta.example",
            permissions=["enterprise.device.release"],
            is_verified=False,
        )
        verified_admin = service.register_admin(
            organization_id=org.id,
            full_name="Verified Admin",
            email="admin@beta.example",
            permissions=["enterprise.device.release"],
            is_verified=True,
        )
        device = service.register_device(
            organization_id=org.id,
            asset_tag="BETA-01",
            serial_or_imei="990000862471854",
            model="Galaxy A54",
        )
        token = EMMAuthToken(
            provider="MockAndroidManagementAPI",
            access_token="valid-oauth-token-1234",
        )

        # Unverified admin must be blocked
        with pytest.raises(MobileHeroError) as exc_unauth:
            service.release_device_via_emm(
                device_id=device.id,
                admin_id=unverified_admin.id,
                auth=token,
                reason="Retired device",
            )
        assert exc_unauth.value.code == "MHT_ENTERPRISE_UNAUTHORIZED"

        # Bypass attempt must be rejected even for verified admin
        with pytest.raises(MobileHeroError) as exc_policy:
            service.release_device_via_emm(
                device_id=device.id,
                admin_id=verified_admin.id,
                auth=token,
                reason="Attempt frp_bypass on device",
            )
        assert exc_policy.value.code == "MHT_ENTERPRISE_POLICY_VIOLATION"
    finally:
        ctx.shutdown()
