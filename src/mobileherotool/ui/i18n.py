"""English and Arabic localization dictionary and translator for MobileHeroTool."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from PySide6.QtCore import QLocale

LanguageCode = Literal["en", "ar"]

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "app.title": "MobileHeroTool",
        "app.subtitle": "Used Device Recovery Center & Android Servicing",
        "header.no_device": "No device connected",
        "header.refresh_devices": "Scan Devices",
        "header.connected_fmt": "{count} device(s) connected",
        "header.state_fmt": "State: {state}",
        "console.title": "Operation Console",
        "console.clear": "Clear",
        "notification.ready": "Platform ready. Connect an Android device or inspect local diagnostics.",
        "notification.dismiss": "Dismiss",
        "nav.dashboard": "Dashboard",
        "nav.used_device_recovery": "Used Device Recovery",
        "nav.frp_diagnostics": "FRP Diagnostics",
        "nav.device_manager": "Device Manager",
        "nav.device_information": "Device Information",
        "nav.samsung": "Samsung",
        "nav.qualcomm": "Qualcomm",
        "nav.mediatek": "MediaTek",
        "nav.unisoc": "UNISOC",
        "nav.network_tools": "Network Tools",
        "nav.backup_restore": "Backup & Restore",
        "nav.firmware_manager": "Firmware Manager",
        "nav.partition_inspector": "Partition Inspector",
        "nav.boot_recovery": "Boot & Recovery",
        "nav.android_utilities": "Android Utilities",
        "nav.reports": "Reports",
        "nav.operation_history": "Operation History",
        "nav.tutorials": "Tutorials",
        "nav.driver_manager": "Driver Manager",
        "nav.settings": "Settings",
        "action.refresh_history": "Refresh History",
        "action.apply_settings": "Save Preferences",
        "settings.language": "Interface Language",
        "settings.theme": "Color Theme",
        "settings.theme_dark": "Dark Navy & Blue",
        "settings.theme_light": "Light",
        "settings.lang_en": "English (LTR)",
        "settings.lang_ar": "العربية (RTL)",
        "settings.paths_title": "Windows Environment & Storage Paths",
        "history.col_time": "Timestamp (UTC)",
        "history.col_event": "Event Type",
        "history.col_actor": "Actor",
        "history.col_target": "Target",
        "history.col_outcome": "Outcome",
        "module.not_available_note": "Hardware adapter / workflow module not yet implemented in this milestone. No simulated actions are shown.",
        "dashboard.env_card": "Runtime Environment",
        "dashboard.db_card": "SQLite & Alembic Database",
        "dashboard.recovery_card": "Used Device Recovery Center",
        "dashboard.frp_card": "FRP Diagnostics Engine",
        "dashboard.adapters_card": "Device Discovery (ADB/Fastboot/USB/Serial)",
        "dashboard.security_card": "Security & Audit Trail",
        "reports.title": "Reports Center",
        "reports.subtitle": "Generate localized English & Arabic reports in PDF, HTML, TXT, and JSON formats.",
        "reports.type_label": "Report Type",
        "reports.format_label": "Export Format",
        "reports.language_label": "Report Language",
        "reports.export_btn": "Export Report",
        "help.title": "Help Center & Official Documentation",
        "help.subtitle": "Official Google, OEM, diagnostic, backup, firmware, and troubleshooting guides with verification dates.",
        "help.search_placeholder": "Search official guides or manufacturers...",
        "help.verified_fmt": "Last Verified: {date} ({status})",
    },
    "ar": {
        "app.title": "MobileHeroTool",
        "app.subtitle": "مركز استعادة الأجهزة المستعملة وصيانة أندرويد",
        "header.no_device": "لا يوجد جهاز متصل",
        "header.refresh_devices": "فحص الأجهزة",
        "header.connected_fmt": "{count} جهاز متصل",
        "header.state_fmt": "الحالة: {state}",
        "console.title": "وحدة تحكم العمليات",
        "console.clear": "مسح",
        "notification.ready": "المنصة جاهزة. قم بتوصيل جهاز أندرويد أو استعراض التشخيصات المحلية.",
        "notification.dismiss": "إغلاق",
        "nav.dashboard": "لوحة التحكم",
        "nav.used_device_recovery": "استعادة الأجهزة المستعملة",
        "nav.frp_diagnostics": "تشخيص قفل FRP",
        "nav.device_manager": "إدارة الأجهزة",
        "nav.device_information": "معلومات الجهاز",
        "nav.samsung": "سامسونج",
        "nav.qualcomm": "كوالكوم",
        "nav.mediatek": "ميدياتك",
        "nav.unisoc": "يونيسوك",
        "nav.network_tools": "أدوات الشبكة",
        "nav.backup_restore": "النسخ الاحتياطي والاستعادة",
        "nav.firmware_manager": "إدارة البرامج الثابتة",
        "nav.partition_inspector": "فاحص الأقسام",
        "nav.boot_recovery": "الإقلاع والاسترداد",
        "nav.android_utilities": "أدوات أندرويد",
        "nav.reports": "التقارير",
        "nav.operation_history": "سجل العمليات",
        "nav.tutorials": "الشروحات",
        "nav.driver_manager": "إدارة التعريفات",
        "nav.settings": "الإعدادات",
        "action.refresh_history": "تحديث السجل",
        "action.apply_settings": "حفظ التفضيلات",
        "settings.language": "لغة الواجهة",
        "settings.theme": "المظهر",
        "settings.theme_dark": "أزرق داكن (ليلي)",
        "settings.theme_light": "فاتح",
        "settings.lang_en": "English (LTR)",
        "settings.lang_ar": "العربية (RTL)",
        "settings.paths_title": "بيئة ويندوز ومسارات التخزين",
        "history.col_time": "الوقت (UTC)",
        "history.col_event": "نوع الحدث",
        "history.col_actor": "المنفذ",
        "history.col_target": "الهدف",
        "history.col_outcome": "النتيجة",
        "module.not_available_note": "وحدة الاتصال بالأجهزة أو سير العمل غير مفعلة بعد في هذه المرحلة. لا توجد أزرار وهمية.",
        "dashboard.env_card": "بيئة التشغيل",
        "dashboard.db_card": "قاعدة بيانات SQLite و Alembic",
        "dashboard.recovery_card": "مركز استعادة الأجهزة المستعملة",
        "dashboard.frp_card": "محرك تشخيص قفل FRP",
        "dashboard.adapters_card": "اكتشاف الأجهزة (ADB/Fastboot/USB/Serial)",
        "dashboard.security_card": "الأمان وسجل التدقيق",
        "reports.title": "مركز التقارير",
        "reports.subtitle": "إنشاء تقارير مترجمة بالعربية والإنجليزية بصيغ PDF وHTML وTXT وJSON.",
        "reports.type_label": "نوع التقرير",
        "reports.format_label": "صيغة التصدير",
        "reports.language_label": "لغة التقرير",
        "reports.export_btn": "تصدير التقرير",
        "help.title": "مركز المساعدة والوثائق الرسمية",
        "help.subtitle": "أدلة جوجل والشركات المصنعة والتشخيص والنسخ الاحتياطي واستكشاف الأخطاء مع تواريخ التحقق.",
        "help.search_placeholder": "ابحث في الأدلة الرسمية أو الشركات المصنعة...",
        "help.verified_fmt": "آخر تحقق: {date} ({status})",
    },
}


class Translator:
    """Provides English and Arabic string lookup for the desktop UI."""

    def __init__(self, language: LanguageCode = "en") -> None:
        self._language: LanguageCode = language if language in ("en", "ar") else "en"

    @property
    def language(self) -> LanguageCode:
        return self._language

    @language.setter
    def language(self, value: LanguageCode) -> None:
        if value not in ("en", "ar"):
            raise ValueError(f"Unsupported language: {value}")
        self._language = value

    def t(self, key: str, **kwargs: object) -> str:
        """Translate key into the active language, falling back to English or the key."""
        lang_map = TRANSLATIONS.get(self._language, TRANSLATIONS["en"])
        template = lang_map.get(key) or TRANSLATIONS["en"].get(key) or key
        if kwargs:
            return template.format(**kwargs)
        return template

    def qt_locale(self) -> QLocale:
        """Return QLocale for the active UI language."""
        return (
            QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia)
            if self._language == "ar"
            else QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        )

    def format_number(self, value: int | float) -> str:
        """Format numbers using the active locale (Arabic or English)."""
        return self.qt_locale().toString(value)

    def format_date(self, value: date | datetime) -> str:
        """Format dates using the active locale."""
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M")
        return value.strftime("%Y-%m-%d")
