"""Dynamic, searchable, bilingual manufacturer recovery knowledge base."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from mobileherotool.core.exceptions import ConfigurationError

_MEIPASS = getattr(sys, "_MEIPASS", None)
DEFAULT_KB_PATH = (
    Path(_MEIPASS) / "mobileherotool" / "data" / "manufacturer_knowledge_base.json"
    if _MEIPASS
    else Path(__file__).resolve().parents[1] / "data" / "manufacturer_knowledge_base.json"
)


def _validate_https_url(value: str) -> str:
    cleaned = value.strip()
    if not cleaned.startswith("https://"):
        raise ValueError(f"URL must use https:// scheme, got '{value}'.")
    return cleaned


class BilingualText(BaseModel):
    """Required English and Arabic text pair."""

    en: str = Field(min_length=1)
    ar: str = Field(min_length=1)


class BilingualList(BaseModel):
    """Required English and Arabic string list pair."""

    en: list[str] = Field(min_length=1)
    ar: list[str] = Field(min_length=1)


class ManufacturerKnowledgeEntry(BaseModel):
    """Validated knowledge entry for a single Android manufacturer."""

    manufacturer: str = Field(min_length=1)
    slug: str = Field(min_length=1)
    official_support_url: str
    official_account_recovery_url: str
    regional_service_directory: dict[str, str] = Field(default_factory=dict)
    google_frp_guidance: BilingualText
    oem_account_lock_guidance: BilingualText
    enterprise_management_guidance: BilingualText
    ownership_proof_requirements: BilingualList
    warranty_information: BilingualText
    recovery_documentation: BilingualText
    source_url: str
    last_verified_date: date

    @field_validator("official_support_url", "official_account_recovery_url", "source_url")
    @classmethod
    def _check_https(cls, value: str) -> str:
        return _validate_https_url(value)

    def is_stale(
        self,
        *,
        max_age_days: int = 180,
        reference_date: date | None = None,
    ) -> bool:
        """Return True if last_verified_date is older than max_age_days."""
        ref = reference_date or date.today()
        return (ref - self.last_verified_date).days > max_age_days

    def freshness_status(
        self,
        *,
        max_age_days: int = 180,
        reference_date: date | None = None,
    ) -> str:
        """Never present outdated entries as current."""
        return (
            "STALE_NEEDS_REVIEW"
            if self.is_stale(max_age_days=max_age_days, reference_date=reference_date)
            else "CURRENT"
        )


class KnowledgeBaseDocument(BaseModel):
    """Root JSON schema for manufacturer_knowledge_base.json."""

    schema_version: str = Field(min_length=1)
    last_updated: date
    manufacturers: list[ManufacturerKnowledgeEntry] = Field(min_length=1)


class ManufacturerKnowledgeBase:
    """Loads, validates, searches, and dynamically reloads OEM recovery knowledge."""

    def __init__(
        self,
        json_path: Path | None = None,
        *,
        max_age_days: int = 180,
    ) -> None:
        self._json_path = (json_path or DEFAULT_KB_PATH).resolve()
        self._max_age_days = max_age_days
        self._document: KnowledgeBaseDocument | None = None
        self.load()

    @property
    def json_path(self) -> Path:
        return self._json_path

    def load(self, json_path: Path | None = None) -> KnowledgeBaseDocument:
        """Load and validate the JSON knowledge base."""
        target = (json_path or self._json_path).expanduser().resolve()
        if not target.exists() or not target.is_file():
            raise ConfigurationError(f"Knowledge base JSON not found: '{target}'.")
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            doc = KnowledgeBaseDocument.model_validate(raw)
        except Exception as exc:
            raise ConfigurationError(
                f"Knowledge base validation failed for '{target}': {exc}"
            ) from exc
        self._json_path = target
        self._document = doc
        return doc

    def reload(self) -> KnowledgeBaseDocument:
        """Reload the current JSON file from disk without changing Python code."""
        return self.load(self._json_path)

    def update_from_json(self, new_json_path: Path) -> KnowledgeBaseDocument:
        """Validate a new JSON file and switch the active knowledge base to it."""
        return self.load(new_json_path)

    def list_all(self) -> list[ManufacturerKnowledgeEntry]:
        """Return all manufacturer entries."""
        assert self._document is not None
        return list(self._document.manufacturers)

    def get_by_manufacturer(self, name_or_slug: str) -> ManufacturerKnowledgeEntry | None:
        """Find a manufacturer entry by exact name or slug (case-insensitive)."""
        needle = name_or_slug.strip().lower()
        if not needle:
            return None
        for entry in self.list_all():
            if entry.slug.lower() == needle or entry.manufacturer.lower() == needle:
                return entry
        return None

    def search(
        self,
        query: str,
        *,
        language: str = "en",
        include_stale: bool = True,
        reference_date: date | None = None,
    ) -> list[ManufacturerKnowledgeEntry]:
        """Search manufacturers across name, slug, guidance, and documentation."""
        q = query.strip().lower()
        lang = "ar" if language == "ar" else "en"
        results: list[ManufacturerKnowledgeEntry] = []

        for entry in self.list_all():
            if not include_stale and entry.is_stale(
                max_age_days=self._max_age_days,
                reference_date=reference_date,
            ):
                continue
            if not q:
                results.append(entry)
                continue

            haystack = " ".join(
                [
                    entry.manufacturer,
                    entry.slug,
                    getattr(entry.google_frp_guidance, lang),
                    getattr(entry.oem_account_lock_guidance, lang),
                    getattr(entry.enterprise_management_guidance, lang),
                    getattr(entry.recovery_documentation, lang),
                    " ".join(getattr(entry.ownership_proof_requirements, lang)),
                ]
            ).lower()
            if q in haystack:
                results.append(entry)
        return results
