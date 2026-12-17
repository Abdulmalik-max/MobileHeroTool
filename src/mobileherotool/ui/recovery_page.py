"""Complete PySide6 interface for the Used Device Recovery Center."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import FeatureStatus, LockType, RecoveryCaseStatus
from mobileherotool.recovery.models import RecoveryCaseCreate, RecoveryCaseDetail
from mobileherotool.recovery.previous_owner_service import PreviousOwnerRecoveryService
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.previous_owner_wizard import PreviousOwnerWizard
from mobileherotool.ui.widgets import SectionHeader


class UsedDeviceRecoveryPage(BaseWorkspacePage):
    """Flagship Used Device Recovery Center workspace."""

    def __init__(
        self,
        recovery_service: DefaultRecoveryWorkflowService,
        translator: Translator,
        *,
        previous_owner_service: PreviousOwnerRecoveryService | None = None,
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = recovery_service
        self._previous_owner_service = previous_owner_service
        self._translator = translator
        self._on_log = on_log
        self._current_case_id: str | None = None

        self._header = SectionHeader(
            translator.t("nav.used_device_recovery"),
            "Second-hand Android ownership verification, lock classification, encrypted proof vault, and authorized recovery guidance.",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        splitter = QSplitter(Qt.Orientation.Horizontal, self._content)

        # Left pane: existing cases + new case button
        left_panel = QFrame(splitter)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(8)

        cases_top = QHBoxLayout()
        cases_lbl = QLabel("Recovery Cases", left_panel)
        cases_lbl.setStyleSheet("font-weight: 600;")
        self._new_case_btn = QPushButton("+ New Case", left_panel)
        self._new_case_btn.clicked.connect(self.start_new_case)
        cases_top.addWidget(cases_lbl, 1)
        cases_top.addWidget(self._new_case_btn, 0)
        left_layout.addLayout(cases_top)

        self._case_list = QListWidget(left_panel)
        self._case_list.setMinimumWidth(230)
        self._case_list.currentItemChanged.connect(self._on_case_selected)
        left_layout.addWidget(self._case_list, 1)

        # Right pane: progress + tabs
        right_panel = QFrame(splitter)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        progress_row = QHBoxLayout()
        self._case_code_label = QLabel("New Recovery Case (Unsaved)", right_panel)
        self._case_code_label.setStyleSheet("font-weight: 700; font-size: 14px;")
        self._progress_bar = QProgressBar(right_panel)
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedWidth(180)
        progress_row.addWidget(self._case_code_label, 1)
        progress_row.addWidget(self._progress_bar, 0)
        right_layout.addLayout(progress_row)

        self._tabs = QTabWidget(right_panel)
        self._build_device_lock_tab()
        self._build_purchase_seller_tab()
        self._build_documents_tab()
        self._build_guidance_tab()
        self._build_resolution_history_tab()
        right_layout.addWidget(self._tabs, 1)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        self._layout.addWidget(splitter, 1)

        self.reload_cases()

    def _build_device_lock_tab(self) -> None:
        tab = QWidget(self._tabs)
        form = QFormLayout(tab)
        form.setSpacing(8)

        self._mfr_input = QLineEdit(tab)
        self._model_input = QLineEdit(tab)
        self._model_code_input = QLineEdit(tab)
        self._android_input = QLineEdit(tab)

        self._lock_type_combo = QComboBox(tab)
        for lt in LockType:
            self._lock_type_combo.addItem(lt.value, lt)

        self._lock_msg_input = QPlainTextEdit(tab)
        self._lock_msg_input.setFixedHeight(70)
        self._evidence_input = QPlainTextEdit(tab)
        self._evidence_input.setFixedHeight(70)

        form.addRow("Manufacturer:", self._mfr_input)
        form.addRow("Model:", self._model_input)
        form.addRow("Model Code:", self._model_code_input)
        form.addRow("Android Version:", self._android_input)
        form.addRow("Lock Type:", self._lock_type_combo)
        form.addRow("Lock-Screen Message:", self._lock_msg_input)
        form.addRow("Evidence:", self._evidence_input)

        btn_row = QHBoxLayout()
        self._classify_btn = QPushButton("Classify Lock", tab)
        self._classify_btn.setProperty("secondary", True)
        self._classify_btn.clicked.connect(self.classify_current_lock)
        self._save_case_btn = QPushButton("Save Case", tab)
        self._save_case_btn.clicked.connect(self.save_current_case)
        btn_row.addStretch(1)
        btn_row.addWidget(self._classify_btn)
        btn_row.addWidget(self._save_case_btn)
        form.addRow(btn_row)

        self._tabs.addTab(tab, "Device & Lock")

    def _build_purchase_seller_tab(self) -> None:
        tab = QWidget(self._tabs)
        form = QFormLayout(tab)
        form.setSpacing(8)

        self._purchase_date_input = QLineEdit(tab)
        self._purchase_date_input.setPlaceholderText("YYYY-MM-DD")
        self._purchase_platform_input = QLineEdit(tab)
        self._purchase_platform_input.setPlaceholderText("e.g., eBay, Local Shop, Swappa")

        self._seller_status_combo = QComboBox(tab)
        for status in (
            "NOT_CONTACTED",
            "CONTACTED",
            "RESPONDED",
            "UNRESPONSIVE",
            "REFUND_INITIATED",
        ):
            self._seller_status_combo.addItem(status, status)

        self._seller_notes_input = QPlainTextEdit(tab)
        self._seller_notes_input.setFixedHeight(90)

        form.addRow("Purchase Date:", self._purchase_date_input)
        form.addRow("Purchase Platform:", self._purchase_platform_input)
        form.addRow("Seller Contact Status:", self._seller_status_combo)
        form.addRow("Seller Notes:", self._seller_notes_input)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._save_purchase_btn = QPushButton("Save Purchase & Seller", tab)
        self._save_purchase_btn.clicked.connect(self.save_current_case)
        btn_row.addWidget(self._save_purchase_btn)
        form.addRow(btn_row)

        self._tabs.addTab(tab, "Purchase & Seller")

    def _build_documents_tab(self) -> None:
        tab = QWidget(self._tabs)
        layout = QVBoxLayout(tab)
        layout.setSpacing(8)

        top = QHBoxLayout()
        self._doc_type_combo = QComboBox(tab)
        for dtype in ("receipt", "invoice", "id_proof", "seller_chat", "other"):
            self._doc_type_combo.addItem(dtype, dtype)
        self._attach_btn = QPushButton("Attach Encrypted Document", tab)
        self._attach_btn.clicked.connect(self._prompt_attach_document)
        top.addWidget(QLabel("Document Type:", tab))
        top.addWidget(self._doc_type_combo)
        top.addStretch(1)
        top.addWidget(self._attach_btn)
        layout.addLayout(top)

        self._docs_table = QTableWidget(0, 5, tab)
        self._docs_table.setHorizontalHeaderLabels(
            ["Filename", "Type", "Encrypted", "SHA-256", "Size (bytes)"]
        )
        self._docs_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._docs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._docs_table, 1)

        self._tabs.addTab(tab, "Ownership Documents")

    def _build_guidance_tab(self) -> None:
        tab = QWidget(self._tabs)
        layout = QVBoxLayout(tab)
        layout.setSpacing(8)

        layout.addWidget(QLabel("Authorized Recovery Guidance:", tab))
        self._guidance_text = QPlainTextEdit(tab)
        self._guidance_text.setReadOnly(True)
        layout.addWidget(self._guidance_text, 1)

        layout.addWidget(QLabel("Manufacturer Support Channel:", tab))
        self._mfr_support_label = QLabel("", tab)
        self._mfr_support_label.setWordWrap(True)
        layout.addWidget(self._mfr_support_label)

        self._wizard_btn = QPushButton("Launch Previous Owner Recovery Wizard", tab)
        self._wizard_btn.clicked.connect(self.launch_previous_owner_wizard)
        layout.addWidget(self._wizard_btn)

        self._tabs.addTab(tab, "Guidance & Support")

    def _build_resolution_history_tab(self) -> None:
        tab = QWidget(self._tabs)
        layout = QVBoxLayout(tab)
        layout.setSpacing(8)

        form = QFormLayout()
        self._status_combo = QComboBox(tab)
        for st in RecoveryCaseStatus:
            self._status_combo.addItem(st.value, st)
        self._final_outcome_input = QLineEdit(tab)
        self._update_status_btn = QPushButton("Update Resolution", tab)
        self._update_status_btn.clicked.connect(self.apply_resolution_update)

        form.addRow("Recovery Status:", self._status_combo)
        form.addRow("Final Outcome:", self._final_outcome_input)
        form.addRow("", self._update_status_btn)
        layout.addLayout(form)

        layout.addWidget(QLabel("Case History:", tab))
        self._history_table = QTableWidget(0, 4, tab)
        self._history_table.setHorizontalHeaderLabels(
            ["Timestamp (UTC)", "Event", "Status", "Summary"]
        )
        self._history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._history_table, 1)

        self._tabs.addTab(tab, "Resolution & History")

    def _log(self, msg: str) -> None:
        if self._on_log is not None:
            self._on_log(msg)

    def reload_cases(self, select_case_id: str | None = None) -> None:
        """Reload existing recovery cases from SQLite."""
        self._case_list.blockSignals(True)
        self._case_list.clear()
        cases = self._service.list_cases()
        target_row = -1
        for idx, case in enumerate(cases):
            item = QListWidgetItem(
                f"{case.case_code} — {case.manufacturer} {case.model} [{case.recovery_status.value}]"
            )
            item.setData(Qt.ItemDataRole.UserRole, case.id)
            self._case_list.addItem(item)
            if select_case_id and case.id == select_case_id:
                target_row = idx
        self._case_list.blockSignals(False)

        if target_row >= 0:
            self._case_list.setCurrentRow(target_row)
        elif cases and self._current_case_id is None:
            self._case_list.setCurrentRow(0)

    def start_new_case(self) -> None:
        """Clear form fields to enter a new recovery case."""
        self._current_case_id = None
        self._case_list.clearSelection()
        self._case_code_label.setText("New Recovery Case (Unsaved)")
        self._progress_bar.setValue(0)
        for widget in (
            self._mfr_input,
            self._model_input,
            self._model_code_input,
            self._android_input,
            self._purchase_date_input,
            self._purchase_platform_input,
            self._final_outcome_input,
        ):
            widget.clear()
        self._seller_notes_input.clear()
        self._lock_msg_input.clear()
        self._evidence_input.clear()
        self._lock_type_combo.setCurrentIndex(self._lock_type_combo.findData(LockType.UNKNOWN))
        self._docs_table.setRowCount(0)
        self._history_table.setRowCount(0)
        self._refresh_guidance(LockType.UNKNOWN, "")

    def _on_case_selected(self, current: QListWidgetItem | None, _prev: object) -> None:
        if current is None:
            return
        case_id = current.data(Qt.ItemDataRole.UserRole)
        if not case_id:
            return
        case = self._service.get_case(case_id)
        if case is not None:
            self._load_case(case)

    def _load_case(self, case: RecoveryCaseDetail) -> None:
        self._current_case_id = case.id
        self._case_code_label.setText(f"{case.case_code} — {case.recovery_status.value}")
        self._progress_bar.setValue(case.progress_percent)

        self._mfr_input.setText(case.manufacturer)
        self._model_input.setText(case.model)
        self._model_code_input.setText(case.model_code)
        self._android_input.setText(case.android_version)

        lt_idx = self._lock_type_combo.findData(case.lock_type)
        if lt_idx >= 0:
            self._lock_type_combo.setCurrentIndex(lt_idx)
        self._lock_msg_input.setPlainText(case.lock_screen_message)
        self._evidence_input.setPlainText(case.evidence_summary)

        self._purchase_date_input.setText(case.purchase_date)
        self._purchase_platform_input.setText(case.purchase_platform)
        sc_idx = self._seller_status_combo.findData(case.seller_contact_status)
        if sc_idx >= 0:
            self._seller_status_combo.setCurrentIndex(sc_idx)
        self._seller_notes_input.setPlainText(case.seller_notes)

        st_idx = self._status_combo.findData(case.recovery_status)
        if st_idx >= 0:
            self._status_combo.setCurrentIndex(st_idx)
        self._final_outcome_input.setText(case.final_outcome)

        self._docs_table.setRowCount(len(case.documents))
        for r, doc in enumerate(case.documents):
            self._docs_table.setItem(r, 0, QTableWidgetItem(doc.original_filename))
            self._docs_table.setItem(r, 1, QTableWidgetItem(doc.document_type))
            self._docs_table.setItem(r, 2, QTableWidgetItem("YES" if doc.is_encrypted else "NO"))
            self._docs_table.setItem(r, 3, QTableWidgetItem(doc.sha256_hash[:16] + "..."))
            self._docs_table.setItem(r, 4, QTableWidgetItem(str(doc.size_bytes)))

        self._history_table.setRowCount(len(case.events))
        for r, ev in enumerate(case.events):
            self._history_table.setItem(
                r, 0, QTableWidgetItem(ev.created_at.strftime("%Y-%m-%d %H:%M:%S"))
            )
            self._history_table.setItem(r, 1, QTableWidgetItem(ev.event_type))
            self._history_table.setItem(r, 2, QTableWidgetItem(ev.status_snapshot))
            self._history_table.setItem(r, 3, QTableWidgetItem(ev.summary))

        self._refresh_guidance(case.lock_type, case.manufacturer)

    def _refresh_guidance(self, lock_type: LockType, manufacturer: str) -> None:
        steps = self._service.get_recovery_guidance(lock_type)
        self._guidance_text.setPlainText("\n".join(steps))
        self._mfr_support_label.setText(self._service.get_manufacturer_support(manufacturer))

    def classify_current_lock(self) -> None:
        """Classify lock type from lock-screen message and diagnostic evidence."""
        lock_type = self._service.classify_lock(
            self._lock_msg_input.toPlainText(),
            self._evidence_input.toPlainText(),
        )
        idx = self._lock_type_combo.findData(lock_type)
        if idx >= 0:
            self._lock_type_combo.setCurrentIndex(idx)
        self._refresh_guidance(lock_type, self._mfr_input.text())
        self._log(f"Lock classified as {lock_type.value}.")

    def save_current_case(self) -> None:
        """Create or update the recovery case in SQLite."""
        lock_type: LockType = self._lock_type_combo.currentData()
        if self._current_case_id is None:
            created = self._service.create_case(
                RecoveryCaseCreate(
                    manufacturer=self._mfr_input.text() or "Unknown",
                    model=self._model_input.text() or "Unknown",
                    model_code=self._model_code_input.text(),
                    android_version=self._android_input.text(),
                    purchase_date=self._purchase_date_input.text(),
                    purchase_platform=self._purchase_platform_input.text(),
                    seller_contact_status=self._seller_status_combo.currentData(),
                    seller_notes=self._seller_notes_input.toPlainText(),
                    lock_type=lock_type,
                    lock_screen_message=self._lock_msg_input.toPlainText(),
                    evidence_summary=self._evidence_input.toPlainText(),
                )
            )
            self._log(f"Created recovery case {created.case_code}.")
            self.reload_cases(select_case_id=created.id)
        else:
            updated = self._service.update_case_details(
                self._current_case_id,
                manufacturer=self._mfr_input.text(),
                model=self._model_input.text(),
                model_code=self._model_code_input.text(),
                android_version=self._android_input.text(),
                purchase_date=self._purchase_date_input.text(),
                purchase_platform=self._purchase_platform_input.text(),
                seller_contact_status=self._seller_status_combo.currentData(),
                seller_notes=self._seller_notes_input.toPlainText(),
                lock_type=lock_type,
                lock_screen_message=self._lock_msg_input.toPlainText(),
                evidence_summary=self._evidence_input.toPlainText(),
            )
            self._log(f"Saved recovery case {updated.case_code}.")
            self.reload_cases(select_case_id=updated.id)

    def _prompt_attach_document(self) -> None:
        if self._current_case_id is None:
            self.save_current_case()
        if self._current_case_id is None:
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Purchase or Ownership Document",
            "",
            "All Files (*.*)",
        )
        if not file_path:
            return
        self.attach_document_path(Path(file_path))

    def attach_document_path(self, source_path: Path) -> None:
        """Encrypt and attach a document file to the active case."""
        if self._current_case_id is None:
            self.save_current_case()
        assert self._current_case_id is not None
        dtype: str = self._doc_type_combo.currentData()
        updated = self._service.attach_document(
            self._current_case_id,
            source_path,
            document_type=dtype,
        )
        self._log(f"Encrypted & attached '{source_path.name}' to {updated.case_code}.")
        self.reload_cases(select_case_id=updated.id)

    def apply_resolution_update(self) -> None:
        """Update recovery status and final outcome, enforcing evidence rules."""
        if self._current_case_id is None:
            self._log("Save the recovery case before updating resolution.")
            return
        new_status: RecoveryCaseStatus = self._status_combo.currentData()
        try:
            updated = self._service.transition_case(
                self._current_case_id,
                new_status,
                final_outcome=self._final_outcome_input.text(),
                evidence_summary=self._evidence_input.toPlainText(),
            )
            self._log(f"Case {updated.case_code} transitioned to {updated.recovery_status.value}.")
            self.reload_cases(select_case_id=updated.id)
        except MobileHeroError as exc:
            self._log(f"Resolution update blocked: {exc.message}")

    def launch_previous_owner_wizard(self) -> None:
        """Open the guided Previous Owner Recovery Wizard for the current case."""
        if self._previous_owner_service is None:
            return
        wizard = PreviousOwnerWizard(
            self._previous_owner_service,
            language=self._translator.language,
            manufacturer=self._mfr_input.text() or "Android",
            case_id=self._current_case_id,
            parent=self,
        )
        wizard.exec()
        self.reload_cases(select_case_id=self._current_case_id)

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.used_device_recovery"),
            "Second-hand Android ownership verification, lock classification, encrypted proof vault, and authorized recovery guidance.",
        )
