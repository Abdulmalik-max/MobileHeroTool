"""MediaTek chipset plugin."""

from __future__ import annotations

from mobileherotool.domain.models import PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class MediaTekPlugin(BaseManufacturerPlugin):
    """MediaTek SoC plugin (BROM/Preloader operations require authorized interfaces)."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="chipset.mediatek",
                name="MediaTek Diagnostics Plugin",
                manufacturer="MediaTek",
                group="mediatek",
                version="0.1.0",
                status=FeatureStatus.NOT_AVAILABLE,
                supported_models=["MediaTek Dimensity & Helio Devices"],
                supported_chipsets=["Dimensity", "Helio", "MT6765", "MT6833", "MT6893"],
                connection_modes=["SERIAL", "USB", "ADB", "FASTBOOT"],
                dependencies=["mediatek-vcom-driver"],
                available_capabilities=["metadata_declaration"],
                diagnostic_operations=[],
                backup_capabilities=[],
                firmware_inspection_capabilities=["scatter_file_planned"],
                compatibility_evidence=[
                    "BROM/Preloader operations require documented, authorized, and tested interfaces."
                ],
                validation_status="NOT_AVAILABLE",
            ),
            matched_chipsets=frozenset({"mediatek", "mtk", "mt6", "dimensity", "helio"}),
        )
