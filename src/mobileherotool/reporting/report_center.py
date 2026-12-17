"""Unified bilingual (EN/AR) Report Center supporting PDF, HTML, TXT, and JSON."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.core.logging_setup import mask_sensitive_text
from mobileherotool.recovery.seller_communication import _write_simple_pdf


class ReportType(StrEnum):
    """Supported MobileHeroTool report categories."""

    FRP_CASE = "FRP_CASE"
    DIAGNOSTIC = "DIAGNOSTIC"
    DEVICE = "DEVICE"
    RECOVERY = "RECOVERY"
    SERVICE_HISTORY = "SERVICE_HISTORY"
    PRE_PURCHASE = "PRE_PURCHASE"


class ReportFormat(StrEnum):
    """Supported export file formats."""

    PDF = "PDF"
    HTML = "HTML"
    TXT = "TXT"
    JSON = "JSON"


_REPORT_TITLES: dict[ReportType, dict[str, str]] = {
    ReportType.FRP_CASE: {"en": "FRP Case Diagnostic Report", "ar": "تقرير حالة قفل FRP"},
    ReportType.DIAGNOSTIC: {"en": "Android Diagnostic Report", "ar": "تقرير تشخيص أندرويد"},
    ReportType.DEVICE: {"en": "Device Information Report", "ar": "تقرير معلومات الجهاز"},
    ReportType.RECOVERY: {"en": "Used Device Recovery Report", "ar": "تقرير استعادة الجهاز المستعمل"},
    ReportType.SERVICE_HISTORY: {"en": "Service & Audit History Report", "ar": "تقرير سجل الصيانة والتدقيق"},
    ReportType.PRE_PURCHASE: {"en": "Pre-Purchase Inspection Report", "ar": "تقرير فحص ما قبل الشراء"},
}


class UnifiedReportService:
    """Generates translated English and Arabic reports in PDF, HTML, TXT, and JSON."""

    def export_report(
        self,
        report_type: ReportType,
        report_format: ReportFormat,
        data: dict[str, Any],
        output_path: Path,
        *,
        language: str = "en",
    ) -> Path:
        target = output_path.expanduser().resolve()
        if target.exists() and target.is_dir():
            raise MobileHeroError(
                f"Expected file path, got directory '{target}'.",
                code="MHT_REPORT_PATH_ERROR",
            )
        target.parent.mkdir(parents=True, exist_ok=True)

        lang = "ar" if language == "ar" else "en"
        title = _REPORT_TITLES[report_type][lang]
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        sanitized: dict[str, str] = {
            str(k): mask_sensitive_text(str(v)) for k, v in data.items()
        }

        if report_format == ReportFormat.JSON:
            payload = {
                "title": title,
                "report_type": report_type.value,
                "language": lang,
                "generated_at": generated_at,
                "data": sanitized,
            }
            target.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            return target

        gen_lbl = "تاريخ الإنشاء" if lang == "ar" else "Generated"
        lines = [
            title,
            f"{gen_lbl}: {generated_at}",
            "-" * 48,
            *[f"{k}: {v}" for k, v in sanitized.items()],
        ]

        if report_format == ReportFormat.TXT:
            target.write_text("\n".join(lines), encoding="utf-8")
            return target

        if report_format == ReportFormat.HTML:
            direction = "rtl" if lang == "ar" else "ltr"
            rows = "".join(
                f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>"
                for k, v in sanitized.items()
            )
            doc = (
                f"<!DOCTYPE html><html lang='{lang}' dir='{direction}'>"
                "<head><meta charset='utf-8'>"
                f"<title>{html.escape(title)}</title>"
                "<style>body{font-family:'Segoe UI',Tahoma,sans-serif;margin:24px;}"
                "table{border-collapse:collapse;width:100%;}"
                "th,td{border:1px solid #cbd5e1;padding:8px;text-align:start;}</style>"
                "</head><body>"
                f"<h1>{html.escape(title)}</h1>"
                f"<p>{html.escape(gen_lbl)}: {html.escape(generated_at)}</p>"
                f"<table>{rows}</table></body></html>"
            )
            target.write_text(doc, encoding="utf-8")
            return target

        # PDF
        return _write_simple_pdf(lines, target)
