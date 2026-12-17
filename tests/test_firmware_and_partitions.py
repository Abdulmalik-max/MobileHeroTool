"""Tests for MobileHeroTool Firmware Manager and Partition Inspector (all 5 formats)."""

from __future__ import annotations

import hashlib
import io
import struct
import tarfile
from pathlib import Path

from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.domain.models import CompatibilityEvaluationInput
from mobileherotool.domain.statuses import DiagnosticOutcome
from mobileherotool.firmware.inspector import DefaultFirmwareInspector, FirmwareFormat
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository
from mobileherotool.ui.main_window import MainWindow


def _create_android_boot_img(path: Path) -> Path:
    path.write_bytes(b"ANDROID!" + b"\x00" * 64)
    return path


def _create_xml_firmware(path: Path) -> Path:
    path.write_text(
        '<data model="Galaxy S23" version="XML-BUILD-01">\n'
        '  <program label="boot" filename="boot.img" start_sector="1024" />\n'
        '  <program label="frp" filename="" start_sector="2048" />\n'
        '  <program label="persist" filename="persist.img" start_sector="4096" />\n'
        "</data>\n",
        encoding="utf-8",
    )
    return path


def _create_mtk_scatter(path: Path) -> Path:
    path.write_text(
        "- general: MTK_PLATFORM_CFG\n"
        "  info:\n"
        "    - config_version: V1.1.2\n"
        "      platform: MT6833\n"
        "- partition_index: SYS0\n"
        "  partition_name: proinfo\n"
        "  file_name: NONE\n"
        "  linear_start_addr: 0x8000\n"
        "- partition_index: SYS1\n"
        "  partition_name: boot\n"
        "  file_name: boot.img\n"
        "  linear_start_addr: 0x100000\n",
        encoding="utf-8",
    )
    return path


def _create_unisoc_pac(path: Path) -> Path:
    path.write_bytes(b"PAC_T616_V1.0.0" + b"\x00" * 48)
    return path


def _create_samsung_tar_md5(path: Path, *, corrupt_md5: bool = False) -> Path:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, content in (("boot.img", b"BOOTDATA"), ("efs.img", b"EFSDATA")):
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            tf.addfile(info, io.BytesIO(content))
    tar_bytes = buf.getvalue()
    md5_hex = hashlib.md5(tar_bytes).hexdigest()
    if corrupt_md5:
        md5_hex = "0" * 32
    path.write_bytes(tar_bytes + f"{md5_hex}  {path.stem}.tar\n".encode("ascii"))
    return path


def test_all_5_firmware_formats_integrity_model_matching_and_dry_run(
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
        catalog = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        catalog.upsert_model(manufacturer_slug="samsung", name="Galaxy S23")

        inspector = ctx.container.resolve(DefaultFirmwareInspector)

        # 1. Android Image
        img_rep = inspector.inspect_package_detailed(
            _create_android_boot_img(tmp_path / "boot.img")
        )
        assert img_rep.package_format == FirmwareFormat.ANDROID_IMAGE
        assert img_rep.integrity_status == "VALID"
        assert inspector.verify_package_sha256(Path(img_rep.source_path), img_rep.sha256_hash) is True

        # Sparse image magic
        sparse = tmp_path / "super.img"
        sparse.write_bytes(struct.pack("<I", 0xED26FF3A) + b"\x00" * 32)
        assert inspector.inspect_package_detailed(sparse).firmware_version == "Android Sparse Image"

        # 2. XML Firmware + model matching + protected partitions
        xml_rep = inspector.inspect_package_detailed(
            _create_xml_firmware(tmp_path / "rawprogram0.xml")
        )
        assert xml_rep.package_format == FirmwareFormat.XML_FIRMWARE
        assert "Galaxy S23" in xml_rep.matched_catalog_models
        protected = {p.name for p in xml_rep.partitions if p.is_protected}
        assert {"frp", "persist"} == protected

        # Dry-run plan excludes protected partitions and never writes firmware
        plan = inspector.create_dry_run_plan(
            xml_rep,
            CompatibilityEvaluationInput(
                manufacturer="Samsung",
                exact_model="Galaxy S23",
                operation_id="firmware.inspect",
            ),
        )
        assert plan.dry_run is True
        assert set(plan.skipped_protected_partitions) == {"frp", "persist"}

        # 3. MediaTek Scatter
        mtk_rep = inspector.inspect_package_detailed(
            _create_mtk_scatter(tmp_path / "MT6833_Android_scatter.txt")
        )
        assert mtk_rep.package_format == FirmwareFormat.MEDIATEK_SCATTER
        assert mtk_rep.firmware_version == "MT6833"
        assert any(p.name == "proinfo" and p.is_protected for p in mtk_rep.partitions)

        # 4. UNISOC PAC
        pac_rep = inspector.inspect_package_detailed(
            _create_unisoc_pac(tmp_path / "firmware.pac")
        )
        assert pac_rep.package_format == FirmwareFormat.UNISOC_PAC
        assert pac_rep.firmware_version == "PAC_T616_V1.0.0"

        # 5. Samsung Odin .tar.md5 (valid & corrupt)
        odin_ok = inspector.inspect_package_detailed(
            _create_samsung_tar_md5(tmp_path / "AP_SM-S911B.tar.md5", corrupt_md5=False)
        )
        assert odin_ok.package_format == FirmwareFormat.SAMSUNG_ODIN
        assert odin_ok.integrity_status == "VALID"
        assert any(p.name == "efs" and p.is_protected for p in odin_ok.partitions)

        odin_bad = inspector.inspect_package_detailed(
            _create_samsung_tar_md5(tmp_path / "AP_BAD.tar.md5", corrupt_md5=True)
        )
        assert odin_bad.integrity_status == "CORRUPT_MD5"
        assert odin_bad.outcome == DiagnosticOutcome.ERROR

        # Inventory persisted
        assert len(inspector.list_inventory()) >= 6
    finally:
        ctx.shutdown()


def test_firmware_manager_and_partition_inspector_ui(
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

    # Firmware Manager (index 11)
    window.sidebar.setCurrentRow(11)
    fw_page = window._firmware_page  # noqa: SLF001
    xml_path = _create_xml_firmware(tmp_path / "rawprogram0.xml")
    fw_page.inspect_file(xml_path)
    assert fw_page._components_table.rowCount() >= 2  # noqa: SLF001
    assert fw_page._inventory_table.rowCount() >= 1  # noqa: SLF001
    fw_page.generate_dry_run()
    assert "[DRY-RUN]" in window.console.text_content()

    # Partition Inspector (index 12)
    window.sidebar.setCurrentRow(12)
    part_page = window._partition_page  # noqa: SLF001
    assert part_page._table.rowCount() == 3  # noqa: SLF001

    window.close()
