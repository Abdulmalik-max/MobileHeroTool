"""Diagnostic dashboard and report export UI for the Lock Classification Engine."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QWidget,
)

from mobileherotool.diagnostics.lock_classification import LockClassificationEngine
from mobileherotool.domain.models import (
    DeviceIdentity,
    LockClassificationInput,
    LockClassificationResult,
)
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.reporting.lock_report import LockReportExporter
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader, StatusCard


class FrpDiagnosticsPage(BaseWorkspacePage):
    """Evidence-based FRP & Lock Classification Diagnostic Dashboard."""

    def __init__(
        self,
        engine: LockClassificationEngine,
        exporter: LockReportExporter,
        translator: Translator,
        *,
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._exporter = exporter
        self._on_log = on_log
        self._last_result: LockClassificationResult | None = None

        self._header = SectionHeader(
            translator.t("nav.frp_diagnostics"),
            "Evidence-based lock classification (no setup-screen assumptions, no bypasses). Unknown states remain UNKNOWN.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        # Input form
        form = QFormLayout()
        form.setSpacing(8)
        self._mfr_input = QLineEdit(self._content)
        self._model_input = QLineEdit(self._content)
        self._android_input = QLineEdit(self._content)
        self._usb_vid_input = QLineEdit(self._content)
        self._usb_pid_input = QLineEdit(self._content)
        self._oem_doc_input = QLineEdit(self._content)
        self._lock_text_input = QPlainTextEdit(self._content)
        self._lock_text_input.setFixedHeight(65)
        self._props_input = QPlainTextEdit(self._content)
        self._props_input.setFixedHeight(60)
        self._props_input.setPlaceholderText("key=value per line (authorized diagnostics only)")

        flags_row = QHBoxLayout()
        self._setup_visible_chk = QCheckBox("Android Setup Screen Visible", self._content)
        self._adb_accessible_chk = QCheckBox("ADB Accessible", self._content)
        flags_row.addWidget(self._setup_visible_chk)
        flags_row.addWidget(self._adb_accessible_chk)
        flags_row.addStretch(1)

        form.addRow("Manufacturer:", self._mfr_input)
        form.addRow("Device Model:", self._model_input)
        form.addRow("Android Version:", self._android_input)
        form.addRow("USB VID / PID:", self._build_vid_pid_row())
        form.addRow("OEM Doc Reference:", self._oem_doc_input)
        form.addRow("Lock-Screen Message:", self._lock_text_input)
        form.addRow("Authorized Properties:", self._props_input)
        form.addRow("State Flags:", flags_row)
        self._layout.addLayout(form)

        # Action buttons
        btn_row = QHBoxLayout()
        self._run_btn = QPushButton("Run Lock Classification", self._content)
        self._run_btn.clicked.connect(self.run_classification)
        self._export_json_btn = QPushButton("Export JSON Report", self._content)
        self._export_json_btn.setProperty("secondary", True)
        self._export_json_btn.setEnabled(False)
        self._export_json_btn.clicked.connect(lambda: self._prompt_export("json"))
        self._export_md_btn = QPushButton("Export Markdown Report", self._content)
        self._export_md_btn.setProperty("secondary", True)
        self._export_md_btn.setEnabled(False)
        self._export_md_btn.clicked.connect(lambda: self._prompt_export("md"))

        btn_row.addWidget(self._run_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self._export_json_btn)
        btn_row.addWidget(self._export_md_btn)
        self._layout.addLayout(btn_row)

        # Dashboard result cards
        grid = QGridLayout()
        grid.setSpacing(10)
        self._category_card = StatusCard(
            "Classification Result",
            "Run diagnostics to evaluate evidence.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._source_card = StatusCard(
            "Evidence & Source",
            "No classification run yet.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._route_card = StatusCard(
            "Recommended Official Recovery Route",
            "Awaiting classification.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        grid.addWidget(self._category_card, 0, 0)
        grid.addWidget(self._source_card, 0, 1)
        grid.addWidget(self._route_card, 1, 0, 1, 2)
        self._layout.addLayout(grid)
        self._layout.addStretch(1)

    def _build_vid_pid_row(self) -> QWidget:
        row_widget = QWidget(self._content)
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(0, 0, 0, 0)
        self._usb_vid_input.setPlaceholderText("VID (e.g., 04E8)")
        self._usb_pid_input.setPlaceholderText("PID (e.g., 6860)")
        row.addWidget(self._usb_vid_input)
        row.addWidget(self._usb_pid_input)
        return row_widget

    def _parse_props(self) -> dict[str, str]:
        props: dict[str, str] = {}
        for line in self._props_input.toPlainText().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                if k.strip():
                    props[k.strip()] = v.strip()
        return props

    def run_classification(self) -> LockClassificationResult:
        """Execute LockClassificationEngine and update the diagnostic dashboard."""
        identity: DeviceIdentity | None = None
        if self._mfr_input.text().strip() or self._model_input.text().strip():
            identity = DeviceIdentity(
                device_id="manual-or-detected",
                manufacturer=self._mfr_input.text().strip() or "Unknown",
                model=self._model_input.text().strip() or "Unknown",
                android_version=self._android_input.text().strip() or None,
            )

        usb_info: dict[str, str] = {}
        if self._usb_vid_input.text().strip():
            usb_info["vid"] = self._usb_vid_input.text().strip()
        if self._usb_pid_input.text().strip():
            usb_info["pid"] = self._usb_pid_input.text().strip()

        result = self._engine.classify(
            LockClassificationInput(
                device_identity=identity,
                usb_info=usb_info,
                android_properties=self._parse_props(),
                user_lock_screen_text=self._lock_text_input.toPlainText(),
                setup_wizard_visible=self._setup_visible_chk.isChecked(),
                adb_accessible=self._adb_accessible_chk.isChecked(),
                oem_doc_reference=self._oem_doc_input.text(),
            )
        )
        self._last_result = result
        self._export_json_btn.setEnabled(True)
        self._export_md_btn.setEnabled(True)

        self._category_card.set_text(
            f"Category: {result.category.value} ({result.confidence:.0%})",
            f"{result.explanation}\nObserved (UTC): {result.observation_timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
        )
        ev_lines = "\n".join(f"• {e}" for e in result.evidence) or "• None"
        self._source_card.set_text(
            f"Sources: {result.evidence_source}",
            ev_lines,
        )
        self._route_card.set_text(
            "Recommended Official Recovery Route",
            result.recommended_official_route,
        )

        if self._on_log is not None:
            self._on_log(
                f"Lock classification: {result.category.value} "
                f"(confidence={result.confidence:.0%}, source={result.evidence_source})."
            )
        return result

    def _prompt_export(self, fmt: str) -> None:
        if self._last_result is None:
            return
        ext = "JSON (*.json)" if fmt == "json" else "Markdown (*.md)"
        file_path, _ = QFileDialog.getSaveFileName(self, "Export Diagnostic Report", "", ext)
        if not file_path:
            return
        self.export_last_report(Path(file_path), fmt=fmt)

    def export_last_report(self, output_path: Path, *, fmt: str = "json") -> Path:
        """Export the most recent LockClassificationResult to JSON or Markdown."""
        if self._last_result is None:
            raise RuntimeError("No classification result available to export.")
        if fmt == "md":
            saved = self._exporter.export_markdown(self._last_result, output_path)
        else:
            saved = self._exporter.export_json(self._last_result, output_path)
        if self._on_log is not None:
            self._on_log(f"Exported lock diagnostic report to {saved}.")
        return saved

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.frp_diagnostics"),
            "Evidence-based lock classification (no setup-screen assumptions, no bypasses). Unknown states remain UNKNOWN.",
        )
