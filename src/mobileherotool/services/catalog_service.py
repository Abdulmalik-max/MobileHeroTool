"""Application service for Android device catalog, import/export, and DB backup."""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any

from mobileherotool.core.exceptions import DatabaseError
from mobileherotool.db.catalog_models import DeviceModel, DeviceVariant, Manufacturer
from mobileherotool.domain.models import CompatibilityResult
from mobileherotool.domain.statuses import CompatibilityStatus, OperationRiskLevel
from mobileherotool.repositories.catalog_repository import (
    SqlAlchemyDeviceCatalogRepository,
    VariantFilter,
)


def _validate_file_path(path: Path) -> Path:
    """Resolve file path and reject empty or directory-traversal-unsafe targets."""
    resolved = path.expanduser().resolve()
    if resolved.exists() and resolved.is_dir():
        raise DatabaseError(f"Expected a file path, but got directory '{resolved}'.")
    return resolved


class DeviceCatalogService:
    """High-level service for the MobileHeroTool Android device database."""

    def __init__(
        self,
        repository: SqlAlchemyDeviceCatalogRepository,
        db_path: Path,
    ) -> None:
        self._repo = repository
        self._db_path = db_path

    def list_manufacturers(self) -> list[Manufacturer]:
        return self._repo.list_manufacturers(active_only=True)

    def search_models(
        self,
        query: str,
        *,
        manufacturer_slug: str | None = None,
    ) -> list[DeviceModel]:
        return self._repo.search_models(query, manufacturer_slug=manufacturer_slug)

    def find_exact_variant(self, model_number: str) -> DeviceVariant | None:
        """Return exact DeviceVariant match or None if unknown."""
        return self._repo.find_variant_by_exact_model_number(model_number)

    def filter_variants(self, criteria: VariantFilter) -> list[DeviceVariant]:
        return self._repo.filter_variants(criteria)

    def check_variant_compatibility(
        self,
        model_number: str,
        operation_code: str,
        connection_mode_code: str,
    ) -> CompatibilityResult:
        """Return evidence-backed compatibility, or UNKNOWN for unknown devices."""
        variant = self._repo.find_variant_by_exact_model_number(model_number)
        if variant is None:
            return CompatibilityResult(
                status=CompatibilityStatus.UNKNOWN,
                operation_id=operation_code,
                reasons=[f"Unknown device model number '{model_number}'."],
                required_risk_level=OperationRiskLevel.READ_ONLY,
            )

        compats = self._repo.list_compatibilities_for_variant(model_number)
        for c in compats:
            if (
                c.supported_operation.code == operation_code
                and c.connection_mode.code == connection_mode_code
            ):
                if not c.evidences:
                    return CompatibilityResult(
                        status=CompatibilityStatus.UNKNOWN,
                        operation_id=operation_code,
                        reasons=["Compatibility record lacks supporting evidence."],
                    )
                status = CompatibilityStatus(c.compatibility_status)
                return CompatibilityResult(
                    status=status,
                    operation_id=operation_code,
                    reasons=[
                        f"Validation: {c.validation_status}",
                        f"Evidence ({c.evidences[0].evidence_type}): {c.evidences[0].summary}",
                    ],
                    required_risk_level=OperationRiskLevel(c.supported_operation.risk_level),
                )

        return CompatibilityResult(
            status=CompatibilityStatus.UNKNOWN,
            operation_id=operation_code,
            reasons=[
                f"No compatibility evidence recorded for '{model_number}' "
                f"with {operation_code} over {connection_mode_code}."
            ],
        )

    def export_json(self, output_path: Path) -> Path:
        """Export catalog variants and firmware/chipset metadata to JSON."""
        target = _validate_file_path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        variants = self._repo.filter_variants(VariantFilter())
        payload: dict[str, Any] = {
            "manufacturers": [
                {
                    "name": m.name,
                    "slug": m.slug,
                    "country": m.country,
                }
                for m in self._repo.list_manufacturers(active_only=False)
            ],
            "variants": [
                {
                    "manufacturer_slug": v.device_model.manufacturer.slug,
                    "model_name": v.device_model.name,
                    "codename": v.device_model.codename,
                    "release_year": v.device_model.release_year,
                    "model_number": v.model_number,
                    "region": v.region,
                    "chipset": (
                        {
                            "vendor": v.chipset.vendor,
                            "name": v.chipset.name,
                            "model_code": v.chipset.model_code,
                            "architecture": v.chipset.architecture,
                        }
                        if v.chipset
                        else None
                    ),
                    "firmware_builds": [
                        {
                            "build_number": fw.build_number,
                            "android_version": (
                                fw.android_version.version_name if fw.android_version else None
                            ),
                            "security_patch": fw.security_patch,
                            "region": fw.region,
                        }
                        for fw in v.firmware_builds
                    ],
                }
                for v in variants
            ],
        }
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return target

    def import_json(self, input_path: Path) -> int:
        """Import manufacturers, models, variants, chipsets, and firmware builds from JSON."""
        source = _validate_file_path(input_path)
        if not source.exists():
            raise DatabaseError(f"JSON import file not found: '{source}'.")
        data = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise DatabaseError("JSON import root must be an object.")

        for m in data.get("manufacturers", []):
            self._repo.upsert_manufacturer(
                name=m["name"],
                slug=m["slug"],
                country=m.get("country"),
            )

        imported_variants = 0
        for item in data.get("variants", []):
            chip_data = item.get("chipset")
            chip_name: str | None = None
            if chip_data:
                chip = self._repo.upsert_chipset(
                    vendor=chip_data["vendor"],
                    name=chip_data["name"],
                    model_code=chip_data.get("model_code"),
                    architecture=chip_data.get("architecture"),
                )
                chip_name = chip.name

            model = self._repo.upsert_model(
                manufacturer_slug=item["manufacturer_slug"],
                name=item["model_name"],
                codename=item.get("codename"),
                release_year=item.get("release_year"),
            )
            variant = self._repo.upsert_variant(
                device_model_id=model.id,
                model_number=item["model_number"],
                region=item.get("region"),
                chipset_name=chip_name,
            )
            for fw in item.get("firmware_builds", []):
                self._repo.add_firmware_build(
                    device_variant_id=variant.id,
                    build_number=fw["build_number"],
                    android_version_name=fw.get("android_version"),
                    security_patch=fw.get("security_patch"),
                    region=fw.get("region"),
                )
            imported_variants += 1
        return imported_variants

    def export_csv(self, output_path: Path) -> Path:
        """Export device variants to a flat CSV file."""
        target = _validate_file_path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        variants = self._repo.filter_variants(VariantFilter())

        fieldnames = [
            "manufacturer_slug",
            "model_name",
            "codename",
            "model_number",
            "region",
            "chipset_vendor",
            "chipset_name",
        ]
        with target.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for v in variants:
                writer.writerow(
                    {
                        "manufacturer_slug": v.device_model.manufacturer.slug,
                        "model_name": v.device_model.name,
                        "codename": v.device_model.codename or "",
                        "model_number": v.model_number,
                        "region": v.region or "",
                        "chipset_vendor": v.chipset.vendor if v.chipset else "",
                        "chipset_name": v.chipset.name if v.chipset else "",
                    }
                )
        return target

    def import_csv(self, input_path: Path) -> int:
        """Import device variants from CSV."""
        source = _validate_file_path(input_path)
        if not source.exists():
            raise DatabaseError(f"CSV import file not found: '{source}'.")
        imported = 0
        with source.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                chip_name: str | None = None
                if row.get("chipset_name"):
                    chip = self._repo.upsert_chipset(
                        vendor=row.get("chipset_vendor") or "Unknown",
                        name=row["chipset_name"],
                    )
                    chip_name = chip.name

                model = self._repo.upsert_model(
                    manufacturer_slug=row["manufacturer_slug"],
                    name=row["model_name"],
                    codename=row.get("codename") or None,
                )
                self._repo.upsert_variant(
                    device_model_id=model.id,
                    model_number=row["model_number"],
                    region=row.get("region") or None,
                    chipset_name=chip_name,
                )
                imported += 1
        return imported

    def backup_database(self, destination_path: Path) -> Path:
        """Create an atomic online SQLite backup using sqlite3.Connection.backup()."""
        target = _validate_file_path(destination_path)
        if not self._db_path.exists():
            raise DatabaseError(f"Source database does not exist: '{self._db_path}'.")
        if target == self._db_path.resolve():
            raise DatabaseError("Backup destination cannot overwrite the active database.")
        target.parent.mkdir(parents=True, exist_ok=True)

        with sqlite3.connect(self._db_path) as src_conn:
            with sqlite3.connect(target) as dst_conn:
                src_conn.backup(dst_conn)
        return target
