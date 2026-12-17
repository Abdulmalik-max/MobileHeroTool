"""Tests for LockClassificationEngine, report export, and FRP Diagnostics Dashboard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.diagnostics.lock_classification import LockClassificationEngine
from mobileherotool.domain.models import DeviceIdentity, LockClassificationInput
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode, LockCategory
from mobileherotool.reporting.lock_report import LockReportExporter
from mobileherotool.ui.main_window import MainWindow


@pytest.mark.parametrize(
    ("text", "props", "adb_ok", "expected_category"),
    [
        (
            "This device was reset. To continue, sign in with a Google Account.",
            {},
            False,
            LockCategory.GOOGLE_FRP,
        ),
        (
            "This device is locked to Mi Account. Activate this device.",
            {},
            False,
            LockCategory.OEM_ACCOUNT_LOCK,
        ),
        (
            "This device is managed by your organization (IT admin).",
            {},
            False,
            LockCategory.ENTERPRISE_MDM,
        ),
        (
            "Device locked by PayJoy Finance. Payment overdue.",
            {},
            False,
            LockCategory.FINANCE_OR_DEVICE_MANAGEMENT_LOCK,
        ),
        (
            "Enter SIM network unlock PIN (carrier lock).",
            {},
            False,
            LockCategory.CARRIER_OR_SIM_LOCK,
        ),
        (
            "Enter PIN to unlock screen lock.",
            {},
            False,
            LockCategory.SCREEN_LOCK,
        ),
        (
            "",
            {},
            False,
            LockCategory.UNKNOWN,
        ),
    ],
)
def test_all_7_lock_classifications_and_required_fields(
    text: str,
    props: dict[str, str],
    adb_ok: bool,
    expected_category: LockCategory,
) -> None:
    engine = LockClassificationEngine()
    result = engine.classify(
        LockClassificationInput(
            device_identity=DeviceIdentity(
                device_id="usb:1",
                manufacturer="Samsung",
                model="Galaxy A54",
                android_version="14",
                transport=ConnectionTransport.USB,
                mode=DeviceMode.UNKNOWN,
            ),
            usb_info={"vid": "04E8", "pid": "6860"},
            android_properties=props,
            user_lock_screen_text=text,
            adb_accessible=adb_ok,
            oem_doc_reference="Official OEM Support Guide",
        )
    )
    assert result.category == expected_category
    assert result.evidence
    assert result.evidence_source
    assert 0.0 <= result.confidence <= 1.0
    assert result.device_information["manufacturer"] == "Samsung"
    assert result.observation_timestamp is not None
    assert result.explanation
    assert result.recommended_official_route


def test_setup_wizard_screen_alone_never_assumes_google_frp() -> None:
    engine = LockClassificationEngine()
    result = engine.classify(
        LockClassificationInput(
            setup_wizard_visible=True,
            adb_accessible=False,
            user_lock_screen_text="Welcome! Select your language to get started.",
        )
    )
    assert result.category == LockCategory.UNKNOWN
    assert result.confidence == 0.0
    assert "does not confirm google frp" in result.explanation.lower()


def test_lock_report_exporter_json_and_markdown(tmp_path: Path) -> None:
    engine = LockClassificationEngine()
    result = engine.classify(
        LockClassificationInput(
            user_lock_screen_text="This device was reset. Sign in with a Google Account.",
        )
    )
    exporter = LockReportExporter()
    json_path = exporter.export_json(result, tmp_path / "lock_report.json")
    md_path = exporter.export_markdown(result, tmp_path / "lock_report.md")

    assert json_path.exists()
    assert md_path.exists()
    parsed = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed["category"] == "GOOGLE_FRP"
    assert "GOOGLE_FRP" in md_path.read_text(encoding="utf-8")


def test_frp_diagnostics_dashboard_ui_and_export(
    qtbot: QtBot,
    isolated_settings: AppSettings,
    tmp_path: Path,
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

    # Navigate to FRP Diagnostics (index 2)
    window.sidebar.setCurrentRow(2)
    page = window._frp_page  # noqa: SLF001

    page._mfr_input.setText("Samsung")  # noqa: SLF001
    page._model_input.setText("Galaxy S23")  # noqa: SLF001
    page._lock_text_input.setPlainText("Knox Guard: Locked by device finance.")  # noqa: SLF001

    res = page.run_classification()
    assert res.category == LockCategory.FINANCE_OR_DEVICE_MANAGEMENT_LOCK
    assert page._export_json_btn.isEnabled() is True  # noqa: SLF001

    exported_json = page.export_last_report(tmp_path / "ui_report.json", fmt="json")
    exported_md = page.export_last_report(tmp_path / "ui_report.md", fmt="md")
    assert exported_json.exists()
    assert exported_md.exists()

    window.close()
