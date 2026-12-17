"""Simulated, real-adapter, and PySide6 UI tests for Android Diagnostics & Utilities."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from mobileherotool.adapters.adb_adapter import AdbAdapter
from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.diagnostics.android_diagnostics import (
    AndroidDiagnosticsService,
    AndroidUtilitiesService,
)
from mobileherotool.domain.models import DeviceEndpoint
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode, DiagnosticOutcome
from mobileherotool.ui.main_window import MainWindow


class _MockTransport:
    transport = ConnectionTransport.ADB

    def __init__(self) -> None:
        self.commands: list[list[str]] = []

    def identify(self, endpoint: DeviceEndpoint):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        del endpoint, timeout_seconds
        cmd = list(args)
        self.commands.append(cmd)
        if cmd == ["shell", "getprop"]:
            return (
                "[ro.product.manufacturer]: [Google]\n"
                "[ro.product.model]: [Pixel 8]\n"
                "[ro.build.version.release]: [14]\n"
                "[ro.build.fingerprint]: [google/shiba/shiba:14/AP1A]\n"
                "[ro.build.version.security_patch]: [2026-12-01]\n"
                "[gsm.version.baseband]: [g5300q-2401]\n"
                "[ro.hardware]: [shiba]\n"
                "[persist.sys.locale]: [en-US]\n"
                "[gsm.sim.state]: [READY]\n"
                "[gsm.operator.alpha]: [CarrierX]\n"
            )
        if cmd == ["shell", "uname", "-a"]:
            return "Linux localhost 5.15.110-android14 #1 SMP PREEMPT aarch64"
        if cmd == ["shell", "dumpsys", "battery"]:
            return "  level: 87\n  status: 2\n  health: 2\n  temperature: 295\n"
        if cmd == ["shell", "df", "-h", "/data"]:
            return "Filesystem Size Used Avail Use% Mounted on\n/dev/block/dm-0 110G 32G 78G 30% /data\n"
        if cmd == ["shell", "cat", "/proc/meminfo"]:
            return "MemTotal:        8192000 kB\nMemAvailable:    4096000 kB\n"
        if cmd == ["shell", "dumpsys", "wifi"]:
            return "Wi-Fi is enabled\n"
        if cmd == ["shell", "ip", "addr"]:
            return "2: wlan0: inet 192.168.1.42/24 brd 192.168.1.255\n"
        if cmd == ["shell", "pm", "list", "packages", "-f"]:
            return "package:/data/app/com.example.app/base.apk=com.example.app\n"
        if cmd == ["shell", "dumpsys", "package", "com.example.app"]:
            return "  versionName=2.4.1\n"
        if cmd == ["shell", "settings", "list", "system"]:
            return "screen_brightness=120\ntest_token=secret123\n"
        if cmd[:2] == ["logcat", "-d"]:
            return "12-17 02:45:00 I/Test: Device IMEI 354809104567891 initialized\n"
        if cmd[0] in {"install", "push", "pull", "reboot"}:
            return "Success"
        return ""


def test_diagnostics_overview_apps_settings_logs_and_report(tmp_path: Path) -> None:
    transport = _MockTransport()
    diag = AndroidDiagnosticsService(transport)
    ep = DeviceEndpoint(
        endpoint_id="adb:354809104567891",
        transport=ConnectionTransport.ADB,
        serial_or_port="354809104567891",
        mode=DeviceMode.ANDROID_OS,
    )

    overview = diag.collect_overview(ep)
    assert overview.outcome == DiagnosticOutcome.VERIFIED
    assert "354809104567891" not in overview.serial_masked
    assert overview.manufacturer == "Google"
    assert overview.battery.level_percent == 87
    assert overview.storage.available == "78G"
    assert overview.ram.total_kb == 8192000
    assert overview.network.wifi_state == "ENABLED"
    assert overview.network.ip_addresses == ["192.168.1.42"]

    apps = diag.list_installed_apps(ep)
    assert len(apps) == 1
    assert apps[0].package_name == "com.example.app"
    assert diag.get_app_info(ep, "com.example.app").version_name == "2.4.1"

    settings = diag.inspect_settings(ep, namespace="system")
    assert settings["screen_brightness"] == "120"

    log_file = diag.collect_device_logs(ep, tmp_path / "device.log", lines=50)
    log_text = log_file.read_text(encoding="utf-8")
    assert "354809104567891" not in log_text
    assert "3548*******891" in log_text

    json_rep = diag.export_diagnostic_report(overview, tmp_path / "diag.json", fmt="json")
    md_rep = diag.export_diagnostic_report(overview, tmp_path / "diag.md", fmt="md")
    assert json.loads(json_rep.read_text(encoding="utf-8"))["model"] == "Pixel 8"
    assert "Pixel 8" in md_rep.read_text(encoding="utf-8")


def test_utilities_require_confirmation_and_validate_paths(tmp_path: Path) -> None:
    transport = _MockTransport()
    utils = AndroidUtilitiesService(transport)
    ep = DeviceEndpoint(
        endpoint_id="adb:SIM1",
        transport=ConnectionTransport.ADB,
        serial_or_port="SIM1",
        mode=DeviceMode.ANDROID_OS,
    )

    apk = tmp_path / "app.apk"
    apk.write_bytes(b"PK\x03\x04")

    with pytest.raises(MobileHeroError):
        utils.install_apk(ep, apk, user_confirmed=False)
    assert utils.install_apk(ep, apk, user_confirmed=True).outcome == DiagnosticOutcome.VERIFIED

    local_doc = tmp_path / "note.txt"
    local_doc.write_text("hello", encoding="utf-8")
    with pytest.raises(MobileHeroError):
        utils.push_file(ep, local_doc, "/system/bad.txt", user_confirmed=True)
    assert (
        utils.push_file(ep, local_doc, "/sdcard/Download/note.txt", user_confirmed=True).outcome
        == DiagnosticOutcome.VERIFIED
    )
    assert (
        utils.pull_file(ep, "/sdcard/Download/note.txt", tmp_path / "pulled.txt", user_confirmed=True).outcome
        == DiagnosticOutcome.VERIFIED
    )

    with pytest.raises(MobileHeroError):
        utils.restart_device(ep, user_confirmed=False)
    assert utils.restart_device(ep, mode="bootloader", user_confirmed=True).outcome == DiagnosticOutcome.VERIFIED


def test_real_adb_adapter_safe_on_host_without_crash() -> None:
    adapter = AdbAdapter()
    # Safe whether adb.exe is installed on host or not
    endpoints = adapter.scan()
    assert isinstance(endpoints, list)


def test_ui_device_info_network_and_utilities_pages(
    qtbot: QtBot,
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.show()

    # Replace underlying transport on services with _MockTransport for deterministic UI test
    mock_transport = _MockTransport()
    window._android_diag._adapter = mock_transport  # noqa: SLF001
    ep = DeviceEndpoint(
        endpoint_id="adb:SIMUI",
        transport=ConnectionTransport.ADB,
        serial_or_port="SIMUI",
        mode=DeviceMode.ANDROID_OS,
    )
    window._update_device_selector([ep])  # noqa: SLF001

    # Device Information page (index 4)
    window.sidebar.setCurrentRow(4)
    overview = window._device_info_page.collect_diagnostics()  # noqa: SLF001
    assert overview is not None
    assert overview.model == "Pixel 8"

    # Network Tools page (index 9)
    window.sidebar.setCurrentRow(9)
    window._network_page.check_network()  # noqa: SLF001

    # Android Utilities page (index 14)
    window.sidebar.setCurrentRow(14)
    window._utilities_page.refresh_apps()  # noqa: SLF001
    assert window._utilities_page._apps_table.rowCount() == 1  # noqa: SLF001
    window._utilities_page.refresh_settings()  # noqa: SLF001
    assert window._utilities_page._settings_table.rowCount() == 2  # noqa: SLF001

    window.close()
