"""Complete tests for MobileHeroTool Backup and Restore module."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from mobileherotool.backup.service import BackupCategory, DefaultBackupManager
from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.models import CompatibilityEvaluationInput
from mobileherotool.domain.statuses import CompatibilityStatus, DiagnosticOutcome
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository
from mobileherotool.ui.main_window import MainWindow


def test_encrypted_backup_sha256_export_import_and_unsupported_rejection(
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
        mgr = ctx.container.resolve(DefaultBackupManager)

        # Unsupported backup must never claim success
        with pytest.raises(MobileHeroError) as exc_unsup:
            mgr.create_backup(
                device_id="adb:123",
                device_model="UnknownPhone",
                model_variant="UNK-1",
                category=BackupCategory.AUTHORIZED_PARTITION,
                payload=b"raw-partition",
                is_supported_on_device=False,
            )
        assert exc_unsup.value.code == "MHT_BACKUP_UNSUPPORTED"

        # Supported encrypted backup
        payload = b'{"screen_brightness": 120, "locale": "en-US"}'
        rec = mgr.create_backup(
            device_id="adb:354809104567891",
            device_model="Galaxy S23",
            model_variant="SM-S911B",
            category=BackupCategory.SUPPORTED_SETTINGS,
            payload=payload,
            filename="settings.json",
            is_supported_on_device=True,
            metadata={"android": "14"},
        )
        assert rec.is_encrypted is True
        assert "354809104567891" not in rec.device_id
        assert b"screen_brightness" not in Path(rec.archive_path).read_bytes()
        assert mgr.verify_backup(rec.id) is True

        # Export and re-import
        bundle = mgr.export_backup_bundle(rec.id, tmp_path / "export" / "bkp.mhtbkp")
        assert bundle.exists()
        imported = mgr.import_backup_bundle(bundle)
        assert imported.sha256_hash == rec.sha256_hash
        assert mgr.verify_backup(imported.id) is True
    finally:
        ctx.shutdown()


def test_sensitive_qcn_efs_restore_restrictions_and_identity_protection(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        catalog = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        mgr = ctx.container.resolve(DefaultBackupManager)

        catalog.upsert_chipset(vendor="Qualcomm", name="Snapdragon 8 Gen 2")
        model = catalog.upsert_model(manufacturer_slug="samsung", name="Galaxy S23")
        variant = catalog.upsert_variant(
            device_model_id=model.id,
            model_number="SM-S911B",
            chipset_name="Snapdragon 8 Gen 2",
        )
        catalog.add_firmware_build(
            device_variant_id=variant.id,
            build_number="S911BXXU3",
            android_version_name="14",
        )
        catalog.record_compatibility_with_evidence(
            model_number="SM-S911B",
            operation_code="backup.create",
            connection_mode_code="ADB",
            compatibility_status=CompatibilityStatus.COMPATIBLE.value,
            validation_status="VERIFIED",
            evidence_type="LAB_TEST",
            source="MobileHero Lab",
            summary="Verified authorized recovery backup/restore plan.",
        )

        qcn = mgr.create_backup(
            device_id="adb:SM-S911B",
            device_model="Galaxy S23",
            model_variant="SM-S911B",
            category=BackupCategory.AUTHORIZED_QCN_EFS,
            payload=b"SENSITIVE_QCN_CALIBRATION_DATA",
            filename="efs.qcn",
            is_supported_on_device=True,
        )
        assert qcn.is_sensitive_radio is True

        eval_in = CompatibilityEvaluationInput(
            manufacturer="Samsung",
            exact_model="Galaxy S23",
            variant="SM-S911B",
            chipset="Snapdragon 8 Gen 2",
            android_version="14",
            firmware="S911BXXU3",
            connection_mode="ADB",
            permissions=["device_read", "storage_write"],
            operation_id="backup.create",
        )

        # 1. Identity modification strictly forbidden
        with pytest.raises(MobileHeroError) as exc_id:
            mgr.plan_restore(
                qcn.id,
                eval_in,
                is_authorized_recovery=True,
                restore_params={"imei": "111111111111111"},
            )
        assert exc_id.value.code == "MHT_FORBIDDEN_IDENTITY_WRITE"

        # 2. Sensitive radio restore blocked without authorized recovery flag
        with pytest.raises(MobileHeroError) as exc_res:
            mgr.plan_restore(qcn.id, eval_in, is_authorized_recovery=False)
        assert exc_res.value.code == "MHT_RESTORE_RESTRICTED"

        # 3. Authorized recovery creates restore plan; execution requires explicit confirmation
        plan = mgr.plan_restore(qcn.id, eval_in, is_authorized_recovery=True)
        with pytest.raises(MobileHeroError) as exc_conf:
            mgr.execute_restore_plan(plan.id, user_confirmed=False)
        assert exc_conf.value.code == "MHT_CONFIRM_REQUIRED"

        res = mgr.execute_restore_plan(plan.id, user_confirmed=True)
        assert res.outcome == DiagnosticOutcome.VERIFIED
    finally:
        ctx.shutdown()


def test_backup_restore_ui_workflow(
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

    # Navigate to Backup & Restore (index 10)
    window.sidebar.setCurrentRow(10)
    page = window._backup_page  # noqa: SLF001

    sample = tmp_path / "user_notes.txt"
    sample.write_text("Important device backup file", encoding="utf-8")

    # Select SUPPORTED_FILES (index 1)
    page._category_combo.setCurrentIndex(1)  # noqa: SLF001
    page._device_model_input.setText("Pixel 8")  # noqa: SLF001
    page._variant_input.setText("GKWS6")  # noqa: SLF001
    page.create_file_backup(sample)

    assert page._table.rowCount() == 1  # noqa: SLF001
    page._table.selectRow(0)  # noqa: SLF001
    assert page.verify_selected_backup() is True

    window.close()
