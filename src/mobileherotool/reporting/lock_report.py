"""Exportable diagnostic reports for Lock Classification results."""

from __future__ import annotations

import json
from pathlib import Path

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.models import LockClassificationResult


class LockReportExporter:
    """Exports LockClassificationResult to JSON or Markdown reports."""

    def export_json(self, result: LockClassificationResult, output_path: Path) -> Path:
        """Export lock classification result as structured JSON."""
        target = output_path.expanduser().resolve()
        if target.exists() and target.is_dir():
            raise MobileHeroError(
                f"Expected file path, got directory '{target}'.",
                code="MHT_REPORT_PATH_ERROR",
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return target

    def export_markdown(self, result: LockClassificationResult, output_path: Path) -> Path:
        """Export lock classification result as a human-readable Markdown report."""
        target = output_path.expanduser().resolve()
        if target.exists() and target.is_dir():
            raise MobileHeroError(
                f"Expected file path, got directory '{target}'.",
                code="MHT_REPORT_PATH_ERROR",
            )
        target.parent.mkdir(parents=True, exist_ok=True)

        lines = [
            "# MobileHeroTool — Lock Classification Diagnostic Report",
            "",
            f"- **Classification:** `{result.category.value}`",
            f"- **Confidence:** `{result.confidence:.0%}`",
            f"- **Evidence Source:** `{result.evidence_source}`",
            f"- **Observation Timestamp (UTC):** `{result.observation_timestamp.isoformat()}`",
            "",
            "## Explanation",
            result.explanation,
            "",
            "## Evidence",
            *[f"- {item}" for item in (result.evidence or ["None recorded"])],
            "",
            "## Device Information",
            *[
                f"- **{k}:** {v}"
                for k, v in (result.device_information or {"status": "Not available"}).items()
            ],
            "",
            "## Recommended Official Recovery Route",
            result.recommended_official_route,
            "",
        ]
        target.write_text("\n".join(lines), encoding="utf-8")
        return target
