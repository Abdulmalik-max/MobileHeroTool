"""Samsung manufacturer plugin."""

from __future__ import annotations

from mobileherotool.domain.models import PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class SamsungPlugin(BaseManufacturerPlugin):
    """Samsung plugin declaring metadata and awaiting authorized OEM interfaces."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="oem.samsung",
                name="Samsung Servicing Plugin",
                manufacturer="Samsung",
                group="samsung",
                version="0.1.0",
                status=FeatureStatus.NOT_AVAILABLE,
                supported_models=["Galaxy S-Series", "Galaxy A-Series", "Galaxy Note/Z-Series"],
                supported_chipsets=["Exynos", "Qualcomm Snapdragon", "MediaTek"],
                connection_modes=["ADB", "DOWNLOAD_ODIN", "MTP", "SERIAL"],
                dependencies=["samsung-usb-driver", "adb"],
                available_capabilities=["metadata_declaration"],
                diagnostic_operations=[],
                backup_capabilities=[],
                firmware_inspection_capabilities=["tar_md5_header_planned"],
                compatibility_evidence=[
                    "Proprietary Download Mode / Odin operations require documented, authorized, and tested interfaces."
                ],
                validation_status="NOT_AVAILABLE",
            ),
            matched_manufacturers=frozenset({"samsung"}),
            matched_chipsets=frozenset({"exynos"}),
        )
