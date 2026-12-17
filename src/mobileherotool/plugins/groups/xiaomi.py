"""Xiaomi / Redmi / POCO manufacturer plugin."""

from __future__ import annotations

from mobileherotool.domain.models import PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class XiaomiPlugin(BaseManufacturerPlugin):
    """Xiaomi, Redmi, and POCO plugin."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="oem.xiaomi",
                name="Xiaomi / Redmi / POCO Plugin",
                manufacturer="Xiaomi",
                group="xiaomi",
                version="0.1.0",
                status=FeatureStatus.NOT_AVAILABLE,
                supported_models=["Xiaomi Series", "Redmi Series", "POCO Series"],
                supported_chipsets=["Qualcomm Snapdragon", "MediaTek Dimensity", "MediaTek Helio"],
                connection_modes=["ADB", "FASTBOOT", "EDL_9008", "MTP"],
                dependencies=["xiaomi-usb-driver", "adb", "fastboot"],
                available_capabilities=["metadata_declaration"],
                diagnostic_operations=[],
                backup_capabilities=[],
                firmware_inspection_capabilities=["miui_hyperos_rom_planned"],
                compatibility_evidence=[
                    "Authorized Xiaomi servicing operations require documented, authorized, and tested interfaces."
                ],
                validation_status="NOT_AVAILABLE",
            ),
            matched_manufacturers=frozenset({"xiaomi", "redmi", "poco"}),
        )
