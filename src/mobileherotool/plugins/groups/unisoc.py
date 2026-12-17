"""UNISOC (Spreadtrum) chipset plugin."""

from __future__ import annotations

from mobileherotool.domain.models import PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class UnisocPlugin(BaseManufacturerPlugin):
    """UNISOC SoC plugin (FDL/PAC operations require authorized interfaces)."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="chipset.unisoc",
                name="UNISOC Diagnostics Plugin",
                manufacturer="UNISOC",
                group="unisoc",
                version="0.1.0",
                status=FeatureStatus.NOT_AVAILABLE,
                supported_models=["UNISOC Tiger & SC-Series Devices"],
                supported_chipsets=["T606", "T612", "T616", "SC9863A"],
                connection_modes=["SERIAL", "USB", "ADB", "FASTBOOT"],
                dependencies=["unisoc-sci-usb-driver"],
                available_capabilities=["metadata_declaration"],
                diagnostic_operations=[],
                backup_capabilities=[],
                firmware_inspection_capabilities=["pac_package_planned"],
                compatibility_evidence=[
                    "UNISOC FDL operations require documented, authorized, and tested interfaces."
                ],
                validation_status="NOT_AVAILABLE",
            ),
            matched_chipsets=frozenset({"unisoc", "spreadtrum", "sprd", "sc98", "ums"}),
        )
