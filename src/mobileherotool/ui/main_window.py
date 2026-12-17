"""Complete PySide6 desktop MainWindow for MobileHeroTool."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from mobileherotool import APP_NAME, __version__
from mobileherotool.backup.service import DefaultBackupManager
from mobileherotool.core.bootstrap import ApplicationContext
from mobileherotool.domain.models import DeviceEndpoint
from mobileherotool.domain.statuses import DiagnosticOutcome
from mobileherotool.diagnostics.android_diagnostics import (
    AndroidDiagnosticsService,
    AndroidUtilitiesService,
)
from mobileherotool.diagnostics.lock_classification import LockClassificationEngine
from mobileherotool.diagnostics.network_diagnostics import DefaultNetworkDiagnosticsService
from mobileherotool.firmware.inspector import DefaultFirmwareInspector
from mobileherotool.plugins.registry import DefaultPluginRegistry
from mobileherotool.recovery.previous_owner_service import PreviousOwnerRecoveryService
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService
from mobileherotool.reporting.lock_report import LockReportExporter
from mobileherotool.reporting.report_center import UnifiedReportService
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.services.device_service import DefaultDeviceService
from mobileherotool.services.driver_manager import DriverManagerService
from mobileherotool.services.help_center import HelpCenterService
from mobileherotool.ui.android_pages import (
    AndroidUtilitiesPage,
    DeviceInformationPage,
    NetworkToolsPage,
)
from mobileherotool.ui.backup_page import BackupRestorePage
from mobileherotool.ui.driver_manager_page import DriverManagerPage
from mobileherotool.ui.firmware_pages import FirmwareManagerPage, PartitionInspectorPage
from mobileherotool.ui.frp_diagnostics_page import FrpDiagnosticsPage
from mobileherotool.ui.help_center_page import HelpCenterPage
from mobileherotool.ui.reports_page import ReportsPage
from mobileherotool.ui.i18n import LanguageCode, Translator
from mobileherotool.ui.pages import (
    NAV_SECTIONS,
    BaseWorkspacePage,
    DashboardPage,
    ModulePlaceholderPage,
    OperationHistoryPage,
    SettingsPage,
)
from mobileherotool.ui.recovery_page import UsedDeviceRecoveryPage
from mobileherotool.ui.theme import ThemeName, get_stylesheet
from mobileherotool.ui.widgets import (
    LogoBadge,
    NotificationBar,
    OperationConsole,
)
from mobileherotool.ui.worker import QtWorkerRunner


class MainWindow(QMainWindow):
    """Primary desktop window for MobileHeroTool."""

    def __init__(self, context: ApplicationContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._worker = QtWorkerRunner()
        self._device_service = context.container.resolve(DefaultDeviceService)
        self._audit_repo = context.container.resolve(SqlAlchemyAuditLogRepository)
        self._recovery_service = context.container.resolve(DefaultRecoveryWorkflowService)
        self._previous_owner_service = context.container.resolve(PreviousOwnerRecoveryService)
        self._lock_engine = context.container.resolve(LockClassificationEngine)
        self._lock_exporter = context.container.resolve(LockReportExporter)
        self._android_diag = context.container.resolve(AndroidDiagnosticsService)
        self._android_utils = context.container.resolve(AndroidUtilitiesService)
        self._network_diag = context.container.resolve(DefaultNetworkDiagnosticsService)
        self._backup_manager = context.container.resolve(DefaultBackupManager)
        self._firmware_inspector = context.container.resolve(DefaultFirmwareInspector)
        self._unified_reports = context.container.resolve(UnifiedReportService)
        self._help_center = context.container.resolve(HelpCenterService)
        self._driver_manager = context.container.resolve(DriverManagerService)
        self._discovered_endpoints: list[DeviceEndpoint] = []

        prefs = self._safe_load_preferences()
        initial_lang: LanguageCode = (
            prefs.get("language")
            if prefs.get("language") in ("en", "ar")
            else context.config_manager.settings.language  # type: ignore[assignment]
        )
        initial_theme: ThemeName = (
            prefs.get("theme") if prefs.get("theme") in ("dark", "light") else "dark"
        )

        self._translator = Translator(initial_lang)
        self._theme: ThemeName = initial_theme
        self._pages: list[BaseWorkspacePage] = []

        self.setMinimumSize(1120, 720)
        self._build_ui()
        self._apply_theme(self._theme)
        self._apply_language(self._translator.language)
        self._update_connection_status(0)

        self._console.append_log(
            f"MobileHeroTool v{__version__} initialized ({context.state_manager.lifecycle_state.value})."
        )

    def _safe_load_preferences(self) -> dict[str, object]:
        try:
            return self._context.config_manager.load_preferences()
        except Exception:
            return {}

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootContainer")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Header bar
        header = QFrame(root)
        header.setObjectName("HeaderBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 10, 16, 10)
        header_layout.setSpacing(12)

        self._logo = LogoBadge(36, header)
        header_layout.addWidget(self._logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        self._title_label = QLabel(f"{APP_NAME} v{__version__}", header)
        self._title_label.setObjectName("AppTitle")
        self._subtitle_label = QLabel(self._translator.t("app.subtitle"), header)
        self._subtitle_label.setObjectName("SectionSubtitle")
        title_col.addWidget(self._title_label)
        title_col.addWidget(self._subtitle_label)
        header_layout.addLayout(title_col)

        header_layout.addStretch(1)

        self._connection_badge = QLabel(header)
        self._connection_badge.setObjectName("ConnectionBadge")
        header_layout.addWidget(self._connection_badge)

        self._device_selector = QComboBox(header)
        self._device_selector.setObjectName("DeviceSelector")
        header_layout.addWidget(self._device_selector)

        self._scan_btn = QPushButton(self._translator.t("header.refresh_devices"), header)
        self._scan_btn.clicked.connect(self.scan_devices)
        header_layout.addWidget(self._scan_btn)

        self._lang_toggle_btn = QPushButton("AR / EN", header)
        self._lang_toggle_btn.setProperty("secondary", True)
        self._lang_toggle_btn.clicked.connect(self.toggle_language)
        header_layout.addWidget(self._lang_toggle_btn)

        self._theme_toggle_btn = QPushButton("Theme", header)
        self._theme_toggle_btn.setProperty("secondary", True)
        self._theme_toggle_btn.clicked.connect(self.toggle_theme)
        header_layout.addWidget(self._theme_toggle_btn)

        root_layout.addWidget(header)

        # Horizontal splitter: Sidebar | (Notification + Workspace + Bottom Console)
        self._h_splitter = QSplitter(Qt.Orientation.Horizontal, root)

        self._sidebar = QListWidget(self._h_splitter)
        self._sidebar.setObjectName("SidebarList")
        self._sidebar.setFixedWidth(235)
        for spec in NAV_SECTIONS:
            item = QListWidgetItem(self._translator.t(spec.title_key))
            item.setData(Qt.ItemDataRole.UserRole, spec.key)
            self._sidebar.addItem(item)
        self._sidebar.currentRowChanged.connect(self._on_nav_changed)

        right_panel = QWidget(self._h_splitter)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(12, 10, 12, 8)
        right_layout.setSpacing(8)

        self._notification_bar = NotificationBar(
            self._translator.t("notification.ready"),
            self._translator.t("notification.dismiss"),
            right_panel,
        )
        right_layout.addWidget(self._notification_bar)

        self._v_splitter = QSplitter(Qt.Orientation.Vertical, right_panel)
        self._workspace_stack = QStackedWidget(self._v_splitter)
        self._build_pages()

        self._console = OperationConsole(
            self._translator.t("console.title"),
            self._translator.t("console.clear"),
            self._v_splitter,
        )
        self._v_splitter.setStretchFactor(0, 4)
        self._v_splitter.setStretchFactor(1, 1)
        self._v_splitter.setSizes([500, 150])

        right_layout.addWidget(self._v_splitter, 1)

        self._h_splitter.setStretchFactor(0, 0)
        self._h_splitter.setStretchFactor(1, 1)
        root_layout.addWidget(self._h_splitter, 1)

        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar(self))
        self._sidebar.setCurrentRow(0)

    def _build_pages(self) -> None:
        for spec in NAV_SECTIONS:
            page: BaseWorkspacePage
            if spec.key == "dashboard":
                page = DashboardPage(
                    self._context,
                    self._translator,
                    on_scan_devices=self.scan_devices,
                    parent=self._workspace_stack,
                )
            elif spec.key == "used_device_recovery":
                self._recovery_page = UsedDeviceRecoveryPage(
                    self._recovery_service,
                    self._translator,
                    previous_owner_service=self._previous_owner_service,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._recovery_page
            elif spec.key == "frp_diagnostics":
                self._frp_page = FrpDiagnosticsPage(
                    self._lock_engine,
                    self._lock_exporter,
                    self._translator,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._frp_page
            elif spec.key == "device_information":
                self._device_info_page = DeviceInformationPage(
                    self._android_diag,
                    self._translator,
                    get_active_endpoint=self.active_endpoint,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._device_info_page
            elif spec.key == "network_tools":
                self._network_page = NetworkToolsPage(
                    self._network_diag,
                    self._translator,
                    get_active_endpoint=self.active_endpoint,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._network_page
            elif spec.key == "backup_restore":
                self._backup_page = BackupRestorePage(
                    self._backup_manager,
                    self._translator,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._backup_page
            elif spec.key == "firmware_manager":
                if not hasattr(self, "_partition_page"):
                    self._partition_page = PartitionInspectorPage(
                        self._translator,
                        parent=self._workspace_stack,
                    )
                self._firmware_page = FirmwareManagerPage(
                    self._firmware_inspector,
                    self._translator,
                    on_partitions_loaded=self._partition_page.load_partitions,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._firmware_page
            elif spec.key == "partition_inspector":
                if not hasattr(self, "_partition_page"):
                    self._partition_page = PartitionInspectorPage(
                        self._translator,
                        parent=self._workspace_stack,
                    )
                page = self._partition_page
            elif spec.key == "android_utilities":
                self._utilities_page = AndroidUtilitiesPage(
                    self._android_diag,
                    self._android_utils,
                    self._translator,
                    get_active_endpoint=self.active_endpoint,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._utilities_page
            elif spec.key == "device_manager":
                page = ModulePlaceholderPage(
                    spec,
                    self._translator,
                    on_scan_devices=self.scan_devices,
                    parent=self._workspace_stack,
                )
            elif spec.key == "operation_history":
                self._history_page = OperationHistoryPage(
                    self._audit_repo,
                    self._translator,
                    on_refresh=self.refresh_operation_history,
                    parent=self._workspace_stack,
                )
                page = self._history_page
            elif spec.key == "reports":
                self._reports_page = ReportsPage(
                    self._context,
                    self._unified_reports,
                    self._translator,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._reports_page
            elif spec.key == "tutorials":
                self._help_page = HelpCenterPage(
                    self._help_center,
                    self._translator,
                    parent=self._workspace_stack,
                )
                page = self._help_page
            elif spec.key == "driver_manager":
                self._driver_page = DriverManagerPage(
                    self._driver_manager,
                    self._translator,
                    on_log=lambda msg: self._console.append_log(msg),
                    parent=self._workspace_stack,
                )
                page = self._driver_page
            elif spec.key == "settings":
                self._settings_page = SettingsPage(
                    self._context,
                    self._translator,
                    current_theme=self._theme,
                    on_apply=self.apply_preferences,
                    parent=self._workspace_stack,
                )
                page = self._settings_page
            else:
                page = ModulePlaceholderPage(
                    spec,
                    self._translator,
                    parent=self._workspace_stack,
                )
            self._pages.append(page)
            self._workspace_stack.addWidget(page)

    @property
    def sidebar(self) -> QListWidget:
        return self._sidebar

    @property
    def workspace_stack(self) -> QStackedWidget:
        return self._workspace_stack

    @property
    def console(self) -> OperationConsole:
        return self._console

    @property
    def notification_bar(self) -> NotificationBar:
        return self._notification_bar

    @property
    def current_theme(self) -> ThemeName:
        return self._theme

    @property
    def current_language(self) -> LanguageCode:
        return self._translator.language

    def _on_nav_changed(self, index: int) -> None:
        if 0 <= index < self._workspace_stack.count():
            self._workspace_stack.setCurrentIndex(index)
            if NAV_SECTIONS[index].key == "operation_history":
                self.refresh_operation_history()

    def scan_devices(self) -> None:
        """Scan for connected devices off the UI thread via QtWorkerRunner."""
        self._scan_btn.setEnabled(False)
        self._console.append_log("Scanning device transports (ADB/Fastboot/USB/Serial)...")

        def _do_scan() -> list[DeviceEndpoint]:
            endpoints = self._device_service.discover_endpoints()
            self._audit_repo.record(
                event_type="DEVICE_SCAN",
                actor="ui",
                target="transports",
                outcome=DiagnosticOutcome.VERIFIED,
                details={"endpoints_found": len(endpoints)},
            )
            return endpoints

        def _on_done(endpoints: list[DeviceEndpoint]) -> None:
            self._scan_btn.setEnabled(True)
            self._update_device_selector(endpoints)
            self._update_connection_status(len(endpoints))
            self._console.append_log(f"Device scan completed: {len(endpoints)} endpoint(s) found.")
            self._notification_bar.show_message(
                self._translator.t("header.connected_fmt", count=len(endpoints))
                if endpoints
                else self._translator.t("header.no_device")
            )

        def _on_err(exc: Exception) -> None:
            self._scan_btn.setEnabled(True)
            self._console.append_log(f"Device scan failed: {exc}", level="ERROR")
            self._notification_bar.show_message(f"Device scan failed: {exc}")

        self._worker.submit("device_scan", _do_scan, on_success=_on_done, on_error=_on_err)

    def refresh_operation_history(self) -> None:
        """Reload audit log records from SQLite in a background worker."""
        self._worker.submit(
            "refresh_history",
            lambda: self._audit_repo.list_recent(limit=50),
            on_success=self._history_page.populate_rows,
            on_error=lambda exc: self._console.append_log(
                f"History load failed: {exc}", level="ERROR"
            ),
        )

    def active_endpoint(self) -> DeviceEndpoint | None:
        """Return the currently selected DeviceEndpoint in the header selector."""
        idx = self._device_selector.currentIndex()
        if idx < 0:
            return None
        endpoint_id = self._device_selector.itemData(idx)
        if not endpoint_id:
            return None
        return next(
            (ep for ep in self._discovered_endpoints if ep.endpoint_id == endpoint_id),
            None,
        )

    def _update_device_selector(self, endpoints: list[DeviceEndpoint]) -> None:
        self._discovered_endpoints = list(endpoints)
        self._device_selector.clear()
        if not endpoints:
            self._device_selector.addItem(self._translator.t("header.no_device"), None)
            return
        for ep in endpoints:
            label = f"{ep.transport.value} — {ep.serial_or_port} ({ep.mode.value})"
            self._device_selector.addItem(label, ep.endpoint_id)

    def _update_connection_status(self, count: int) -> None:
        if count == 0:
            text = self._translator.t("header.no_device")
            self._update_device_selector([])
        else:
            text = self._translator.t("header.connected_fmt", count=count)
        self._connection_badge.setText(text)
        snap = self._context.state_manager.snapshot()
        self.statusBar().showMessage(
            f"{self._translator.t('header.state_fmt', state=snap.lifecycle_state.value)} | {text}"
        )

    def toggle_language(self) -> None:
        """Toggle between English (LTR) and Arabic (RTL)."""
        next_lang: LanguageCode = "ar" if self._translator.language == "en" else "en"
        self.apply_preferences(next_lang, self._theme)

    def toggle_theme(self) -> None:
        """Toggle between Dark Navy & Blue and Light themes."""
        next_theme: ThemeName = "light" if self._theme == "dark" else "dark"
        self.apply_preferences(self._translator.language, next_theme)

    def apply_preferences(self, language: LanguageCode, theme: ThemeName) -> None:
        """Apply language and theme immediately and persist to ConfigManager."""
        self._apply_theme(theme)
        self._apply_language(language)
        self._settings_page.set_language_and_theme(language, theme)
        try:
            prefs = self._safe_load_preferences()
            prefs["language"] = language
            prefs["theme"] = theme
            self._context.config_manager.save_preferences(prefs)
        except Exception as exc:
            self._console.append_log(f"Failed to persist preferences: {exc}", level="WARNING")
        self._console.append_log(f"Preferences applied: language={language}, theme={theme}.")

    def _apply_theme(self, theme: ThemeName) -> None:
        self._theme = theme
        self.setStyleSheet(get_stylesheet(theme))
        self._theme_toggle_btn.setText("Light" if theme == "dark" else "Dark")

    def _apply_language(self, language: LanguageCode) -> None:
        self._translator.language = language
        direction = (
            Qt.LayoutDirection.RightToLeft if language == "ar" else Qt.LayoutDirection.LeftToRight
        )
        self.setLayoutDirection(direction)

        self.setWindowTitle(
            f"{self._translator.t('app.title')} v{__version__} — {self._translator.t('app.subtitle')}"
        )
        self._subtitle_label.setText(self._translator.t("app.subtitle"))
        self._scan_btn.setText(self._translator.t("header.refresh_devices"))
        self._notification_bar.set_dismiss_label(self._translator.t("notification.dismiss"))
        self._console.set_labels(
            self._translator.t("console.title"),
            self._translator.t("console.clear"),
        )

        for idx, spec in enumerate(NAV_SECTIONS):
            item = self._sidebar.item(idx)
            if item is not None:
                item.setText(self._translator.t(spec.title_key))

        for page in self._pages:
            page.retranslate(self._translator)

        self._update_connection_status(self._context.state_manager.connected_devices)

    def show_status_message(self, message: str) -> None:
        """MainView interface: display message in status bar."""
        self.statusBar().showMessage(message)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Ensure reliable shutdown when the main window closes."""
        self._context.logger.info("MainWindow close requested.")
        self._context.shutdown()
        event.accept()
