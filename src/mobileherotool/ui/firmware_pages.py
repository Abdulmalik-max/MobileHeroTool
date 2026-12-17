"""PySide6 UI pages for Firmware Manager and Partition Inspector."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from mobileherotool.domain.models import CompatibilityEvaluationInput
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.firmware.inspector import (
    DefaultFirmwareInspector,
    FirmwarePackageReport,
    PartitionEntry,
)
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader, StatusCard


class FirmwareManagerPage(BaseWorkspacePage):
    """Offline read-only Firmware Manager, Inventory, and Dry-Run Plan viewer."""

    def __init__(
        self,
        inspector: DefaultFirmwareInspector,
        translator: Translator,
        *,
        on_partitions_loaded: Callable[[list[PartitionEntry]], None] | None = None,
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._inspector = inspector
        self._on_partitions_loaded = on_partitions_loaded
        self._on_log = on_log
        self._last_report: FirmwarePackageReport | None = None

        self._header = SectionHeader(
            translator.t("nav.firmware_manager"),
            "Offline read-only inspection for Android .img, XML, MediaTek Scatter, UNISOC PAC, and Samsung Odin packages.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        btn_row = QHBoxLayout()
        self._inspect_btn = QPushButton("Inspect Firmware Package...", self._content)
        self._inspect_btn.clicked.connect(self._prompt_inspect)
        self._dry_run_btn = QPushButton("Generate Dry-Run Plan", self._content)
        self._dry_run_btn.setProperty("secondary", True)
        self._dry_run_btn.setEnabled(False)
        self._dry_run_btn.clicked.connect(self.generate_dry_run)
        btn_row.addWidget(self._inspect_btn)
        btn_row.addWidget(self._dry_run_btn)
        btn_row.addStretch(1)
        self._layout.addLayout(btn_row)

        self._summary_card = StatusCard(
            "Package Summary & Integrity",
            "Select a firmware package to inspect metadata, SHA-256, and components.",
            FeatureStatus.IMPLEMENTED,
            parent=self._content,
        )
        self._layout.addWidget(self._summary_card)

        self._layout.addWidget(QLabel("Package Components:", self._content))
        self._components_table = QTableWidget(0, 3, self._content)
        self._components_table.setHorizontalHeaderLabels(["Component", "Size (bytes)", "SHA-256"])
        self._components_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._components_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._layout.addWidget(self._components_table)

        self._layout.addWidget(QLabel("Firmware Inventory:", self._content))
        self._inventory_table = QTableWidget(0, 4, self._content)
        self._inventory_table.setHorizontalHeaderLabels(["Format", "Manufacturer", "Version", "Integrity"])
        self._inventory_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._inventory_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._layout.addWidget(self._inventory_table, 1)

        self.refresh_inventory()

    def _prompt_inspect(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Firmware Package",
            "",
            "Firmware (*.img *.xml *.txt *.pac *.tar *.tar.md5);;All Files (*.*)",
        )
        if not path:
            return
        self.inspect_file(Path(path))

    def inspect_file(self, path: Path) -> FirmwarePackageReport:
        report = self._inspector.inspect_package_detailed(path)
        self._last_report = report
        self._dry_run_btn.setEnabled(True)

        self._summary_card.set_text(
            f"{report.package_format.value} | Integrity: {report.integrity_status}",
            f"Manufacturer: {report.manufacturer} | Version: {report.firmware_version}\nSHA-256: {report.sha256_hash}",
        )

        self._components_table.setRowCount(len(report.components))
        for r, comp in enumerate(report.components):
            self._components_table.setItem(r, 0, QTableWidgetItem(comp.name))
            self._components_table.setItem(r, 1, QTableWidgetItem(str(comp.size_bytes)))
            self._components_table.setItem(r, 2, QTableWidgetItem(comp.sha256_hash[:16] if comp.sha256_hash else ""))

        if self._on_partitions_loaded:
            self._on_partitions_loaded(report.partitions)
        if self._on_log:
            self._on_log(
                f"Inspected {path.name}: format={report.package_format.value}, integrity={report.integrity_status}."
            )
        self.refresh_inventory()
        return report

    def generate_dry_run(self) -> None:
        if self._last_report is None:
            return
        plan = self._inspector.create_dry_run_plan(
            self._last_report,
            CompatibilityEvaluationInput(
                manufacturer=self._last_report.manufacturer,
                exact_model=self._last_report.model_hint or None,
                operation_id="firmware.inspect",
            ),
        )
        if self._on_log:
            for step in plan.steps:
                self._on_log(step)

    def refresh_inventory(self) -> None:
        items = self._inspector.list_inventory()
        self._inventory_table.setRowCount(len(items))
        for r, item in enumerate(items):
            self._inventory_table.setItem(r, 0, QTableWidgetItem(item.package_format.value))
            self._inventory_table.setItem(r, 1, QTableWidgetItem(item.manufacturer))
            self._inventory_table.setItem(r, 2, QTableWidgetItem(item.firmware_version))
            self._inventory_table.setItem(r, 3, QTableWidgetItem(item.integrity_status))

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.firmware_manager"),
            "Offline read-only inspection for Android .img, XML, MediaTek Scatter, UNISOC PAC, and Samsung Odin packages.",
        )


class PartitionInspectorPage(BaseWorkspacePage):
    """Read-only Partition Table Viewer highlighting protected partitions."""

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._header = SectionHeader(
            translator.t("nav.partition_inspector"),
            "Read-only partition layout viewer. Protected partitions (FRP, EFS, persist, NVRAM) are flagged and never modified.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        self._table = QTableWidget(0, 5, self._content)
        self._table.setHorizontalHeaderLabels(
            ["Partition", "File Name", "Start Address", "Protected", "Notes"]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._layout.addWidget(self._table, 1)

    def load_partitions(self, partitions: list[PartitionEntry]) -> None:
        self._table.setRowCount(len(partitions))
        for r, part in enumerate(partitions):
            self._table.setItem(r, 0, QTableWidgetItem(part.name))
            self._table.setItem(r, 1, QTableWidgetItem(part.file_name))
            self._table.setItem(r, 2, QTableWidgetItem(part.start_address))
            self._table.setItem(r, 3, QTableWidgetItem("PROTECTED" if part.is_protected else "NO"))
            self._table.setItem(r, 4, QTableWidgetItem(part.notes))

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.partition_inspector"),
            "Read-only partition layout viewer. Protected partitions (FRP, EFS, persist, NVRAM) are flagged and never modified.",
        )
