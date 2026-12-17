"""Other OEMs manufacturer plugin (Google Pixel, Huawei, OPPO, Vivo, Motorola, etc.)."""

from __future__ import annotations

from mobileherotool.domain.models import PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class OtherOemsPlugin(BaseManufacturerPlugin):
    """Covers Google Pixel, Huawei, Honor, OPPO, Realme, Vivo, OnePlus, Motorola, Nokia/HMD, etc."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="oem.other",
                name="Other Android OEMs Plugin",
                manufacturer="Other OEMs",
                group="other_oems",
                version="0.1.0",
                status=FeatureStatus.NOT_AVAILABLE,
                supported_models=[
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
                ],
                supported_chipsets=["Tensor", "Kirin", "Snapdragon", "Dimensity", "UNISOC"],
                connection_modes=["ADB", "FASTBOOT", "USB", "SERIAL", "MTP"],
                dependencies=["adb", "fastboot"],
                available_capabilities=["metadata_declaration"],
                diagnostic_operations=[],
                backup_capabilities=[],
                firmware_inspection_capabilities=["ota_payload_planned"],
                compatibility_evidence=[
                    "OEM-specific servicing operations require documented, authorized, and tested interfaces."
                ],
                validation_status="NOT_AVAILABLE",
            ),
            matched_manufacturers=frozenset(
                {
                    "google",
                    "google pixel",
                    "huawei",
                    "honor",
                    "oppo",
                    "realme",
                    "vivo",
                    "oneplus",
                    "motorola",
                    "nokia",
                    "hmd",
                    "nokia/hmd",
                    "tecno",
                    "infinix",
                    "itel",
                    "lenovo",
                    "zte",
                    "nubia",
                    "sony",
                    "asus",
                    "nothing",
                    "tcl",
                }
            ),
        )
