"""Comprehensive tests for the MobileHeroTool Android device catalog."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import DatabaseError
from mobileherotool.domain.statuses import CompatibilityStatus
from mobileherotool.repositories.catalog_repository import (
    SqlAlchemyDeviceCatalogRepository,
    VariantFilter,
)
from mobileherotool.services.catalog_service import DeviceCatalogService

EXPECTED_MANUFACTURERS = {
    "Samsung",
    "Xiaomi",
    "Redmi",
    "POCO",
    "Google Pixel",
    "Huawei",
    "Honor",
    "OPPO",
    "Realme",
    "Vivo",
    "OnePlus",
    "Motorola",
    "Nokia/HMD",
    "Tecno",
    "Infinix",
    "itel",
    "Lenovo",
    "ZTE",
    "Nubia",
    "Sony",
    "ASUS",
    "Nothing",
    "TCL",
}


def test_all_23_major_manufacturers_seeded_on_bootstrap(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        catalog = ctx.container.resolve(DeviceCatalogService)
        names = {m.name for m in catalog.list_manufacturers()}
        assert EXPECTED_MANUFACTURERS.issubset(names)
    finally:
        ctx.shutdown()


def test_variant_management_search_filtering_and_unknown_devices(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        repo = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        service = ctx.container.resolve(DeviceCatalogService)

        chip = repo.upsert_chipset(
            vendor="Qualcomm",
            name="Snapdragon 8 Gen 2",
            model_code="SM8550",
            architecture="arm64-v8a",
        )
        model = repo.upsert_model(
            manufacturer_slug="samsung",
            name="Galaxy S23",
            codename="dm1q",
            release_year=2023,
        )
        variant = repo.upsert_variant(
            device_model_id=model.id,
            model_number="SM-S911B",
            region="Global",
            chipset_name=chip.name,
        )
        repo.add_hardware_revision(
            device_variant_id=variant.id,
            revision_code="REV1.0",
            board_id="kalama",
        )
        repo.add_firmware_build(
            device_variant_id=variant.id,
            build_number="S911BXXU3BWJM",
            android_version_name="14",
            security_patch="2024-01-01",
            region="EU",
        )

        # Search by model
        models = service.search_models("S23", manufacturer_slug="samsung")
        assert len(models) == 1
        assert models[0].codename == "dm1q"

        # Exact model number lookup
        found = service.find_exact_variant("SM-S911B")
        assert found is not None
        assert found.chipset is not None
        assert found.chipset.name == "Snapdragon 8 Gen 2"

        # Unknown device returns None / UNKNOWN
        assert service.find_exact_variant("UNKNOWN-MODEL-999") is None
        unknown_compat = service.check_variant_compatibility(
            "UNKNOWN-MODEL-999",
            "diag.device_info",
            "ADB",
        )
        assert unknown_compat.status == CompatibilityStatus.UNKNOWN

        # Chipset, Android, and Firmware filtering
        by_chip = service.filter_variants(VariantFilter(chipset_name="Snapdragon 8 Gen 2"))
        assert [v.model_number for v in by_chip] == ["SM-S911B"]

        by_android = service.filter_variants(VariantFilter(android_version="14"))
        assert [v.model_number for v in by_android] == ["SM-S911B"]

        by_fw = service.filter_variants(VariantFilter(firmware_build="BWJM"))
        assert [v.model_number for v in by_fw] == ["SM-S911B"]

        # Delete variant
        assert repo.delete_variant("SM-S911B") is True
        assert service.find_exact_variant("SM-S911B") is None
    finally:
        ctx.shutdown()


def test_compatibility_requires_evidence_and_validation_status(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        repo = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        service = ctx.container.resolve(DeviceCatalogService)

        model = repo.upsert_model(manufacturer_slug="google-pixel", name="Pixel 8")
        repo.upsert_variant(device_model_id=model.id, model_number="GKWS6", region="US")

        # Missing evidence must fail
        with pytest.raises(DatabaseError):
            repo.record_compatibility_with_evidence(
                model_number="GKWS6",
                operation_code="diag.device_info",
                connection_mode_code="ADB",
                compatibility_status=CompatibilityStatus.COMPATIBLE.value,
                validation_status="VERIFIED",
                evidence_type="",
                source="lab",
                summary="",
            )

        # Validated compatibility with evidence
        repo.record_compatibility_with_evidence(
            model_number="GKWS6",
            operation_code="diag.device_info",
            connection_mode_code="ADB",
            compatibility_status=CompatibilityStatus.COMPATIBLE.value,
            validation_status="VERIFIED",
            evidence_type="LAB_TEST",
            source="MobileHero Lab",
            summary="Verified read-only getprop over authorized ADB.",
            verified_by="qa-engineer",
        )
        compat = service.check_variant_compatibility("GKWS6", "diag.device_info", "ADB")
        assert compat.status == CompatibilityStatus.COMPATIBLE
        assert any("LAB_TEST" in r for r in compat.reasons)
    finally:
        ctx.shutdown()


def test_json_csv_import_export_and_database_backup(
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
        repo = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        service = ctx.container.resolve(DeviceCatalogService)

        repo.upsert_chipset(vendor="Google", name="Tensor G3")
        model = repo.upsert_model(manufacturer_slug="google-pixel", name="Pixel 8 Pro")
        variant = repo.upsert_variant(
            device_model_id=model.id,
            model_number="GC3VE",
            region="Global",
            chipset_name="Tensor G3",
        )
        repo.add_firmware_build(
            device_variant_id=variant.id,
            build_number="AP1A.240305.019",
            android_version_name="14",
        )

        json_file = tmp_path / "export" / "catalog.json"
        csv_file = tmp_path / "export" / "catalog.csv"
        backup_file = tmp_path / "backups" / "catalog_backup.db"

        service.export_json(json_file)
        service.export_csv(csv_file)
        service.backup_database(backup_file)

        assert json_file.exists()
        assert csv_file.exists()
        assert backup_file.exists()

        # Verify backup SQLite integrity
        with sqlite3.connect(backup_file) as conn:
            count = conn.execute("SELECT COUNT(*) FROM manufacturers").fetchone()[0]
            assert count >= 23

        # Delete variant and re-import via JSON then CSV
        assert repo.delete_variant("GC3VE") is True
        assert service.import_json(json_file) == 1
        assert service.find_exact_variant("GC3VE") is not None

        assert repo.delete_variant("GC3VE") is True
        assert service.import_csv(csv_file) == 1
        assert service.find_exact_variant("GC3VE") is not None
    finally:
        ctx.shutdown()
