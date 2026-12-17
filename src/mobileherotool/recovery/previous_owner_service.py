"""Previous Owner Recovery Wizard service with English and Arabic guidance."""

from __future__ import annotations

import re

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.statuses import DiagnosticOutcome, RecoveryCaseStatus, SellerRecoveryScenario
from mobileherotool.recovery.models import PreviousOwnerGuidance
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.repositories.recovery_repository import SqlAlchemyRecoveryCaseRepository

_OTP_OR_PASSWORD_RE = re.compile(
    r"(?i)\b(password|passwd|otp|verification\s*code)\s*[:=]\s*\S+"
)

_SCENARIO_DATA: dict[SellerRecoveryScenario, dict[str, dict[str, object]]] = {
    SellerRecoveryScenario.SELLER_HAS_ACCESS: {
        "en": {
            "title": "Seller Has Access to Google Account",
            "seller_actions": [
                "Ask the seller to sign in to myaccount.google.com/device-activity from their own device.",
                "Select this Android phone and choose 'Sign out' / 'Remove device' so the Google account link is released.",
                "Alternatively, meet in person so the seller signs in on the setup screen themselves, removes the account in Settings, and resets.",
            ],
            "official_google_recovery": "Not required if the seller can already sign in at accounts.google.com.",
        },
        "ar": {
            "title": "البائع لديه وصول إلى حساب جوجل",
            "seller_actions": [
                "اطلب من البائع تسجيل الدخول إلى myaccount.google.com/device-activity من جهازه الخاص.",
                "اختيار هذا الهاتف والضغط على 'تسجيل الخروج' / 'إزالة الجهاز' لفك ارتباط الحساب.",
                "أو مقابلة البائع شخصياً ليقوم بتسجيل الدخول بنفسه على شاشة الإعداد ثم إزالة الحساب من الإعدادات.",
            ],
            "official_google_recovery": "غير مطلوب طالما يستطيع البائع تسجيل الدخول إلى accounts.google.com.",
        },
    },
    SellerRecoveryScenario.SELLER_FORGOT_EMAIL: {
        "en": {
            "title": "Seller Forgot Google Email",
            "seller_actions": [
                "Direct the seller to Google's 'Find my email' tool: https://accounts.google.com/signin/v2/usernamerecovery",
                "The seller enters their own recovery phone number or recovery email and full name to locate the account.",
            ],
            "official_google_recovery": "Use https://accounts.google.com/signin/v2/usernamerecovery (completed by the seller).",
        },
        "ar": {
            "title": "البائع نسي البريد الإلكتروني لحساب جوجل",
            "seller_actions": [
                "وجّه البائع إلى أداة استرداد البريد من جوجل: https://accounts.google.com/signin/v2/usernamerecovery",
                "يقوم البائع بإدخال رقم هاتف الاسترداد أو البريد البديل والاسم الكامل لمعرفة البريد المرتبط.",
            ],
            "official_google_recovery": "استخدام https://accounts.google.com/signin/v2/usernamerecovery بواسطة البائع نفسه.",
        },
    },
    SellerRecoveryScenario.SELLER_FORGOT_PASSWORD: {
        "en": {
            "title": "Seller Forgot Password",
            "seller_actions": [
                "Direct the seller to https://accounts.google.com/signin/recovery on their own trusted device and familiar Wi-Fi network.",
                "Once the seller regains access, they must remove this phone from myaccount.google.com/device-activity.",
            ],
            "official_google_recovery": "Official Google Account Recovery: https://accounts.google.com/signin/recovery",
        },
        "ar": {
            "title": "البائع نسي كلمة المرور",
            "seller_actions": [
                "وجّه البائع إلى https://accounts.google.com/signin/recovery من جهازه الموثوق وشبكته المعتادة.",
                "بعد استعادة الحساب، يجب على البائع إزالة الهاتف من myaccount.google.com/device-activity.",
            ],
            "official_google_recovery": "الاسترداد الرسمي لحساب جوجل: https://accounts.google.com/signin/recovery",
        },
    },
    SellerRecoveryScenario.SELLER_NO_RECOVERY_PHONE: {
        "en": {
            "title": "Seller Cannot Access Recovery Phone",
            "seller_actions": [
                "Ask the seller to choose 'Try another way' during Google Account Recovery (recovery email, backup codes, or trusted device prompt).",
                "If the seller still has an active session on another phone or browser, they can remove this device from myaccount.google.com/device-activity without needing SMS.",
            ],
            "official_google_recovery": "Use 'Try another way' at https://accounts.google.com/signin/recovery.",
        },
        "ar": {
            "title": "البائع لا يستطيع الوصول إلى رقم هاتف الاسترداد",
            "seller_actions": [
                "اطلب من البائع اختيار 'تجربة طريقة أخرى' أثناء استرداد الحساب (بريد الاسترداد أو رموز النسخ الاحتياطي أو جهاز موثوق).",
                "إذا كان البائع مسجلاً الدخول على جهاز آخر، يمكنه إزالة الهاتف من myaccount.google.com/device-activity مباشرة.",
            ],
            "official_google_recovery": "استخدام خيار 'تجربة طريقة أخرى' في https://accounts.google.com/signin/recovery.",
        },
    },
    SellerRecoveryScenario.SELLER_RECENT_PASSWORD_CHANGE: {
        "en": {
            "title": "Seller Recently Changed Password",
            "seller_actions": [
                "Google enforces a 24 to 72-hour security cooldown after a password reset before FRP accepts the new password on a reset device.",
                "Wait for the 24–72h cooldown to expire, or have the seller remove the device remotely via myaccount.google.com/device-activity.",
            ],
            "official_google_recovery": "Wait 24–72 hours after password change, then verify via accounts.google.com.",
        },
        "ar": {
            "title": "البائع غيّر كلمة المرور مؤخراً",
            "seller_actions": [
                "تفرض جوجل فترة انتظار أمنية من 24 إلى 72 ساعة بعد تغيير كلمة المرور قبل قبولها على شاشة FRP.",
                "انتظر انتهاء مهلة 24–72 ساعة، أو اطلب من البائع إزالة الجهاز عن بُعد عبر myaccount.google.com/device-activity.",
            ],
            "official_google_recovery": "الانتظار 24–72 ساعة بعد تغيير كلمة المرور ثم التحقق عبر accounts.google.com.",
        },
    },
    SellerRecoveryScenario.SELLER_CANNOT_RECOVER: {
        "en": {
            "title": "Seller Cannot Recover Account",
            "seller_actions": [
                "Do not attempt FRP circumvention. Request a return/refund from the seller or marketplace buyer protection.",
                "If you hold an original retail invoice with IMEI/serial, escalate to an authorized manufacturer service center.",
            ],
            "official_google_recovery": "Account unrecoverable by seller; proceed with marketplace refund or official OEM proof-of-purchase support.",
        },
        "ar": {
            "title": "البائع لا يستطيع استرداد الحساب",
            "seller_actions": [
                "لا تحاول تجاوز حماية FRP. اطلب إرجاع الجهاز واسترداد المبلغ من البائع أو عبر حماية المشتري في المنصة.",
                "إذا توفرت فاتورة شراء أصلية تتضمن رقم IMEI/التسلسلي، راجع مركز صيانة الشركة المصنعة المعتمد.",
            ],
            "official_google_recovery": "تعذر استرداد الحساب؛ تابع إجراءات الاسترجاع أو الدعم الرسمي للشركة المصنعة.",
        },
    },
    SellerRecoveryScenario.SELLER_UNAVAILABLE: {
        "en": {
            "title": "Seller Unavailable / Unresponsive",
            "seller_actions": [
                "Document all contact attempts and keep your purchase receipt in Ownership Documentation.",
                "Open a marketplace buyer-protection dispute for a locked/unusable device, or contact an authorized OEM service center with proof of purchase.",
            ],
            "official_google_recovery": "Google will not transfer another person's account; rely on marketplace dispute or OEM proof-of-purchase review.",
        },
        "ar": {
            "title": "البائع غير متاح أو لا يستجيب",
            "seller_actions": [
                "وثّق جميع محاولات التواصل واحفظ فاتورة الشراء في قسم وثائق الملكية.",
                "افتح نزاع حماية المشتري في منصة الشراء أو راجع مركز صيانة الشركة المصنعة المعتمد مع إثبات الشراء.",
            ],
            "official_google_recovery": "جوجل لا تنقل ملكية حساب شخص آخر؛ اعتمد على نزاع المنصة أو مراجعة الشركة المصنعة.",
        },
    },
    SellerRecoveryScenario.UNKNOWN_RESTRICTION: {
        "en": {
            "title": "Unknown Account Restriction",
            "seller_actions": [
                "Use the Lock Classification Engine to record exact lock-screen wording before contacting the seller or OEM.",
                "Verify whether the lock is Google FRP, an OEM cloud account, or Enterprise MDM.",
            ],
            "official_google_recovery": "Classify the lock type with verified evidence before starting account recovery.",
        },
        "ar": {
            "title": "قيد حساب غير معروف",
            "seller_actions": [
                "استخدم محرك تصنيف الأقفال لتوثيق نص شاشة القفل بدقة قبل التواصل مع البائع أو الشركة المصنعة.",
                "تحقق مما إذا كان القفل هو Google FRP أو حساب الشركة المصنعة أو إدارة مؤسسات MDM.",
            ],
            "official_google_recovery": "قم بتصنيف نوع القفل بأدلة موثقة قبل بدء خطوات الاسترداد.",
        },
    },
}


class PreviousOwnerRecoveryService:
    """Provides bilingual previous-owner recovery guidance and tracks progress safely."""

    def __init__(
        self,
        audit_repository: SqlAlchemyAuditLogRepository | None = None,
        recovery_repository: SqlAlchemyRecoveryCaseRepository | None = None,
    ) -> None:
        self._audit = audit_repository
        self._recovery_repo = recovery_repository

    def get_guidance(
        self,
        scenario: SellerRecoveryScenario,
        *,
        manufacturer: str = "Generic Android",
        language: str = "en",
    ) -> PreviousOwnerGuidance:
        """Return structured English or Arabic guidance for the given scenario."""
        lang = "ar" if language == "ar" else "en"
        entry = _SCENARIO_DATA[scenario][lang]

        if lang == "ar":
            settings_removal = (
                "على جهاز أندرويد مفتوح: الإعدادات > كلمات المرور والحسابات > اختر حساب جوجل > إزالة الحساب."
            )
            proper_reset = (
                "بعد إزالة جميع الحسابات: الإعدادات > النظام (أو الإدارة العامة) > خيارات إعادة الضبط > محو جميع البيانات (إعادة ضبط المصنع)."
            )
            mfr_guidance = self._manufacturer_guidance_ar(manufacturer)
            security_notice = (
                "تنبيه أمني: لا تطلب كلمة مرور البائع أبداً، ولا تقم بتخزين رموز التحقق، ولا تستخدم أدوات تجاوز غير مصرح بها."
            )
        else:
            settings_removal = (
                "On an unlocked Android device: Settings > Passwords & accounts > select the Google account > Remove account."
            )
            proper_reset = (
                "Only after removing all accounts: Settings > System (or General Management) > Reset options > Erase all data (Factory reset)."
            )
            mfr_guidance = self._manufacturer_guidance_en(manufacturer)
            security_notice = (
                "Security Notice: Never ask the seller for their password, never store verification codes, and never use unauthorized FRP bypass tools."
            )

        return PreviousOwnerGuidance(
            scenario=scenario,
            language=lang,
            title=str(entry["title"]),
            seller_actions=list(entry["seller_actions"]),  # type: ignore[arg-type]
            official_google_recovery=str(entry["official_google_recovery"]),
            android_settings_removal=settings_removal,
            proper_factory_reset=proper_reset,
            manufacturer_guidance=mfr_guidance,
            security_notice=security_notice,
        )

    @staticmethod
    def _manufacturer_guidance_en(manufacturer: str) -> str:
        m = manufacturer.strip().lower()
        if "samsung" in m:
            return "Samsung: Also remove the Samsung Account (Settings > Samsung account > Sign out) and check Samsung Find My Mobile."
        if any(x in m for x in ("xiaomi", "redmi", "poco")):
            return "Xiaomi/Redmi/POCO: Also sign out of the Mi Account (Settings > Mi Account > Sign out) before resetting."
        if any(x in m for x in ("huawei", "honor")):
            return "Huawei/Honor: Also sign out of Huawei ID / Honor ID before factory reset."
        return f"{manufacturer or 'Android'}: Ensure both Google Account and any OEM cloud account are removed in Settings before resetting."

    @staticmethod
    def _manufacturer_guidance_ar(manufacturer: str) -> str:
        m = manufacturer.strip().lower()
        if "samsung" in m:
            return "سامسونج: تأكد أيضاً من تسجيل الخروج من حساب سامسونج (الإعدادات > حساب سامسونج > تسجيل الخروج)."
        if any(x in m for x in ("xiaomi", "redmi", "poco")):
            return "شاومي/ريدمي/بوكو: تأكد أيضاً من تسجيل الخروج من حساب Mi Account قبل إعادة الضبط."
        if any(x in m for x in ("huawei", "honor")):
            return "هواوي/هونر: تأكد أيضاً من تسجيل الخروج من حساب Huawei ID / Honor ID قبل إعادة الضبط."
        return f"{manufacturer or 'أندرويد'}: تأكد من إزالة حساب جوجل وأي حساب سحابي للشركة المصنعة من الإعدادات قبل إعادة الضبط."

    @staticmethod
    def _reject_sensitive_secrets(text: str) -> None:
        if _OTP_OR_PASSWORD_RE.search(text):
            raise MobileHeroError(
                "Sensitive credentials (passwords or verification codes) must never be stored.",
                code="MHT_SECURITY_SECRET_REJECTED",
            )

    def record_progress(
        self,
        *,
        scenario: SellerRecoveryScenario,
        seller_status: str,
        notes: str,
        case_id: str | None = None,
    ) -> None:
        """Record seller recovery progress without storing passwords or OTP codes."""
        self._reject_sensitive_secrets(notes)

        if case_id and self._recovery_repo is not None:
            self._recovery_repo.update_fields(
                case_id,
                event_type="SELLER_WIZARD_PROGRESS",
                event_summary=f"Scenario={scenario.value}, Status={seller_status}. {notes}".strip(),
                seller_contact_status=seller_status,
                seller_notes=notes,
            )

        if self._audit is not None:
            self._audit.record(
                event_type="PREVIOUS_OWNER_PROGRESS",
                actor="user",
                target=case_id or scenario.value,
                outcome=DiagnosticOutcome.VERIFIED,
                details={"scenario": scenario.value, "seller_status": seller_status},
            )

    def verify_final_setup(
        self,
        *,
        setup_completed: bool,
        evidence_summary: str,
        case_id: str | None = None,
    ) -> DiagnosticOutcome:
        """Verify final device setup only when explicit observed evidence is provided."""
        self._reject_sensitive_secrets(evidence_summary)
        if not setup_completed or not evidence_summary.strip():
            return DiagnosticOutcome.UNKNOWN

        if case_id and self._recovery_repo is not None:
            self._recovery_repo.update_fields(
                case_id,
                event_type="FINAL_SETUP_VERIFIED",
                event_summary=f"Final setup verified: {evidence_summary.strip()}",
                recovery_status=RecoveryCaseStatus.RESOLVED_VERIFIED.value,
                progress_percent=100,
                evidence_summary=evidence_summary.strip(),
                final_outcome="Verified device setup completed cleanly.",
            )

        if self._audit is not None:
            self._audit.record(
                event_type="FINAL_SETUP_VERIFIED",
                actor="user",
                target=case_id or "wizard",
                outcome=DiagnosticOutcome.VERIFIED,
                details={"evidence": evidence_summary.strip()},
            )
        return DiagnosticOutcome.VERIFIED
