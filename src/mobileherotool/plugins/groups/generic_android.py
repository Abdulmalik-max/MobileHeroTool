"""Generic Android plugin (standard AOSP ADB/Fastboot read-only diagnostics)."""

from __future__ import annotations

from mobileherotool.domain.models import DeviceIdentity, PluginDescriptor
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.plugins.base import BaseManufacturerPlugin


class GenericAndroidPlugin(BaseManufacturerPlugin):
    """Fallback plugin for standard AOSP ADB and Fastboot diagnostics."""

    def __init__(self) -> None:
        super().__init__(
            PluginDescriptor(
                plugin_id="generic.android",
                name="Generic Android AOSP Plugin",
                manufacturer="Generic Android",
                group="generic_android",
                version="0.1.0",
                status=FeatureStatus.IMPLEMENTED,
                supported_models=["AOSP-Compatible Android Devices"],
                supported_chipsets=["ARM64", "ARMv7", "x86_64"],
                connection_modes=["ADB", "FASTBOOT", "MTP"],
                dependencies=["adb", "fastboot"],
                available_capabilities=["device_info_read", "network_diagnostics"],
                diagnostic_operations=["diag.device_info", "diag.network_check"],
                backup_capabilities=["adb_standard_backup_planned"],
                firmware_inspection_capabilities=["fastboot_getvar_read"],
                compatibility_evidence=["AOSP standard ADB getprop and Fastboot getvar interfaces."],
                validation_status="VERIFIED",
            ),
        )

    def supports_device(self, device: DeviceIdentity) -> bool:
        """Generic Android supports any device with an Android/Fastboot transport."""
        return bool(device.device_id)
