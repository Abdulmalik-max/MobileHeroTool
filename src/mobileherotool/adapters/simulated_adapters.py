"""Simulated device adapters for offline testing and verification.

All simulated endpoints are explicitly flagged with is_simulated=True and
'[SIMULATED]' descriptions so they never masquerade as real hardware.
"""

from __future__ import annotations

from collections.abc import Sequence

from mobileherotool.domain.models import DeviceEndpoint, DeviceIdentity
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode


class SimulatedAdbAdapter:
    """Simulated ADB discovery & transport adapter for testing."""

    def __init__(self, endpoints: list[DeviceEndpoint] | None = None) -> None:
        self._endpoints = endpoints or [
            DeviceEndpoint(
                endpoint_id="sim-adb:SIM001",
                transport=ConnectionTransport.ADB,
                serial_or_port="SIM001",
                mode=DeviceMode.ANDROID_OS,
                description="[SIMULATED] Pixel 8 (authorized)",
                is_simulated=True,
            )
        ]

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.ADB

    def set_endpoints(self, endpoints: list[DeviceEndpoint]) -> None:
        """Update simulated endpoints (e.g., to simulate disconnection)."""
        self._endpoints = endpoints

    def scan(self) -> list[DeviceEndpoint]:
        return [ep.model_copy(update={"is_simulated": True}) for ep in self._endpoints]

    def identify(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        return DeviceIdentity(
            device_id=endpoint.endpoint_id,
            manufacturer="Google",
            brand="google",
            model="Pixel 8",
            codename="shiba",
            android_version="14",
            transport=ConnectionTransport.ADB,
            mode=endpoint.mode,
        )

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        del endpoint, timeout_seconds
        return f"[SIMULATED] executed: {' '.join(args)}"


class SimulatedFastbootAdapter:
    """Simulated Fastboot discovery & transport adapter for testing."""

    def __init__(self, endpoints: list[DeviceEndpoint] | None = None) -> None:
        self._endpoints = endpoints or [
            DeviceEndpoint(
                endpoint_id="sim-fastboot:SIMFB01",
                transport=ConnectionTransport.FASTBOOT,
                serial_or_port="SIMFB01",
                mode=DeviceMode.FASTBOOT_BOOTLOADER,
                description="[SIMULATED] Fastboot Bootloader",
                is_simulated=True,
            )
        ]

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.FASTBOOT

    def scan(self) -> list[DeviceEndpoint]:
        return [ep.model_copy(update={"is_simulated": True}) for ep in self._endpoints]

    def identify(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        return DeviceIdentity(
            device_id=endpoint.endpoint_id,
            manufacturer="Google",
            model="Pixel 8",
            codename="shiba",
            transport=ConnectionTransport.FASTBOOT,
            mode=DeviceMode.FASTBOOT_BOOTLOADER,
        )

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        del endpoint, timeout_seconds
        return f"[SIMULATED] fastboot: {' '.join(args)}"


class SimulatedUsbAdapter:
    """Simulated USB discovery adapter for testing arrival/removal."""

    def __init__(self, endpoints: list[DeviceEndpoint] | None = None) -> None:
        self._endpoints = endpoints or [
            DeviceEndpoint(
                endpoint_id="sim-usb:VID_18D1&PID_4EE7",
                transport=ConnectionTransport.USB,
                serial_or_port="SIM-USB-01",
                mode=DeviceMode.UNKNOWN,
                usb_vid="18D1",
                usb_pid="4EE7",
                driver_status="OK",
                description="[SIMULATED] Android Composite ADB Interface",
                is_simulated=True,
            )
        ]

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.USB

    def set_endpoints(self, endpoints: list[DeviceEndpoint]) -> None:
        self._endpoints = endpoints

    def scan(self) -> list[DeviceEndpoint]:
        return [ep.model_copy(update={"is_simulated": True}) for ep in self._endpoints]
