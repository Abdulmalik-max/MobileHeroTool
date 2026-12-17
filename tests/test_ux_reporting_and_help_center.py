"""Tests for Localization, UnifiedReportService, HelpCenterService, and UX UI pages."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.reporting.report_center import (
    ReportFormat,
    ReportType,
    UnifiedReportService,
)
from mobileherotool.services.help_center import HelpCenterService, HelpTopicCategory
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.main_window import MainWindow


def test_translator_locale_date_and_number_formatting() -> None:
    en = Translator("en")
    ar = Translator("ar")
    assert en.format_date(date(2026, 12, 17)) == "2026-12-17"
    assert ar.format_date(date(2026, 12, 17)) == "2026-12-17"
    assert en.format_number(42)
    assert ar.format_number(42)


@pytest.mark.parametrize("report_type", list(ReportType))
@pytest.mark.parametrize("report_format", list(ReportFormat))
@pytest.mark.parametrize("language", ["en", "ar"])
def test_unified_report_service_all_6_types_x_4_formats_bilingual(
    tmp_path: Path,
    report_type: ReportType,
    report_format: ReportFormat,
    language: str,
) -> None:
    svc = UnifiedReportService()
    ext = report_format.value.lower()
    out = svc.export_report(
        report_type,
        report_format,
        {"Model": "Galaxy S23", "IMEI": "354809104567891"},
        tmp_path / f"{report_type.value}_{language}.{ext}",
        language=language,
    )
    assert out.exists()

    if report_format == ReportFormat.PDF:
        assert out.read_bytes().startswith(b"%PDF-1.4")
    elif report_format == ReportFormat.HTML:
        content = out.read_text(encoding="utf-8")
        expected_dir = "dir='rtl'" if language == "ar" else "dir='ltr'"
        assert expected_dir in content
        assert "354809104567891" not in content
    elif report_format == ReportFormat.TXT:
        content = out.read_text(encoding="utf-8")
        assert "354809104567891" not in content
    elif report_format == ReportFormat.JSON:
        parsed = json.loads(out.read_text(encoding="utf-8"))
        assert parsed["report_type"] == report_type.value
        assert parsed["language"] == language
        assert "354809104567891" not in parsed["data"]["IMEI"]


def test_help_center_all_8_topics_and_kb_verification_dates(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        help_svc = ctx.container.resolve(HelpCenterService)
        for lang in ("en", "ar"):
            articles = help_svc.list_articles(language=lang)
            categories = {a.category for a in articles}
            assert set(HelpTopicCategory).issubset(categories)
            assert all(a.official_url.startswith("https://") for a in articles)
            assert all(a.last_verified_date is not None for a in articles)

        # Freshness tracking on stale date
        stale_articles = help_svc.list_articles(
            language="en",
            query="Samsung",
            reference_date=date(2027, 7, 1),
        )
        assert any(a.freshness_status == "STALE_NEEDS_REVIEW" for a in stale_articles)
    finally:
        ctx.shutdown()


def test_reports_and_help_center_ui_pages_with_arabic_rtl(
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

    # Reports page (index 15)
    window.sidebar.setCurrentRow(15)
    rep_page = window._reports_page  # noqa: SLF001
    exported = rep_page.export_to_path(tmp_path / "ui_report.html")
    assert exported.exists()

    # Tutorials / Help Center page (index 17)
    window.sidebar.setCurrentRow(17)
    help_page = window._help_page  # noqa: SLF001
    assert help_page._table.rowCount() >= 8  # noqa: SLF001

    # Switch to Arabic RTL and verify retranslation
    window.toggle_language()
    assert window.layoutDirection() == Qt.LayoutDirection.RightToLeft
    assert "مركز التقارير" in rep_page._header._title_label.text()  # noqa: SLF001
    assert "مركز المساعدة" in help_page._header._title_label.text()  # noqa: SLF001

    window.close()
