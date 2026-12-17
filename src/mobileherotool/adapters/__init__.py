"""Device communication adapters (ADB, Fastboot, USB, Serial, MTP, Simulated)."""

from mobileherotool.adapters.adb_adapter import AdbAdapter
from mobileherotool.adapters.fastboot_adapter import FastbootAdapter
from mobileherotool.adapters.mtp_adapter import MtpDiscoveryAdapter
from mobileherotool.adapters.serial_adapter import SerialPortAdapter
from mobileherotool.adapters.simulated_adapters import (
    SimulatedAdbAdapter,
    SimulatedFastbootAdapter,
    SimulatedUsbAdapter,
)
from mobileherotool.adapters.usb_adapter import WindowsUsbDiscoveryAdapter

__all__ = [
    "AdbAdapter",
    "FastbootAdapter",
    "MtpDiscoveryAdapter",
    "SerialPortAdapter",
    "SimulatedAdbAdapter",
    "SimulatedFastbootAdapter",
    "SimulatedUsbAdapter",
    "WindowsUsbDiscoveryAdapter",
]
