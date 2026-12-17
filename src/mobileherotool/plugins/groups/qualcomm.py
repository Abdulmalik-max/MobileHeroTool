"""Qualcomm chipset plugin."""

from __future__ import annotations

from mobileherotool.domain.models import PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class QualcommPlugin(BaseManufacturerPlugin):
    """Qualcomm SoC plugin (EDL 9008 / Diag operations require authorized interfaces)."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="chipset.qualcomm",
                name="Qualcomm Diagnostics Plugin",
                manufacturer="Qualcomm",
                group="qualcomm",
                version="0.1.0",
                status=FeatureStatus.NOT_AVAILABLE,
                supported_models=["Qualcomm Snapdragon Devices"],
                supported_chipsets=["Snapdragon", "SM8550", "SM8450", "SM7325", "SDM660"],
                connection_modes=["EDL_9008", "SERIAL", "ADB", "FASTBOOT"],
                dependencies=["qualcomm-hs-usb-qdloader-9008"],
                available_capabilities=["metadata_declaration"],
                diagnostic_operations=[],
                backup_capabilities=[],
                firmware_inspection_capabilities=["gpt_rawprogram_xml_planned"],
                compatibility_evidence=[
                    "EDL/Firehose/Diag operations require documented, authorized, and tested interfaces."
                ],
                validation_status="NOT_AVAILABLE",
            ),
            matched_chipsets=frozenset({"qualcomm", "snapdragon", "qcom", "sm8", "sm7", "sdm"}),
        )
