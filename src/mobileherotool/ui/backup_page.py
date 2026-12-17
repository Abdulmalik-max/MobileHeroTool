"""PySide6 UI page for MobileHeroTool Backup and Restore Management."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from mobileherotool.backup.service import BackupCategory, DefaultBackupManager
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader


class BackupRestorePage(BaseWorkspacePage):
    """Backup history, SHA-256 verification, encrypted storage, and export/import UI."""

    def __init__(
        self,
        backup_manager: DefaultBackupManager,
        translator: Translator,
        *,
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._backup = backup_manager
        self._on_log = on_log

        self._header = SectionHeader(
            translator.t("nav.backup_restore"),
            "Encrypted local backup storage, SHA-256 verification, import/export, and compatibility-gated restoration planning.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        form = QFormLayout()
        self._category_combo = QComboBox(self._content)
        for cat in BackupCategory:
            self._category_combo.addItem(cat.value, cat)
        self._device_model_input = QLineEdit(self._content)
        self._variant_input = QLineEdit(self._content)
        form.addRow("Backup Category:", self._category_combo)
        form.addRow("Device Model:", self._device_model_input)
        form.addRow("Model Variant:", self._variant_input)
        self._layout.addLayout(form)

        btn_row = QHBoxLayout()
        self._create_file_bkp_btn = QPushButton("Create Encrypted File Backup...", self._content)
        self._create_file_bkp_btn.clicked.connect(self._prompt_backup_file)
        self._verify_btn = QPushButton("Verify Selected SHA-256", self._content)
        self._verify_btn.setProperty("secondary", True)
        self._verify_btn.clicked.connect(self.verify_selected_backup)
        self._export_btn = QPushButton("Export Bundle...", self._content)
        self._export_btn.setProperty("secondary", True)
        self._export_btn.clicked.connect(self._prompt_export)
        self._import_btn = QPushButton("Import Bundle...", self._content)
        self._import_btn.setProperty("secondary", True)
        self._import_btn.clicked.connect(self._prompt_import)

        btn_row.addWidget(self._create_file_bkp_btn)
        btn_row.addWidget(self._verify_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self._export_btn)
        btn_row.addWidget(self._import_btn)
        self._layout.addLayout(btn_row)

        self._layout.addWidget(QLabel("Backup History:", self._content))
        self._table = QTableWidget(0, 6, self._content)
        self._table.setHorizontalHeaderLabels(
            ["Code", "Category", "Model", "Encrypted", "SHA-256", "Outcome"]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._layout.addWidget(self._table, 1)

        self._backup_ids: list[str] = []
        self.refresh_history()

    def refresh_history(self) -> None:
        records = self._backup.list_backups()
        self._backup_ids = [r.id for r in records]
        self._table.setRowCount(len(records))
        for idx, rec in enumerate(records):
            self._table.setItem(idx, 0, QTableWidgetItem(rec.backup_code))
            self._table.setItem(idx, 1, QTableWidgetItem(rec.category))
            self._table.setItem(idx, 2, QTableWidgetItem(f"{rec.device_model} ({rec.model_variant})"))
            self._table.setItem(idx, 3, QTableWidgetItem("YES" if rec.is_encrypted else "NO"))
            self._table.setItem(idx, 4, QTableWidgetItem(rec.sha256_hash[:16] + "..."))
            self._table.setItem(idx, 5, QTableWidgetItem(rec.outcome))

    def _selected_backup_id(self) -> str | None:
        row = self._table.currentRow()
        if 0 <= row < len(self._backup_ids):
            return self._backup_ids[row]
        return None

    def _prompt_backup_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select File to Back Up", "", "All Files (*.*)")
        if not path:
            return
        self.create_file_backup(Path(path))

    def create_file_backup(self, source_file: Path) -> None:
        cat = BackupCategory(self._category_combo.currentData())
        try:
            rec = self._backup.create_backup(
                device_id="local-selected",
                device_model=self._device_model_input.text() or "Unknown",
                model_variant=self._variant_input.text() or "",
                category=cat,
                payload=source_file.read_bytes(),
                filename=source_file.name,
                is_supported_on_device=(
                    cat in {BackupCategory.SUPPORTED_FILES, BackupCategory.SUPPORTED_SETTINGS, BackupCategory.FIRMWARE_PACKAGE}
                ),
            )
            if self._on_log:
                self._on_log(f"Created encrypted backup {rec.backup_code} (SHA-256={rec.sha256_hash[:12]}...).")
            self.refresh_history()
        except MobileHeroError as exc:
            if self._on_log:
                self._on_log(f"Backup blocked: {exc.message}")

    def verify_selected_backup(self) -> bool:
        bid = self._selected_backup_id()
        if not bid:
            return False
        ok = self._backup.verify_backup(bid)
        if self._on_log:
            self._on_log(f"Backup SHA-256 verification: {'VERIFIED' if ok else 'FAILED'}.")
        return ok

    def _prompt_export(self) -> None:
        bid = self._selected_backup_id()
        if not bid:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Backup Bundle", "", "MobileHero Backup (*.mhtbkp)")
        if not path:
            return
        saved = self._backup.export_backup_bundle(bid, Path(path))
        if self._on_log:
            self._on_log(f"Exported encrypted backup bundle to {saved}.")

    def _prompt_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Backup Bundle", "", "MobileHero Backup (*.mhtbkp)")
        if not path:
            return
        rec = self._backup.import_backup_bundle(Path(path))
        if self._on_log:
            self._on_log(f"Imported backup {rec.backup_code}.")
        self.refresh_history()

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.backup_restore"),
            "Encrypted local backup storage, SHA-256 verification, import/export, and compatibility-gated restoration planning.",
        )
