"""Tests for ADB, Fastboot, USB, Serial, MTP, and simulated device adapters."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from mobileherotool.adapters import (
    AdbAdapter,
    FastbootAdapter,
    MtpDiscoveryAdapter,
    SerialPortAdapter,
    SimulatedAdbAdapter,
    SimulatedFastbootAdapter,
    SimulatedUsbAdapter,
    WindowsUsbDiscoveryAdapter,
)
from mobileherotool.adapters.command_runner import CommandOutput, validate_executable_name
from mobileherotool.core.state import AppStateManager
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode
from mobileherotool.services.device_service import DefaultDeviceService


def test_command_runner_rejects_unlisted_executables() -> None:
    with pytest.raises(ValueError):
        validate_executable_name("powershell.exe")
    with pytest.raises(ValueError):
        validate_executable_name("cmd.exe")
    assert validate_executable_name("adb.exe") == "adb.exe"


def test_adb_adapter_multi_device_states_properties_and_disconnection() -> None:
    scan_responses = [
        (
            "List of devices attached\n"
            "SERIAL001\tdevice product:shiba model:Pixel_8 device:shiba\n"
            "SERIAL002\tunauthorized usb:1-2\n"
            "SERIAL003\toffline\n"
        ),
        (
            "List of devices attached\n"
            "SERIAL001\tdevice product:shiba model:Pixel_8 device:shiba\n"
        ),
    ]
    scan_idx = {"i": 0}

    def fake_runner(_exe: str, args: list[str], **_kw: object) -> CommandOutput:
        if args == ["version"]:
            return CommandOutput(0, "Android Debug Bridge version 1.0.41", "")
        if args == ["devices", "-l"]:
            out = scan_responses[scan_idx["i"]]
            scan_idx["i"] = min(scan_idx["i"] + 1, len(scan_responses) - 1)
            return CommandOutput(0, out, "")
        if args == ["-s", "SERIAL001", "shell", "getprop"]:
            return CommandOutput(
                0,
                "[ro.product.manufacturer]: [Google]\n"
                "[ro.product.model]: [Pixel 8]\n"
                "[ro.build.version.release]: [14]\n",
                "",
            )
        return CommandOutput(1, "", "unknown")

    adb = AdbAdapter(executable_path="adb.exe", command_runner=fake_runner)
    assert adb.check_version() == "Android Debug Bridge version 1.0.41"

    added1, removed1 = adb.detect_changes()
    assert len(added1) == 3
    assert removed1 == []
    modes = {ep.serial_or_port: ep.mode for ep in added1}
    assert modes["SERIAL001"] == DeviceMode.ANDROID_OS
    assert modes["SERIAL002"] == DeviceMode.UNAUTHORIZED
    assert modes["SERIAL003"] == DeviceMode.OFFLINE

    ident = adb.identify(added1[0])
    assert ident.manufacturer == "Google"
    assert ident.model == "Pixel 8"
    assert ident.android_version == "14"

    # Unauthorized device returns unknown model without crashing
    unauth_ident = adb.identify(added1[1])
    assert unauth_ident.mode == DeviceMode.UNAUTHORIZED
    assert unauth_ident.model == "Unknown"

    # Disconnection detection
    added2, removed2 = adb.detect_changes()
    assert added2 == []
    assert removed2 == ["SERIAL002", "SERIAL003"]


def test_fastboot_adapter_discovery_bootloader_state_and_capabilities() -> None:
    def fake_runner(_exe: str, args: list[str], **_kw: object) -> CommandOutput:
        if args == ["devices"]:
            return CommandOutput(0, "FB001\tfastboot\n", "")
        if args == ["-s", "FB001", "getvar", "all"]:
            return CommandOutput(
                0,
                "",
                "(bootloader) product:shiba\n(bootloader) unlocked:no\n(bootloader) all:Done\n",
            )
        return CommandOutput(1, "", "error")

    fb = FastbootAdapter(executable_path="fastboot.exe", command_runner=fake_runner)
    caps = fb.get_capabilities()
    assert caps["executable_available"] is True
    assert caps["bootloader_state_query"] is True

    endpoints = fb.scan()
    assert len(endpoints) == 1
    assert endpoints[0].mode == DeviceMode.FASTBOOT_BOOTLOADER
    assert fb.get_bootloader_state("FB001") == "locked"

    ident = fb.identify(endpoints[0])
    assert ident.codename == "shiba"


def test_usb_serial_and_mtp_adapters_and_arrival_removal() -> None:
    pnp_outputs = [
        (
            "Instance ID:                USB\\VID_04E8&PID_6860\\R58N12345\n"
            "Device Description:         SAMSUNG Mobile USB Modem (COM5)\n"
            "Status:                     Started\n"
        ),
        "",
    ]
    call_idx = {"i": 0}

    def fake_pnp_runner(_exe: str, args: list[str], **_kw: object) -> CommandOutput:
        if "/class" in args and "WPD" in args:
            return CommandOutput(
                0,
                "Instance ID:                SWD\\WPDBUSENUM\\USB#VID_18D1&PID_4EE1\n"
                "Device Description:         Pixel 8 MTP\n"
                "Status:                     Started\n",
                "",
            )
        out = pnp_outputs[call_idx["i"]]
        call_idx["i"] = min(call_idx["i"] + 1, len(pnp_outputs) - 1)
        return CommandOutput(0, out, "")

    fake_ports = [
        SimpleNamespace(
            device="COM5",
            vid=0x04E8,
            pid=0x6860,
            description="SAMSUNG Mobile USB Modem (COM5)",
        )
    ]

    usb = WindowsUsbDiscoveryAdapter(
        command_runner=fake_pnp_runner,
        port_lister=lambda: fake_ports,
    )
    added, removed = usb.detect_changes()
    assert len(added) == 1
    assert added[0].usb_vid == "04E8"
    assert added[0].usb_pid == "6860"
    assert added[0].com_port == "COM5"
    assert added[0].driver_status == "Started"
    assert removed == []

    added2, removed2 = usb.detect_changes()
    assert added2 == []
    assert len(removed2) == 1

    serial_adapter = SerialPortAdapter(port_lister=lambda: fake_ports)
    serial_eps = serial_adapter.scan()
    assert len(serial_eps) == 1
    assert serial_eps[0].com_port == "COM5"

    mtp = MtpDiscoveryAdapter(command_runner=fake_pnp_runner)
    mtp_eps = mtp.scan()
    assert len(mtp_eps) == 1
    assert mtp_eps[0].transport == ConnectionTransport.MTP


def test_simulated_adapters_and_resilient_device_service() -> None:
    sim_adb = SimulatedAdbAdapter()
    sim_fb = SimulatedFastbootAdapter()
    sim_usb = SimulatedUsbAdapter()

    class BrokenAdapter:
        transport = ConnectionTransport.SERIAL

        def scan(self) -> list[object]:
            raise RuntimeError("Simulated hardware disconnect")

    state = AppStateManager()
    service = DefaultDeviceService(
        state,
        discovery_adapters=[sim_adb, sim_fb, sim_usb, BrokenAdapter()],  # type: ignore[list-item]
        transport_adapters=[sim_adb, sim_fb],
    )
    endpoints = service.discover_endpoints()
    assert len(endpoints) == 3
    assert all(ep.is_simulated for ep in endpoints)
    assert state.connected_devices == 3

    # Simulate sudden disconnection of ADB & USB devices
    sim_adb.set_endpoints([])
    sim_usb.set_endpoints([])
    endpoints_after = service.discover_endpoints()
    assert len(endpoints_after) == 1
    assert state.connected_devices == 1
