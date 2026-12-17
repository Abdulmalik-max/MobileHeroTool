"""Workspace pages for all 20 MobileHeroTool sidebar sections."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mobileherotool.core.bootstrap import ApplicationContext
from mobileherotool.db.models import AuditLogRecord
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.ui.i18n import LanguageCode, Translator
from mobileherotool.ui.theme import ThemeName
from mobileherotool.ui.widgets import SectionHeader, StatusCard


@dataclass(frozen=True)
class NavSectionSpec:
    """Metadata for a sidebar navigation section."""

    key: str
    title_key: str
    status: FeatureStatus


NAV_SECTIONS: tuple[NavSectionSpec, ...] = (
    NavSectionSpec("dashboard", "nav.dashboard", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("used_device_recovery", "nav.used_device_recovery", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("frp_diagnostics", "nav.frp_diagnostics", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("device_manager", "nav.device_manager", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("device_information", "nav.device_information", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("samsung", "nav.samsung", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("qualcomm", "nav.qualcomm", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("mediatek", "nav.mediatek", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("unisoc", "nav.unisoc", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("network_tools", "nav.network_tools", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("backup_restore", "nav.backup_restore", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("firmware_manager", "nav.firmware_manager", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("partition_inspector", "nav.partition_inspector", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("boot_recovery", "nav.boot_recovery", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("android_utilities", "nav.android_utilities", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("reports", "nav.reports", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("operation_history", "nav.operation_history", FeatureStatus.IMPLEMENTED),
    NavSectionSpec("tutorials", "nav.tutorials", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("driver_manager", "nav.driver_manager", FeatureStatus.NOT_AVAILABLE),
    NavSectionSpec("settings", "nav.settings", FeatureStatus.IMPLEMENTED),
)


class BaseWorkspacePage(QScrollArea):
    """Scrollable base page for all workspace sections."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("WorkspaceScroll")
        self.setWidgetResizable(True)
        self._content = QWidget(self)
        self._content.setObjectName("WorkspaceContent")
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(20, 20, 20, 20)
        self._layout.setSpacing(14)
        self.setWidget(self._content)

    def retranslate(self, translator: Translator) -> None:
        """Update visible strings when language changes."""
        del translator


class DashboardPage(BaseWorkspacePage):
    """Overview dashboard displaying real platform status and device scan trigger."""

    def __init__(
        self,
        context: ApplicationContext,
        translator: Translator,
        on_scan_devices: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._header = SectionHeader(
            translator.t("nav.dashboard"),
            translator.t("app.subtitle"),
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        grid = QGridLayout()
        grid.setSpacing(12)
        env = context.environment_report
        settings = context.config_manager.settings

        self._env_card = StatusCard(
            translator.t("dashboard.env_card"),
            f"Python {env.python_version} | {env.platform_system} {env.platform_machine}",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._db_card = StatusCard(
            translator.t("dashboard.db_card"),
            str(settings.resolved_db_path),
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._adapters_card = StatusCard(
            translator.t("dashboard.adapters_card"),
            "ADB, Fastboot, Windows USB, Serial, and MTP discovery adapters active.",
            FeatureStatus.IMPLEMENTED,
            action_label=translator.t("header.refresh_devices"),
            on_action=on_scan_devices,
            parent=self._content,
        )
        self._recovery_card = StatusCard(
            translator.t("dashboard.recovery_card"),
            "Case tracking, encrypted vault, seller communication, and previous-owner wizard active.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._frp_card = StatusCard(
            translator.t("dashboard.frp_card"),
            "Evidence-based 7-category Lock Classification Engine and report export active.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._security_card = StatusCard(
            translator.t("dashboard.security_card"),
            "Masking, audit logging, and path/argument policies active.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )

        grid.addWidget(self._env_card, 0, 0)
        grid.addWidget(self._db_card, 0, 1)
        grid.addWidget(self._adapters_card, 1, 0)
        grid.addWidget(self._recovery_card, 1, 1)
        grid.addWidget(self._frp_card, 2, 0)
        grid.addWidget(self._security_card, 2, 1)

        self._layout.addLayout(grid)
        self._layout.addStretch(1)

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(translator.t("nav.dashboard"), translator.t("app.subtitle"))
        env = self._context.environment_report
        settings = self._context.config_manager.settings
        self._env_card.set_text(
            translator.t("dashboard.env_card"),
            f"Python {env.python_version} | {env.platform_system} {env.platform_machine}",
        )
        self._db_card.set_text(
            translator.t("dashboard.db_card"),
            str(settings.resolved_db_path),
        )
        self._adapters_card.set_text(
            translator.t("dashboard.adapters_card"),
            "ADB, Fastboot, Windows USB, Serial, and MTP discovery adapters active.",
            translator.t("header.refresh_devices"),
        )
        self._recovery_card.set_text(
            translator.t("dashboard.recovery_card"),
            "Case tracking, encrypted vault, seller communication, and previous-owner wizard active.",
        )
        self._frp_card.set_text(
            translator.t("dashboard.frp_card"),
            "Evidence-based 7-category Lock Classification Engine and report export active.",
        )
        self._security_card.set_text(
            translator.t("dashboard.security_card"),
            "Masking, audit logging, and path/argument policies active.",
        )


class ModulePlaceholderPage(BaseWorkspacePage):
    """Honest module page for sections whose hardware/workflow backend is upcoming."""

    def __init__(
        self,
        spec: NavSectionSpec,
        translator: Translator,
        *,
        on_scan_devices: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._spec = spec
        self._header = SectionHeader(
            translator.t(spec.title_key),
            translator.t("module.not_available_note"),
            spec.status,
            self._content,
        )
        self._layout.addWidget(self._header)

        action_label = translator.t("header.refresh_devices") if on_scan_devices else None
        self._card = StatusCard(
            translator.t(spec.title_key),
            translator.t("module.not_available_note"),
            spec.status,
            action_label=action_label,
            on_action=on_scan_devices,
            parent=self._content,
        )
        self._layout.addWidget(self._card)
        self._layout.addStretch(1)

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t(self._spec.title_key),
            translator.t("module.not_available_note"),
        )
        self._card.set_text(
            translator.t(self._spec.title_key),
            translator.t("module.not_available_note"),
            translator.t("header.refresh_devices"),
        )


class OperationHistoryPage(BaseWorkspacePage):
    """Displays real audit log entries stored in SQLite."""

    def __init__(
        self,
        audit_repo: SqlAlchemyAuditLogRepository,
        translator: Translator,
        on_refresh: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._audit_repo = audit_repo
        self._header = SectionHeader(
            translator.t("nav.operation_history"),
            "SQLite AuditLogRecord entries",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        toolbar = QHBoxLayout()
        toolbar.addStretch(1)
        self._refresh_btn = QPushButton(translator.t("action.refresh_history"), self._content)
        self._refresh_btn.clicked.connect(on_refresh)
        toolbar.addWidget(self._refresh_btn)
        self._layout.addLayout(toolbar)

        self._table = QTableWidget(0, 5, self._content)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._set_headers(translator)
        self._layout.addWidget(self._table, 1)

        self.populate_rows(self._audit_repo.list_recent(limit=50))

    def _set_headers(self, translator: Translator) -> None:
        self._table.setHorizontalHeaderLabels(
            [
                translator.t("history.col_time"),
                translator.t("history.col_event"),
                translator.t("history.col_actor"),
                translator.t("history.col_target"),
                translator.t("history.col_outcome"),
            ]
        )

    def populate_rows(self, records: list[AuditLogRecord]) -> None:
        """Populate table rows from SQLite audit records."""
        self._table.setRowCount(len(records))
        for row_idx, rec in enumerate(records):
            ts_str = rec.created_at.strftime("%Y-%m-%d %H:%M:%S") if rec.created_at else ""
            values = [
                ts_str,
                rec.event_type,
                rec.actor,
                rec.target or "",
                rec.outcome,
            ]
            for col_idx, val in enumerate(values):
                self._table.setItem(row_idx, col_idx, QTableWidgetItem(val))

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.operation_history"),
            "SQLite AuditLogRecord entries",
        )
        self._refresh_btn.setText(translator.t("action.refresh_history"))
        self._set_headers(translator)


class SettingsPage(BaseWorkspacePage):
    """Real application settings page for language, theme, and Windows paths."""

    def __init__(
        self,
        context: ApplicationContext,
        translator: Translator,
        current_theme: ThemeName,
        on_apply: Callable[[LanguageCode, ThemeName], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._on_apply = on_apply

        self._header = SectionHeader(
            translator.t("nav.settings"),
            translator.t("settings.paths_title"),
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        form = QFormLayout()
        form.setSpacing(10)

        self._lang_label = QLabel(translator.t("settings.language"), self._content)
        self._lang_combo = QComboBox(self._content)
        self._lang_combo.addItem(translator.t("settings.lang_en"), "en")
        self._lang_combo.addItem(translator.t("settings.lang_ar"), "ar")
        lang_idx = self._lang_combo.findData(translator.language)
        if lang_idx >= 0:
            self._lang_combo.setCurrentIndex(lang_idx)

        self._theme_label = QLabel(translator.t("settings.theme"), self._content)
        self._theme_combo = QComboBox(self._content)
        self._theme_combo.addItem(translator.t("settings.theme_dark"), "dark")
        self._theme_combo.addItem(translator.t("settings.theme_light"), "light")
        theme_idx = self._theme_combo.findData(current_theme)
        if theme_idx >= 0:
            self._theme_combo.setCurrentIndex(theme_idx)

        form.addRow(self._lang_label, self._lang_combo)
        form.addRow(self._theme_label, self._theme_combo)
        self._layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._apply_btn = QPushButton(translator.t("action.apply_settings"), self._content)
        self._apply_btn.clicked.connect(self._handle_apply)
        btn_row.addWidget(self._apply_btn)
        self._layout.addLayout(btn_row)

        settings = context.config_manager.settings
        paths_summary = (
            f"Data: {settings.data_dir}\n"
            f"Config: {settings.config_dir}\n"
            f"Logs: {settings.log_dir}\n"
            f"Database: {settings.resolved_db_path}"
        )
        self._paths_card = StatusCard(
            translator.t("settings.paths_title"),
            paths_summary,
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._layout.addWidget(self._paths_card)
        self._layout.addStretch(1)

    def _handle_apply(self) -> None:
        lang: LanguageCode = self._lang_combo.currentData()
        theme: ThemeName = self._theme_combo.currentData()
        self._on_apply(lang, theme)

    def set_language_and_theme(self, lang: LanguageCode, theme: ThemeName) -> None:
        lang_idx = self._lang_combo.findData(lang)
        if lang_idx >= 0:
            self._lang_combo.setCurrentIndex(lang_idx)
        theme_idx = self._theme_combo.findData(theme)
        if theme_idx >= 0:
            self._theme_combo.setCurrentIndex(theme_idx)

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.settings"),
            translator.t("settings.paths_title"),
        )
        self._lang_label.setText(translator.t("settings.language"))
        self._theme_label.setText(translator.t("settings.theme"))
        self._lang_combo.setItemText(0, translator.t("settings.lang_en"))
        self._lang_combo.setItemText(1, translator.t("settings.lang_ar"))
        self._theme_combo.setItemText(0, translator.t("settings.theme_dark"))
        self._theme_combo.setItemText(1, translator.t("settings.theme_light"))
        self._apply_btn.setText(translator.t("action.apply_settings"))
        settings = self._context.config_manager.settings
        self._paths_card.set_text(
            translator.t("settings.paths_title"),
            (
                f"Data: {settings.data_dir}\n"
                f"Config: {settings.config_dir}\n"
                f"Logs: {settings.log_dir}\n"
                f"Database: {settings.resolved_db_path}"
            ),
        )
