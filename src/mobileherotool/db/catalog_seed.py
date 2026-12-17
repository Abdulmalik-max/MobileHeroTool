"""Idempotent seed catalog for major Android manufacturers, modes, and OS versions."""

from __future__ import annotations

from sqlalchemy import select

from mobileherotool.db.catalog_models import (
    AndroidVersion,
    ConnectionMode,
    Manufacturer,
    SupportedOperation,
)
from mobileherotool.db.session import DatabaseManager

MAJOR_MANUFACTURERS: tuple[tuple[str, str, str], ...] = (
    ("Samsung", "samsung", "South Korea"),
    ("Xiaomi", "xiaomi", "China"),
    ("Redmi", "redmi", "China"),
    ("POCO", "poco", "China"),
    ("Google Pixel", "google-pixel", "United States"),
    ("Huawei", "huawei", "China"),
    ("Honor", "honor", "China"),
    ("OPPO", "oppo", "China"),
    ("Realme", "realme", "China"),
    ("Vivo", "vivo", "China"),
    ("OnePlus", "oneplus", "China"),
    ("Motorola", "motorola", "United States"),
    ("Nokia/HMD", "nokia-hmd", "Finland"),
    ("Tecno", "tecno", "China"),
    ("Infinix", "infinix", "China"),
    ("itel", "itel", "China"),
    ("Lenovo", "lenovo", "China"),
    ("ZTE", "zte", "China"),
    ("Nubia", "nubia", "China"),
    ("Sony", "sony", "Japan"),
    ("ASUS", "asus", "Taiwan"),
    ("Nothing", "nothing", "United Kingdom"),
    ("TCL", "tcl", "China"),
)

CONNECTION_MODES: tuple[tuple[str, str, str], ...] = (
    ("ADB", "Android Debug Bridge", "Authorized USB/TCP debugging interface"),
    ("FASTBOOT", "Fastboot / Bootloader", "Standard Android bootloader diagnostic interface"),
    ("USB", "USB Composite", "Standard USB device enumeration"),
    ("SERIAL", "Serial / COM Port", "Diagnostics or modem COM port"),
    ("DOWNLOAD_ODIN", "Download Mode (Odin)", "Samsung bootloader download interface"),
    ("EDL_9008", "Qualcomm EDL (9008)", "Qualcomm Emergency Download interface"),
    ("RECOVERY", "Android Recovery", "Stock recovery sideload/diagnostic mode"),
)

ANDROID_VERSIONS: tuple[tuple[str, int, str], ...] = (
    ("10", 29, "Android 10"),
    ("11", 30, "Android 11"),
    ("12", 31, "Android 12"),
    ("13", 33, "Tiramisu"),
    ("14", 34, "UpsideDownCake"),
    ("15", 35, "VanillaIceCream"),
)

SUPPORTED_OPERATIONS: tuple[tuple[str, str, str], ...] = (
    ("diag.device_info", "Read Device Information", "READ_ONLY"),
    ("diag.frp_status", "Diagnose FRP & Lock State", "READ_ONLY"),
    ("diag.network_check", "Network & Connectivity Diagnostics", "READ_ONLY"),
    ("backup.create", "Create Encrypted Backup", "STANDARD"),
    ("firmware.inspect", "Inspect Firmware & Partitions", "READ_ONLY"),
)


def seed_catalog_reference_data(db_manager: DatabaseManager) -> None:
    """Populate manufacturers, connection modes, Android versions, and operations idempotently."""
    with db_manager.session_scope() as session:
        existing_slugs = set(session.scalars(select(Manufacturer.slug)).all())
        for name, slug, country in MAJOR_MANUFACTURERS:
            if slug not in existing_slugs:
                session.add(Manufacturer(name=name, slug=slug, country=country, is_active=True))

        existing_modes = set(session.scalars(select(ConnectionMode.code)).all())
        for code, name, desc in CONNECTION_MODES:
            if code not in existing_modes:
                session.add(ConnectionMode(code=code, name=name, description=desc))

        existing_versions = set(session.scalars(select(AndroidVersion.version_name)).all())
        for version_name, api_level, codename in ANDROID_VERSIONS:
            if version_name not in existing_versions:
                session.add(
                    AndroidVersion(
                        version_name=version_name,
                        api_level=api_level,
                        codename=codename,
                    )
                )

        existing_ops = set(session.scalars(select(SupportedOperation.code)).all())
        for code, name, risk_level in SUPPORTED_OPERATIONS:
            if code not in existing_ops:
                session.add(
                    SupportedOperation(
                        code=code,
                        name=name,
                        risk_level=risk_level,
                    )
                )
