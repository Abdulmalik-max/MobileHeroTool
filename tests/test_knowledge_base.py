"""Tests for the dynamic, bilingual ManufacturerRecoveryKnowledgeBase."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import ConfigurationError
from mobileherotool.recovery.knowledge_base import ManufacturerKnowledgeBase
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService

EXPECTED_OEMS = {
    "Samsung",
    "Xiaomi",
    "Redmi",
    "POCO",
    "Google Pixel",
    "Huawei",
    "Honor",
    "OPPO",
    "Realme",
    "Vivo",
    "OnePlus",
    "Motorola",
    "Nokia/HMD",
    "Tecno",
    "Infinix",
    "itel",
    "Lenovo",
    "ZTE",
    "Nubia",
    "Sony",
    "ASUS",
    "Nothing",
    "TCL",
}


def test_default_knowledge_base_loads_all_23_oems_with_bilingual_fields() -> None:
    kb = ManufacturerKnowledgeBase()
    entries = kb.list_all()
    names = {e.manufacturer for e in entries}
    assert EXPECTED_OEMS.issubset(names)

    for entry in entries:
        assert entry.official_support_url.startswith("https://")
        assert entry.official_account_recovery_url.startswith("https://")
        assert entry.source_url.startswith("https://")
        assert entry.google_frp_guidance.en and entry.google_frp_guidance.ar
        assert entry.oem_account_lock_guidance.en and entry.oem_account_lock_guidance.ar
        assert entry.enterprise_management_guidance.en and entry.enterprise_management_guidance.ar
        assert entry.ownership_proof_requirements.en and entry.ownership_proof_requirements.ar
        assert entry.warranty_information.en and entry.warranty_information.ar
        assert entry.recovery_documentation.en and entry.recovery_documentation.ar


def test_search_english_and_arabic_and_freshness_check() -> None:
    kb = ManufacturerKnowledgeBase()

    en_hits = kb.search("Knox", language="en")
    assert any(e.slug == "samsung" for e in en_hits)

    ar_hits = kb.search("شاومي", language="ar")
    assert any(e.slug == "xiaomi" for e in ar_hits)

    # Freshness check: 2026-12-01 is stale relative to 2027-07-01 (>180 days)
    samsung = kb.get_by_manufacturer("Samsung")
    assert samsung is not None
    future_ref = date(2027, 7, 1)
    assert samsung.is_stale(max_age_days=180, reference_date=future_ref) is True
    assert samsung.freshness_status(max_age_days=180, reference_date=future_ref) == "STALE_NEEDS_REVIEW"
    assert kb.search("Samsung", include_stale=False, reference_date=future_ref) == []


def test_dynamic_json_update_and_validation_errors(tmp_path: Path) -> None:
    custom_json = tmp_path / "custom_kb.json"
    payload = {
        "schema_version": "1.1.0",
        "last_updated": "2026-12-17",
        "manufacturers": [
            {
                "manufacturer": "TestOEM",
                "slug": "test-oem",
                "official_support_url": "https://support.example.com/",
                "official_account_recovery_url": "https://accounts.example.com/",
                "regional_service_directory": {"Global": "https://support.example.com/centers"},
                "google_frp_guidance": {"en": "Official Google recovery.", "ar": "استرداد جوجل الرسمي."},
                "oem_account_lock_guidance": {"en": "Official OEM portal.", "ar": "بوابة الشركة الرسمية."},
                "enterprise_management_guidance": {"en": "Contact IT admin.", "ar": "تواصل مع مسؤول التقنية."},
                "ownership_proof_requirements": {"en": ["Invoice"], "ar": ["فاتورة"]},
                "warranty_information": {"en": "1 year.", "ar": "سنة واحدة."},
                "recovery_documentation": {"en": "Docs.", "ar": "وثائق."},
                "source_url": "https://support.example.com/docs",
                "last_verified_date": "2026-12-17",
            }
        ],
    }
    custom_json.write_text(json.dumps(payload), encoding="utf-8")

    kb = ManufacturerKnowledgeBase()
    kb.update_from_json(custom_json)
    assert len(kb.list_all()) == 1
    assert kb.get_by_manufacturer("TestOEM") is not None

    # Invalid http:// URL must be rejected
    bad_json = tmp_path / "bad_kb.json"
    payload["manufacturers"][0]["official_support_url"] = "http://insecure.example.com/"
    bad_json.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigurationError):
        kb.update_from_json(bad_json)


def test_recovery_service_uses_live_knowledge_base(isolated_settings: AppSettings) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        recovery = ctx.container.resolve(DefaultRecoveryWorkflowService)
        info = recovery.get_manufacturer_support("Samsung")
        assert "https://www.samsung.com/support/" in info
        assert "2026-12-01" in info
    finally:
        ctx.shutdown()
