"""Bilingual Help Center service backed by official documentation & Knowledge Base."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel

from mobileherotool.recovery.knowledge_base import ManufacturerKnowledgeBase


class HelpTopicCategory(StrEnum):
    """Help Center topic categories."""

    GOOGLE_RECOVERY = "GOOGLE_RECOVERY"
    OEM_ACCOUNT_RECOVERY = "OEM_ACCOUNT_RECOVERY"
    DEVICE_DIAGNOSTICS = "DEVICE_DIAGNOSTICS"
    ANDROID_UTILITIES = "ANDROID_UTILITIES"
    BACKUP = "BACKUP"
    FIRMWARE_INSPECTION = "FIRMWARE_INSPECTION"
    MANUFACTURER_DOCS = "MANUFACTURER_DOCS"
    TROUBLESHOOTING = "TROUBLESHOOTING"


class HelpArticle(BaseModel):
    """Localized Help Center article with official source URL and verification date."""

    topic_id: str
    category: HelpTopicCategory
    title: str
    summary: str
    official_url: str
    last_verified_date: date
    freshness_status: str = "CURRENT"


_STATIC_TOPICS: dict[HelpTopicCategory, dict[str, dict[str, str]]] = {
    HelpTopicCategory.GOOGLE_RECOVERY: {
        "en": {
            "title": "Google Account & FRP Official Recovery",
            "summary": "Official Google Account Recovery (accounts.google.com/signin/recovery) and device removal via myaccount.google.com/device-activity.",
            "official_url": "https://support.google.com/android/answer/7664951",
        },
        "ar": {
            "title": "الاسترداد الرسمي لحساب جوجل وحماية FRP",
            "summary": "الاسترداد الرسمي لحساب جوجل عبر accounts.google.com/signin/recovery وإزالة الجهاز من myaccount.google.com/device-activity.",
            "official_url": "https://support.google.com/android/answer/7664951",
        },
    },
    HelpTopicCategory.OEM_ACCOUNT_RECOVERY: {
        "en": {
            "title": "OEM Cloud Account Recovery",
            "summary": "Official Samsung Account, Xiaomi Mi Account, Huawei ID, and HeyTap account recovery portals and ownership proof requirements.",
            "official_url": "https://www.samsung.com/support/",
        },
        "ar": {
            "title": "استرداد حسابات الشركات المصنعة",
            "summary": "بوابات الاسترداد الرسمية لحساب سامسونج وMi Account وHuawei ID وHeyTap ومتطلبات إثبات الملكية.",
            "official_url": "https://www.samsung.com/support/",
        },
    },
    HelpTopicCategory.DEVICE_DIAGNOSTICS: {
        "en": {
            "title": "Authorized Android & Network Diagnostics",
            "summary": "Connect via authorized USB Debugging (ADB) to inspect OS, battery, storage, RAM, SIM, LTE, IMS, and VoLTE states.",
            "official_url": "https://developer.android.com/tools/adb",
        },
        "ar": {
            "title": "تشخيص أندرويد والشبكة المصرح به",
            "summary": "الاتصال عبر تصحيح أخطاء USB المصرح به (ADB) لفحص النظام والبطارية والتخزين والذاكرة والشريحة والشبكة.",
            "official_url": "https://developer.android.com/tools/adb",
        },
    },
    HelpTopicCategory.ANDROID_UTILITIES: {
        "en": {
            "title": "Android Utilities (Apps, Files, Settings & Logs)",
            "summary": "Inspect installed packages, transfer files to /sdcard/, review system settings, collect masked logcat, and perform confirmed restarts.",
            "official_url": "https://developer.android.com/tools/adb",
        },
        "ar": {
            "title": "أدوات أندرويد (التطبيقات والملفات والإعدادات والسجلات)",
            "summary": "استعراض التطبيقات المثبتة ونقل الملفات وفحص الإعدادات وجمع سجلات logcat المقنّعة وإعادة التشغيل المؤكدة.",
            "official_url": "https://developer.android.com/tools/adb",
        },
    },
    HelpTopicCategory.BACKUP: {
        "en": {
            "title": "Encrypted Backup & Restoration Planning",
            "summary": "Create Fernet-encrypted local backups verified with SHA-256 and validate restore compatibility before any restoration.",
            "official_url": "https://developer.android.com/guide/topics/data/backup",
        },
        "ar": {
            "title": "النسخ الاحتياطي المشفر وتخطيط الاستعادة",
            "summary": "إنشاء نسخ احتياطية محلية مشفرة وموثقة ببصمة SHA-256 والتحقق من التوافق قبل الاستعادة.",
            "official_url": "https://developer.android.com/guide/topics/data/backup",
        },
    },
    HelpTopicCategory.FIRMWARE_INSPECTION: {
        "en": {
            "title": "Offline Firmware & Partition Inspection",
            "summary": "Inspect Android .img, XML, MediaTek Scatter, UNISOC PAC, and Samsung Odin packages read-only with SHA-256 and dry-run plans.",
            "official_url": "https://source.android.com/docs/core/architecture/bootloader/partitions",
        },
        "ar": {
            "title": "فحص البرامج الثابتة والأقسام دون اتصال",
            "summary": "فحص حزم .img وXML وMediaTek Scatter وUNISOC PAC وSamsung Odin للقراءة فقط مع التحقق عبر SHA-256.",
            "official_url": "https://source.android.com/docs/core/architecture/bootloader/partitions",
        },
    },
    HelpTopicCategory.MANUFACTURER_DOCS: {
        "en": {
            "title": "Official Manufacturer Documentation Directory",
            "summary": "Browse verified official support and account recovery portals for all 23 major Android manufacturers.",
            "official_url": "https://support.google.com/android/",
        },
        "ar": {
            "title": "دليل وثائق الشركات المصنعة الرسمية",
            "summary": "استعراض روابط الدعم الرسمية وبوابات استرداد الحسابات لـ 23 شركة مصنعة لأجهزة أندرويد.",
            "official_url": "https://support.google.com/android/",
        },
    },
    HelpTopicCategory.TROUBLESHOOTING: {
        "en": {
            "title": "Connection & Recovery Troubleshooting",
            "summary": "Resolve unauthorized ADB prompts, missing Windows USB drivers, setup-screen UNKNOWN states, and 24-72h password reset cooldowns.",
            "official_url": "https://developer.android.com/studio/run/oem-usb",
        },
        "ar": {
            "title": "استكشاف أخطاء الاتصال والاستعادة",
            "summary": "معالجة حالة ADB غير المصرح بها وتعريفات USB على ويندوز وحالة UNKNOWN في شاشة الإعداد ومهلة 24-72 ساعة.",
            "official_url": "https://developer.android.com/studio/run/oem-usb",
        },
    },
}


class HelpCenterService:
    """Provides bilingual Help Center guides and tracked OEM knowledge entries."""

    def __init__(self, knowledge_base: ManufacturerKnowledgeBase | None = None) -> None:
        self._kb = knowledge_base

    def list_articles(
        self,
        *,
        language: str = "en",
        query: str = "",
        reference_date: date | None = None,
    ) -> list[HelpArticle]:
        """Return localized Help Center articles + tracked manufacturer documentation."""
        lang = "ar" if language == "ar" else "en"
        q = query.strip().lower()
        articles: list[HelpArticle] = []

        for category, lang_map in _STATIC_TOPICS.items():
            entry = lang_map[lang]
            art = HelpArticle(
                topic_id=f"help.{category.value.lower()}",
                category=category,
                title=entry["title"],
                summary=entry["summary"],
                official_url=entry["official_url"],
                last_verified_date=date(2026, 12, 1),
                freshness_status="CURRENT",
            )
            if not q or q in art.title.lower() or q in art.summary.lower():
                articles.append(art)

        if self._kb is not None:
            for oem in self._kb.search(query, language=lang):
                freshness = oem.freshness_status(reference_date=reference_date)
                guidance = (
                    oem.google_frp_guidance.ar if lang == "ar" else oem.google_frp_guidance.en
                )
                articles.append(
                    HelpArticle(
                        topic_id=f"oem.{oem.slug}",
                        category=HelpTopicCategory.MANUFACTURER_DOCS,
                        title=f"{oem.manufacturer} — Official Support & Recovery",
                        summary=guidance,
                        official_url=oem.official_support_url,
                        last_verified_date=oem.last_verified_date,
                        freshness_status=freshness,
                    )
                )

        return articles
