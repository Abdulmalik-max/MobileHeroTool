"""PySide6 Reports Center page supporting 6 report types x 4 formats in EN/AR."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from mobileherotool.core.bootstrap import ApplicationContext
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.reporting.report_center import (
    ReportFormat,
    ReportType,
    UnifiedReportService,
)
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader, StatusCard


class ReportsPage(BaseWorkspacePage):
    """Unified bilingual Reporting Center."""

    def __init__(
        self,
        context: ApplicationContext,
        report_service: UnifiedReportService,
        translator: Translator,
        *,
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._reports = report_service
        self._translator = translator
        self._on_log = on_log

        self._header = SectionHeader(
            translator.t("reports.title"),
            translator.t("reports.subtitle"),
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        form = QFormLayout()
        self._type_lbl = QLabel(translator.t("reports.type_label"), self._content)
        self._type_combo = QComboBox(self._content)
        for rt in ReportType:
            self._type_combo.addItem(rt.value, rt)

        self._fmt_lbl = QLabel(translator.t("reports.format_label"), self._content)
        self._fmt_combo = QComboBox(self._content)
        for rf in ReportFormat:
            self._fmt_combo.addItem(rf.value, rf)

        self._lang_lbl = QLabel(translator.t("reports.language_label"), self._content)
        self._lang_combo = QComboBox(self._content)
        self._lang_combo.addItem("English", "en")
        self._lang_combo.addItem("العربية", "ar")

        form.addRow(self._type_lbl, self._type_combo)
        form.addRow(self._fmt_lbl, self._fmt_combo)
        form.addRow(self._lang_lbl, self._lang_combo)
        self._layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._export_btn = QPushButton(translator.t("reports.export_btn"), self._content)
        self._export_btn.clicked.connect(self._prompt_export)
        btn_row.addWidget(self._export_btn)
        self._layout.addLayout(btn_row)

        self._preview_card = StatusCard(
            translator.t("reports.title"),
            translator.t("reports.subtitle"),
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._layout.addWidget(self._preview_card)
        self._layout.addStretch(1)

    def _collect_live_payload(self, report_type: ReportType) -> dict[str, object]:
        snap = self._context.state_manager.snapshot()
        audit_repo = self._context.container.resolve(SqlAlchemyAuditLogRepository)
        recent_audits = audit_repo.list_recent(limit=10)
        return {
            "Report Category": report_type.value,
            "Application State": snap.lifecycle_state.value,
            "Connected Devices": self._translator.format_number(snap.connected_devices),
            "Audit Events Recorded": self._translator.format_number(len(recent_audits)),
            "Python Environment": self._context.environment_report.python_version,
        }

    def _prompt_export(self) -> None:
        fmt = ReportFormat(self._fmt_combo.currentData())
        ext = f"{fmt.value} (*.{fmt.value.lower()})"
        path, _ = QFileDialog.getSaveFileName(self, self._translator.t("reports.export_btn"), "", ext)
        if not path:
            return
        self.export_to_path(Path(path))

    def export_to_path(self, output_path: Path) -> Path:
        rt = ReportType(self._type_combo.currentData())
        fmt = ReportFormat(self._fmt_combo.currentData())
        lang = str(self._lang_combo.currentData())
        payload = self._collect_live_payload(rt)
        saved = self._reports.export_report(rt, fmt, payload, output_path, language=lang)
        self._preview_card.set_text(
            f"{rt.value} ({fmt.value})",
            f"Saved: {saved}",
        )
        if self._on_log:
            self._on_log(f"Exported {rt.value} report ({fmt.value}, lang={lang}) to {saved}.")
        return saved

    def retranslate(self, translator: Translator) -> None:
        self._translator = translator
        self._header.set_text(translator.t("reports.title"), translator.t("reports.subtitle"))
        self._type_lbl.setText(translator.t("reports.type_label"))
        self._fmt_lbl.setText(translator.t("reports.format_label"))
        self._lang_lbl.setText(translator.t("reports.language_label"))
        self._export_btn.setText(translator.t("reports.export_btn"))
