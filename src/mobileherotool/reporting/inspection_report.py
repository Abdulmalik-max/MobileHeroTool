"""Multi-format (PDF, HTML, TXT, JSON) exporter for inspection & verification reports."""

from __future__ import annotations

import html
import json
from pathlib import Path

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.recovery.seller_communication import _write_simple_pdf
from mobileherotool.recovery.verification_inspector import (
    PrePurchaseInspectionReport,
    RecoveryVerificationResult,
)


class InspectionReportExporter:
    """Exports PrePurchaseInspectionReport and RecoveryVerificationResult to PDF, HTML, TXT, JSON."""

    @staticmethod
    def _validate_target(output_path: Path) -> Path:
        target = output_path.expanduser().resolve()
        if target.exists() and target.is_dir():
            raise MobileHeroError(
                f"Expected file path, got directory '{target}'.",
                code="MHT_REPORT_PATH_ERROR",
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def export_pre_purchase_json(
        self,
        report: PrePurchaseInspectionReport,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        target.write_text(
            json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return target

    def export_pre_purchase_txt(
        self,
        report: PrePurchaseInspectionReport,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        target.write_text("\n".join(self._pre_purchase_lines(report)), encoding="utf-8")
        return target

    def export_pre_purchase_html(
        self,
        report: PrePurchaseInspectionReport,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        rows = "".join(
            f"<li>{html.escape(line)}</li>" for line in self._pre_purchase_lines(report) if line
        )
        doc = (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>Pre-Purchase Inspection {html.escape(report.inspection_id)}</title>"
            "</head><body>"
            f"<h1>MobileHeroTool Pre-Purchase Inspection ({html.escape(report.inspection_id)})</h1>"
            f"<ul>{rows}</ul></body></html>"
        )
        target.write_text(doc, encoding="utf-8")
        return target

    def export_pre_purchase_pdf(
        self,
        report: PrePurchaseInspectionReport,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        return _write_simple_pdf(self._pre_purchase_lines(report), target)

    def export_verification_json(
        self,
        result: RecoveryVerificationResult,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        target.write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return target

    def export_verification_txt(
        self,
        result: RecoveryVerificationResult,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        target.write_text("\n".join(self._verification_lines(result)), encoding="utf-8")
        return target

    def export_verification_html(
        self,
        result: RecoveryVerificationResult,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        rows = "".join(
            f"<li>{html.escape(line)}</li>" for line in self._verification_lines(result) if line
        )
        doc = (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>Recovery Verification {html.escape(result.case_id)}</title>"
            "</head><body>"
            f"<h1>MobileHeroTool Recovery Verification ({html.escape(result.case_id)})</h1>"
            f"<ul>{rows}</ul></body></html>"
        )
        target.write_text(doc, encoding="utf-8")
        return target

    def export_verification_pdf(
        self,
        result: RecoveryVerificationResult,
        output_path: Path,
    ) -> Path:
        target = self._validate_target(output_path)
        return _write_simple_pdf(self._verification_lines(result), target)

    @staticmethod
    def _pre_purchase_lines(report: PrePurchaseInspectionReport) -> list[str]:
        return [
            f"MobileHeroTool Pre-Purchase Inspection Report ({report.inspection_id})",
            f"Inspected At (UTC): {report.inspected_at.isoformat()}",
            f"Device: {report.manufacturer} {report.exact_model} ({report.model_variant})",
            f"Exact Model Verified: {report.exact_model_verified} | Variant Identified: {report.variant_identified}",
            f"Google Account Status: {report.google_account_status}",
            f"OEM Restriction Status: {report.oem_restriction_status}",
            f"Enterprise Enrollment Status: {report.enterprise_enrollment_status}",
            f"SIM/Carrier Status: {report.sim_carrier_status}",
            f"Warranty: {report.warranty_information}",
            f"Ownership Documents: {', '.join(report.ownership_checklist) or 'None'}",
            f"Recommendation: {report.overall_recommendation}",
        ]

    @staticmethod
    def _verification_lines(result: RecoveryVerificationResult) -> list[str]:
        return [
            f"MobileHeroTool Recovery Verification Report ({result.case_id})",
            f"Verified At (UTC): {result.verified_at.isoformat()}",
            f"Status: {result.status.value}",
            f"Verified Recovered: {result.verified_recovered}",
            f"Evidence Notes: {result.evidence_notes or 'None'}",
            f"Missing Confirmations: {', '.join(result.missing_confirmations) or 'None'}",
        ]
