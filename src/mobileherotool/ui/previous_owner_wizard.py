"""Guided bilingual PySide6 QWizard for Previous Owner Recovery."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import DiagnosticOutcome, SellerRecoveryScenario
from mobileherotool.recovery.previous_owner_service import PreviousOwnerRecoveryService
from mobileherotool.ui.i18n import LanguageCode


class PreviousOwnerWizard(QWizard):
    """5-step guided wizard for authorized previous-owner Android recovery (EN/AR)."""

    def __init__(
        self,
        service: PreviousOwnerRecoveryService,
        *,
        language: LanguageCode = "en",
        manufacturer: str = "Samsung",
        case_id: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._language: LanguageCode = language
        self._case_id = case_id

        self.setMinimumSize(720, 520)
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)

        self._build_pages(manufacturer)
        self.currentIdChanged.connect(self._on_page_changed)
        self.accepted.connect(self._on_finished)
        self.set_language(language)
        self._refresh_guidance()

    def _build_pages(self, default_manufacturer: str) -> None:
        # Page 1: Scenario & Manufacturer
        self._p1 = QWizardPage(self)
        p1_layout = QFormLayout(self._p1)
        self._lang_btn = QPushButton("AR / EN", self._p1)
        self._lang_btn.clicked.connect(self.toggle_language)
        self._scenario_combo = QComboBox(self._p1)
        for sc in SellerRecoveryScenario:
            self._scenario_combo.addItem(sc.value, sc)
        self._scenario_combo.currentIndexChanged.connect(self._refresh_guidance)

        self._mfr_input = QLineEdit(default_manufacturer, self._p1)
        self._mfr_input.textChanged.connect(self._refresh_guidance)

        p1_layout.addRow("", self._lang_btn)
        self._p1_scenario_lbl = QLabel(self._p1)
        self._p1_mfr_lbl = QLabel(self._p1)
        p1_layout.addRow(self._p1_scenario_lbl, self._scenario_combo)
        p1_layout.addRow(self._p1_mfr_lbl, self._mfr_input)
        self.addPage(self._p1)

        # Page 2: Seller & Google Recovery Guidance
        self._p2 = QWizardPage(self)
        p2_layout = QVBoxLayout(self._p2)
        self._p2_actions_text = QPlainTextEdit(self._p2)
        self._p2_actions_text.setReadOnly(True)
        self._p2_google_label = QLabel(self._p2)
        self._p2_google_label.setWordWrap(True)
        self._p2_security_label = QLabel(self._p2)
        self._p2_security_label.setWordWrap(True)
        self._p2_security_label.setStyleSheet("font-weight: 600;")
        p2_layout.addWidget(self._p2_actions_text, 1)
        p2_layout.addWidget(self._p2_google_label)
        p2_layout.addWidget(self._p2_security_label)
        self.addPage(self._p2)

        # Page 3: Android Settings Removal, Proper Reset & OEM Guidance
        self._p3 = QWizardPage(self)
        p3_layout = QVBoxLayout(self._p3)
        self._p3_text = QPlainTextEdit(self._p3)
        self._p3_text.setReadOnly(True)
        p3_layout.addWidget(self._p3_text, 1)
        self.addPage(self._p3)

        # Page 4: Seller Recovery Progress
        self._p4 = QWizardPage(self)
        p4_layout = QFormLayout(self._p4)
        self._progress_status_combo = QComboBox(self._p4)
        for st in (
            "NOT_STARTED",
            "IN_PROGRESS",
            "WAITING_COOLDOWN",
            "COMPLETED_BY_SELLER",
            "ESCALATED_DISPUTE",
        ):
            self._progress_status_combo.addItem(st, st)
        self._progress_notes = QPlainTextEdit(self._p4)
        self._progress_error_lbl = QLabel("", self._p4)
        self._p4_status_lbl = QLabel(self._p4)
        self._p4_notes_lbl = QLabel(self._p4)
        p4_layout.addRow(self._p4_status_lbl, self._progress_status_combo)
        p4_layout.addRow(self._p4_notes_lbl, self._progress_notes)
        p4_layout.addRow("", self._progress_error_lbl)
        self.addPage(self._p4)

        # Page 5: Final Device Setup Verification
        self._p5 = QWizardPage(self)
        p5_layout = QVBoxLayout(self._p5)
        self._verify_chk = QCheckBox(self._p5)
        self._verify_evidence = QPlainTextEdit(self._p5)
        self._verify_result_lbl = QLabel("", self._p5)
        p5_layout.addWidget(self._verify_chk)
        p5_layout.addWidget(self._verify_evidence, 1)
        p5_layout.addWidget(self._verify_result_lbl)
        self.addPage(self._p5)

    @property
    def current_language(self) -> LanguageCode:
        return self._language

    def toggle_language(self) -> None:
        self.set_language("ar" if self._language == "en" else "en")

    def set_language(self, language: LanguageCode) -> None:
        self._language = "ar" if language == "ar" else "en"
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft
            if self._language == "ar"
            else Qt.LayoutDirection.LeftToRight
        )
        if self._language == "ar":
            self.setWindowTitle("معالج استرداد المالك السابق")
            self._p1.setTitle("1. اختيار السيناريو والشركة المصنعة")
            self._p1_scenario_lbl.setText("السيناريو:")
            self._p1_mfr_lbl.setText("الشركة المصنعة:")
            self._p2.setTitle("2. خطوات البائع واسترداد حساب جوجل الرسمي")
            self._p3.setTitle("3. إزالة الحساب وإعادة الضبط وتوجيهات الشركة")
            self._p4.setTitle("4. تسجيل تقدم استرداد البائع")
            self._p4_status_lbl.setText("حالة البائع:")
            self._p4_notes_lbl.setText("ملاحظات التقدم (بدون كلمات مرور):")
            self._p5.setTitle("5. التحقق النهائي من إعداد الجهاز")
            self._verify_chk.setText("تم إكمال إعداد الجهاز بنجاح بدون قفل FRP")
        else:
            self.setWindowTitle("Previous Owner Recovery Wizard")
            self._p1.setTitle("1. Select Scenario & Manufacturer")
            self._p1_scenario_lbl.setText("Scenario:")
            self._p1_mfr_lbl.setText("Manufacturer:")
            self._p2.setTitle("2. Seller Guidance & Official Google Recovery")
            self._p3.setTitle("3. Android Settings Removal, Reset & OEM Guidance")
            self._p4.setTitle("4. Record Seller Recovery Progress")
            self._p4_status_lbl.setText("Seller Status:")
            self._p4_notes_lbl.setText("Progress Notes (never enter passwords):")
            self._p5.setTitle("5. Final Device Setup Verification")
            self._verify_chk.setText("Device setup completed cleanly without FRP lock")
        self._refresh_guidance()

    def _refresh_guidance(self) -> None:
        scenario = SellerRecoveryScenario(self._scenario_combo.currentData())
        guidance = self._service.get_guidance(
            scenario,
            manufacturer=self._mfr_input.text(),
            language=self._language,
        )
        for idx, sc in enumerate(SellerRecoveryScenario):
            g = self._service.get_guidance(
                sc,
                manufacturer=self._mfr_input.text(),
                language=self._language,
            )
            self._scenario_combo.setItemText(idx, g.title)

        self._p2_actions_text.setPlainText(
            "\n".join(f"• {step}" for step in guidance.seller_actions)
        )
        self._p2_google_label.setText(guidance.official_google_recovery)
        self._p2_security_label.setText(guidance.security_notice)

        self._p3_text.setPlainText(
            f"{guidance.android_settings_removal}\n\n"
            f"{guidance.proper_factory_reset}\n\n"
            f"{guidance.manufacturer_guidance}"
        )

    def _on_page_changed(self, _page_id: int) -> None:
        self._refresh_guidance()

    def save_progress_step(self) -> bool:
        """Persist seller progress safely; returns False if sensitive secret detected."""
        scenario = SellerRecoveryScenario(self._scenario_combo.currentData())
        try:
            self._service.record_progress(
                scenario=scenario,
                seller_status=self._progress_status_combo.currentData(),
                notes=self._progress_notes.toPlainText(),
                case_id=self._case_id,
            )
            self._progress_error_lbl.clear()
            return True
        except MobileHeroError as exc:
            self._progress_error_lbl.setText(exc.message)
            return False

    def verify_final_step(self) -> DiagnosticOutcome:
        """Verify final device setup and return DiagnosticOutcome."""
        outcome = self._service.verify_final_setup(
            setup_completed=self._verify_chk.isChecked(),
            evidence_summary=self._verify_evidence.toPlainText(),
            case_id=self._case_id,
        )
        self._verify_result_lbl.setText(f"Outcome: {outcome.value}")
        return outcome

    def _on_finished(self) -> None:
        self.save_progress_step()
        self.verify_final_step()
