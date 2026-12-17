"""PySide6 UI pages for Device Information, Network Tools, and Android Utilities."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QWidget,
)

from mobileherotool.diagnostics.android_diagnostics import (
    AndroidDeviceOverview,
    AndroidDiagnosticsService,
    AndroidUtilitiesService,
)
from mobileherotool.diagnostics.network_diagnostics import (
    DefaultNetworkDiagnosticsService,
    NetworkDiagnosticReport,
)
from mobileherotool.domain.models import DeviceEndpoint
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader, StatusCard


class DeviceInformationPage(BaseWorkspacePage):
    """Device Overview, Diagnostic Screen, and Exportable Diagnostic Reports."""

    def __init__(
        self,
        diag_service: AndroidDiagnosticsService,
        translator: Translator,
        *,
        get_active_endpoint: Callable[[], DeviceEndpoint | None],
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._diag = diag_service
        self._get_endpoint = get_active_endpoint
        self._on_log = on_log
        self._last_overview: AndroidDeviceOverview | None = None

        self._header = SectionHeader(
            translator.t("nav.device_information"),
            "Authorized device overview, hardware/battery/storage/RAM diagnostics, and report export.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        btn_row = QHBoxLayout()
        self._collect_btn = QPushButton("Collect Device Diagnostics", self._content)
        self._collect_btn.clicked.connect(self.collect_diagnostics)
        self._export_json_btn = QPushButton("Export JSON Report", self._content)
        self._export_json_btn.setProperty("secondary", True)
        self._export_json_btn.setEnabled(False)
        self._export_json_btn.clicked.connect(lambda: self._prompt_export("json"))
        self._export_md_btn = QPushButton("Export Markdown Report", self._content)
        self._export_md_btn.setProperty("secondary", True)
        self._export_md_btn.setEnabled(False)
        self._export_md_btn.clicked.connect(lambda: self._prompt_export("md"))

        btn_row.addWidget(self._collect_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self._export_json_btn)
        btn_row.addWidget(self._export_md_btn)
        self._layout.addLayout(btn_row)

        grid = QGridLayout()
        grid.setSpacing(10)
        self._os_card = StatusCard(
            "OS & Build",
            "No device diagnostics collected yet.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._hw_card = StatusCard(
            "Hardware & Kernel",
            "Awaiting authorized device.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._power_card = StatusCard(
            "Battery & Storage",
            "Awaiting authorized device.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._ram_sim_card = StatusCard(
            "RAM, Locale & SIM",
            "Awaiting authorized device.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        grid.addWidget(self._os_card, 0, 0)
        grid.addWidget(self._hw_card, 0, 1)
        grid.addWidget(self._power_card, 1, 0)
        grid.addWidget(self._ram_sim_card, 1, 1)
        self._layout.addLayout(grid)
        self._layout.addStretch(1)

    def collect_diagnostics(self) -> AndroidDeviceOverview | None:
        ep = self._get_endpoint()
        if ep is None:
            if self._on_log:
                self._on_log("No active ADB device selected for diagnostics.")
            return None
        overview = self._diag.collect_overview(ep)
        self._last_overview = overview
        self._export_json_btn.setEnabled(True)
        self._export_md_btn.setEnabled(True)

        self._os_card.set_text(
            f"{overview.manufacturer} {overview.model} (Android {overview.android_version})",
            f"Patch: {overview.security_patch}\nFingerprint: {overview.build_fingerprint}",
        )
        self._hw_card.set_text(
            f"Hardware: {overview.hardware}",
            f"Baseband: {overview.baseband}\nKernel: {overview.kernel}",
        )
        self._power_card.set_text(
            f"Battery: {overview.battery.level_percent}% ({overview.battery.status})",
            f"Storage /data: {overview.storage.used} / {overview.storage.size} (Free: {overview.storage.available})",
        )
        self._ram_sim_card.set_text(
            f"RAM Total: {overview.ram.total_kb} kB | Avail: {overview.ram.available_kb} kB",
            f"Locale: {overview.locale} | SIM: {overview.network.sim_state}",
        )
        if self._on_log:
            self._on_log(
                f"Collected Android diagnostics for {overview.model} (outcome={overview.outcome.value})."
            )
        return overview

    def _prompt_export(self, fmt: str) -> None:
        if self._last_overview is None:
            return
        ext = "JSON (*.json)" if fmt == "json" else "Markdown (*.md)"
        path, _ = QFileDialog.getSaveFileName(self, "Export Android Diagnostic Report", "", ext)
        if not path:
            return
        saved = self._diag.export_diagnostic_report(self._last_overview, Path(path), fmt=fmt)
        if self._on_log:
            self._on_log(f"Exported Android diagnostic report to {saved}.")

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.device_information"),
            "Authorized device overview, hardware/battery/storage/RAM diagnostics, and report export.",
        )


class NetworkToolsPage(BaseWorkspacePage):
    """Authorized Android network, SIM, APN, LTE, IMS, VoLTE, and CSC diagnostics."""

    def __init__(
        self,
        net_service: DefaultNetworkDiagnosticsService,
        translator: Translator,
        *,
        get_active_endpoint: Callable[[], DeviceEndpoint | None],
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._net = net_service
        self._get_endpoint = get_active_endpoint
        self._on_log = on_log
        self._last_report: NetworkDiagnosticReport | None = None

        self._header = SectionHeader(
            translator.t("nav.network_tools"),
            "Read-only Carrier, Dual-SIM, APN, Preferred Mode, LTE, Bands, IMS, VoLTE, and CSC diagnostics.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        btn_row = QHBoxLayout()
        self._check_btn = QPushButton("Run Network Diagnostics", self._content)
        self._check_btn.clicked.connect(self.check_network)
        self._export_json_btn = QPushButton("Export JSON Report", self._content)
        self._export_json_btn.setProperty("secondary", True)
        self._export_json_btn.setEnabled(False)
        self._export_json_btn.clicked.connect(lambda: self._prompt_export("json"))
        self._export_md_btn = QPushButton("Export Markdown Report", self._content)
        self._export_md_btn.setProperty("secondary", True)
        self._export_md_btn.setEnabled(False)
        self._export_md_btn.clicked.connect(lambda: self._prompt_export("md"))
        btn_row.addWidget(self._check_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self._export_json_btn)
        btn_row.addWidget(self._export_md_btn)
        self._layout.addLayout(btn_row)

        grid = QGridLayout()
        grid.setSpacing(10)
        self._carrier_card = StatusCard(
            "Carrier & Dual-SIM",
            "Connect an authorized ADB device and click Run Network Diagnostics.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._lte_ims_card = StatusCard(
            "LTE, Bands, IMS & VoLTE",
            "Awaiting authorized device.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._csc_apn_card = StatusCard(
            "CSC, Preferred Mode & APNs",
            "Awaiting authorized device.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._trouble_card = StatusCard(
            "Network Troubleshooting",
            "Awaiting authorized device.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        grid.addWidget(self._carrier_card, 0, 0)
        grid.addWidget(self._lte_ims_card, 0, 1)
        grid.addWidget(self._csc_apn_card, 1, 0)
        grid.addWidget(self._trouble_card, 1, 1)
        self._layout.addLayout(grid)
        self._layout.addStretch(1)

    def check_network(self) -> NetworkDiagnosticReport | None:
        ep = self._get_endpoint()
        if ep is None:
            if self._on_log:
                self._on_log("No active ADB device selected for network check.")
            return None
        report = self._net.inspect_network(ep)
        self._last_report = report
        self._export_json_btn.setEnabled(True)
        self._export_md_btn.setEnabled(True)

        slots_desc = ", ".join(
            f"SIM{s.slot_index}:{s.state}" for s in report.sim_slots
        )
        self._carrier_card.set_text(
            f"Carrier: {report.carrier_name} | Dual-SIM: {report.is_dual_sim}",
            f"MCC/MNC: {report.carrier_numeric or 'N/A'}\nSlots: {slots_desc}",
        )
        self._lte_ims_card.set_text(
            f"IMS: {report.ims_status} | VoLTE: {report.volte_status}",
            f"LTE RSRP/RSRQ: {report.lte_info.rsrp} / {report.lte_info.rsrq}\nBands: {', '.join(report.supported_bands) or 'UNKNOWN'}",
        )
        self._csc_apn_card.set_text(
            f"CSC: {report.csc_info.sales_code} | Mode: {report.preferred_network_mode}",
            f"CSC Ver: {report.csc_info.csc_version} | APNs found: {len(report.apn_entries)}",
        )
        self._trouble_card.set_text(
            "Network Troubleshooting",
            "\n".join(f"• {f}" for f in report.troubleshooting_findings),
        )
        if self._on_log:
            self._on_log(
                f"Network diagnostics: Carrier={report.carrier_name}, IMS={report.ims_status}, VoLTE={report.volte_status}."
            )
        return report

    def _prompt_export(self, fmt: str) -> None:
        if self._last_report is None:
            return
        ext = "JSON (*.json)" if fmt == "json" else "Markdown (*.md)"
        path, _ = QFileDialog.getSaveFileName(self, "Export Network Diagnostic Report", "", ext)
        if not path:
            return
        saved = self._net.export_configuration_report(self._last_report, Path(path), fmt=fmt)
        if self._on_log:
            self._on_log(f"Exported network diagnostic report to {saved}.")

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.network_tools"),
            "Read-only Carrier, Dual-SIM, APN, Preferred Mode, LTE, Bands, IMS, VoLTE, and CSC diagnostics.",
        )


class AndroidUtilitiesPage(BaseWorkspacePage):
    """Application Manager, File Manager, Settings Inspection, Logs, and Authorized Restart."""

    def __init__(
        self,
        diag_service: AndroidDiagnosticsService,
        utils_service: AndroidUtilitiesService,
        translator: Translator,
        *,
        get_active_endpoint: Callable[[], DeviceEndpoint | None],
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._diag = diag_service
        self._utils = utils_service
        self._get_endpoint = get_active_endpoint
        self._on_log = on_log

        self._header = SectionHeader(
            translator.t("nav.android_utilities"),
            "Authorized Application Manager, File Transfer, Settings Inspection, Logcat Collection, and Confirmed Restart.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        self._tabs = QTabWidget(self._content)
        self._build_app_manager_tab()
        self._build_file_manager_tab()
        self._build_settings_logs_tab()
        self._layout.addWidget(self._tabs, 1)

    def _build_app_manager_tab(self) -> None:
        tab = QWidget(self._tabs)
        from PySide6.QtWidgets import QVBoxLayout

        layout = QVBoxLayout(tab)
        top = QHBoxLayout()
        self._list_apps_btn = QPushButton("List Installed Apps", tab)
        self._list_apps_btn.clicked.connect(self.refresh_apps)
        self._install_apk_btn = QPushButton("Install APK...", tab)
        self._install_apk_btn.clicked.connect(self._prompt_install_apk)
        top.addWidget(self._list_apps_btn)
        top.addWidget(self._install_apk_btn)
        top.addStretch(1)
        layout.addLayout(top)

        self._apps_table = QTableWidget(0, 2, tab)
        self._apps_table.setHorizontalHeaderLabels(["Package Name", "APK Path"])
        self._apps_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._apps_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._apps_table, 1)
        self._tabs.addTab(tab, "Application Manager")

    def _build_file_manager_tab(self) -> None:
        tab = QWidget(self._tabs)
        form = QFormLayout(tab)
        self._remote_path_input = QLineEdit("/sdcard/Download/", tab)
        self._push_btn = QPushButton("Push Local File to Device...", tab)
        self._push_btn.clicked.connect(self._prompt_push)
        self._pull_btn = QPushButton("Pull Remote File from Device...", tab)
        self._pull_btn.clicked.connect(self._prompt_pull)
        form.addRow("Remote Android Path:", self._remote_path_input)
        form.addRow("", self._push_btn)
        form.addRow("", self._pull_btn)
        self._tabs.addTab(tab, "File Manager")

    def _build_settings_logs_tab(self) -> None:
        tab = QWidget(self._tabs)
        from PySide6.QtWidgets import QVBoxLayout

        layout = QVBoxLayout(tab)
        top = QHBoxLayout()
        self._ns_combo = QComboBox(tab)
        for ns in ("system", "secure", "global"):
            self._ns_combo.addItem(ns, ns)
        self._inspect_settings_btn = QPushButton("Inspect Settings", tab)
        self._inspect_settings_btn.clicked.connect(self.refresh_settings)
        self._collect_logs_btn = QPushButton("Save Masked Logcat...", tab)
        self._collect_logs_btn.clicked.connect(self._prompt_save_logs)
        self._reboot_btn = QPushButton("Restart Device (Confirmed)", tab)
        self._reboot_btn.clicked.connect(self._prompt_restart)

        top.addWidget(QLabel("Namespace:", tab))
        top.addWidget(self._ns_combo)
        top.addWidget(self._inspect_settings_btn)
        top.addWidget(self._collect_logs_btn)
        top.addStretch(1)
        top.addWidget(self._reboot_btn)
        layout.addLayout(top)

        self._settings_table = QTableWidget(0, 2, tab)
        self._settings_table.setHorizontalHeaderLabels(["Setting Key", "Value (Masked)"])
        self._settings_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._settings_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._settings_table, 1)
        self._tabs.addTab(tab, "Settings, Logs & Restart")

    def refresh_apps(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        apps = self._diag.list_installed_apps(ep)
        self._apps_table.setRowCount(len(apps))
        for r, app in enumerate(apps):
            self._apps_table.setItem(r, 0, QTableWidgetItem(app.package_name))
            self._apps_table.setItem(r, 1, QTableWidgetItem(app.apk_path))
        if self._on_log:
            self._on_log(f"Listed {len(apps)} installed packages.")

    def refresh_settings(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        ns = str(self._ns_combo.currentData())
        items = sorted(self._diag.inspect_settings(ep, namespace=ns).items())
        self._settings_table.setRowCount(len(items))
        for r, (k, v) in enumerate(items):
            self._settings_table.setItem(r, 0, QTableWidgetItem(k))
            self._settings_table.setItem(r, 1, QTableWidgetItem(v))
        if self._on_log:
            self._on_log(f"Inspected {len(items)} '{ns}' settings.")

    def _prompt_install_apk(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select APK", "", "APK Files (*.apk)")
        if not path:
            return
        confirm = QMessageBox.question(
            self,
            "Confirm APK Installation",
            f"Install {Path(path).name} onto {ep.serial_or_port}?",
        )
        if confirm == QMessageBox.StandardButton.Yes:
            res = self._utils.install_apk(ep, Path(path), user_confirmed=True)
            if self._on_log:
                self._on_log(res.message)

    def _prompt_push(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select File to Push", "", "All Files (*.*)")
        if not path:
            return
        res = self._utils.push_file(
            ep,
            Path(path),
            self._remote_path_input.text().strip(),
            user_confirmed=True,
        )
        if self._on_log:
            self._on_log(res.message)

    def _prompt_pull(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Pulled File", "", "All Files (*.*)")
        if not path:
            return
        res = self._utils.pull_file(
            ep,
            self._remote_path_input.text().strip(),
            Path(path),
            user_confirmed=True,
        )
        if self._on_log:
            self._on_log(res.message)

    def _prompt_save_logs(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Device Logcat", "", "Log (*.log *.txt)")
        if not path:
            return
        saved = self._diag.collect_device_logs(ep, Path(path))
        if self._on_log:
            self._on_log(f"Saved masked device logs to {saved}.")

    def _prompt_restart(self) -> None:
        ep = self._get_endpoint()
        if ep is None:
            return
        confirm = QMessageBox.question(
            self,
            "Confirm Device Restart",
            f"Restart device {ep.serial_or_port}?",
        )
        if confirm == QMessageBox.StandardButton.Yes:
            res = self._utils.restart_device(ep, user_confirmed=True)
            if self._on_log:
                self._on_log(res.message)

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.android_utilities"),
            "Authorized Application Manager, File Transfer, Settings Inspection, Logcat Collection, and Confirmed Restart.",
        )
