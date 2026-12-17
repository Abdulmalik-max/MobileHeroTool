"""SQLAlchemy repository for the MobileHeroTool Android device catalog."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from mobileherotool.core.exceptions import DatabaseError
from mobileherotool.db.catalog_models import (
    AndroidVersion,
    Chipset,
    CompatibilityEvidence,
    ConnectionMode,
    DeviceCompatibility,
    DeviceModel,
    DeviceVariant,
    FirmwareBuild,
    HardwareRevision,
    Manufacturer,
    SupportedOperation,
)
from mobileherotool.db.session import DatabaseManager


@dataclass(frozen=True)
class VariantFilter:
    """Filter criteria for querying device variants."""

    manufacturer_slug: str | None = None
    model_query: str | None = None
    exact_model_number: str | None = None
    chipset_name: str | None = None
    android_version: str | None = None
    firmware_build: str | None = None


class SqlAlchemyDeviceCatalogRepository:
    """Manages CRUD, search, filtering, and evidence-backed compatibility records."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def list_manufacturers(self, *, active_only: bool = True) -> list[Manufacturer]:
        """Return manufacturers ordered alphabetically."""
        with self._db.session_scope() as session:
            stmt = select(Manufacturer).order_by(Manufacturer.name.asc())
            if active_only:
                stmt = stmt.where(Manufacturer.is_active.is_(True))
            return list(session.scalars(stmt).all())

    def get_manufacturer_by_slug(self, slug: str) -> Manufacturer | None:
        """Look up a manufacturer by slug."""
        with self._db.session_scope() as session:
            return session.scalar(select(Manufacturer).where(Manufacturer.slug == slug))

    def upsert_manufacturer(
        self,
        *,
        name: str,
        slug: str,
        country: str | None = None,
        is_active: bool = True,
        notes: str | None = None,
    ) -> Manufacturer:
        """Create or update a manufacturer."""
        with self._db.session_scope() as session:
            mfr = session.scalar(select(Manufacturer).where(Manufacturer.slug == slug))
            if mfr is None:
                mfr = Manufacturer(
                    name=name,
                    slug=slug,
                    country=country,
                    is_active=is_active,
                    notes=notes,
                )
                session.add(mfr)
            else:
                mfr.name = name
                mfr.country = country
                mfr.is_active = is_active
                mfr.notes = notes
            session.flush()
            session.refresh(mfr)
            return mfr

    def upsert_chipset(
        self,
        *,
        vendor: str,
        name: str,
        model_code: str | None = None,
        architecture: str | None = None,
    ) -> Chipset:
        """Create or update a chipset record."""
        with self._db.session_scope() as session:
            chip = session.scalar(select(Chipset).where(Chipset.name == name))
            if chip is None:
                chip = Chipset(
                    vendor=vendor,
                    name=name,
                    model_code=model_code,
                    architecture=architecture,
                )
                session.add(chip)
            else:
                chip.vendor = vendor
                chip.model_code = model_code
                chip.architecture = architecture
            session.flush()
            session.refresh(chip)
            return chip

    def upsert_model(
        self,
        *,
        manufacturer_slug: str,
        name: str,
        codename: str | None = None,
        release_year: int | None = None,
    ) -> DeviceModel:
        """Create or update a device model under an existing manufacturer."""
        with self._db.session_scope() as session:
            mfr = session.scalar(select(Manufacturer).where(Manufacturer.slug == manufacturer_slug))
            if mfr is None:
                raise DatabaseError(f"Manufacturer '{manufacturer_slug}' does not exist.")
            model = session.scalar(
                select(DeviceModel).where(
                    DeviceModel.manufacturer_id == mfr.id,
                    DeviceModel.name == name,
                )
            )
            if model is None:
                model = DeviceModel(
                    manufacturer_id=mfr.id,
                    name=name,
                    codename=codename,
                    release_year=release_year,
                )
                session.add(model)
            else:
                model.codename = codename
                model.release_year = release_year
            session.flush()
            session.refresh(model)
            return model

    def search_models(
        self,
        query: str,
        *,
        manufacturer_slug: str | None = None,
    ) -> list[DeviceModel]:
        """Case-insensitive search by model name or codename."""
        with self._db.session_scope() as session:
            stmt = select(DeviceModel).join(Manufacturer)
            if manufacturer_slug:
                stmt = stmt.where(Manufacturer.slug == manufacturer_slug)
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(
                DeviceModel.name.ilike(pattern) | DeviceModel.codename.ilike(pattern)
            ).order_by(DeviceModel.name.asc())
            return list(session.scalars(stmt).all())

    def upsert_variant(
        self,
        *,
        device_model_id: str,
        model_number: str,
        region: str | None = None,
        chipset_name: str | None = None,
        notes: str | None = None,
    ) -> DeviceVariant:
        """Create or update a device variant by exact model_number."""
        with self._db.session_scope() as session:
            chipset_id: str | None = None
            if chipset_name:
                chip = session.scalar(select(Chipset).where(Chipset.name == chipset_name))
                if chip is None:
                    raise DatabaseError(f"Chipset '{chipset_name}' does not exist.")
                chipset_id = chip.id

            variant = session.scalar(
                select(DeviceVariant).where(DeviceVariant.model_number == model_number)
            )
            if variant is None:
                variant = DeviceVariant(
                    device_model_id=device_model_id,
                    model_number=model_number,
                    region=region,
                    chipset_id=chipset_id,
                    notes=notes,
                )
                session.add(variant)
            else:
                variant.device_model_id = device_model_id
                variant.region = region
                variant.chipset_id = chipset_id
                variant.notes = notes
            session.flush()
            session.refresh(variant)
            return variant

    def delete_variant(self, model_number: str) -> bool:
        """Delete a device variant by exact model number. Returns True if deleted."""
        with self._db.session_scope() as session:
            variant = session.scalar(
                select(DeviceVariant).where(DeviceVariant.model_number == model_number)
            )
            if variant is None:
                return False
            session.delete(variant)
            return True

    def find_variant_by_exact_model_number(self, model_number: str) -> DeviceVariant | None:
        """Exact match lookup by model_number. Returns None for unknown devices."""
        with self._db.session_scope() as session:
            stmt = (
                select(DeviceVariant)
                .options(
                    selectinload(DeviceVariant.device_model).selectinload(DeviceModel.manufacturer),
                    selectinload(DeviceVariant.chipset),
                    selectinload(DeviceVariant.firmware_builds).selectinload(
                        FirmwareBuild.android_version
                    ),
                    selectinload(DeviceVariant.hardware_revisions),
                )
                .where(DeviceVariant.model_number == model_number.strip())
            )
            return session.scalar(stmt)

    def filter_variants(self, criteria: VariantFilter) -> list[DeviceVariant]:
        """Filter variants by manufacturer, model, exact model number, chipset, Android, or firmware."""
        with self._db.session_scope() as session:
            stmt = (
                select(DeviceVariant)
                .join(DeviceModel, DeviceVariant.device_model_id == DeviceModel.id)
                .join(Manufacturer, DeviceModel.manufacturer_id == Manufacturer.id)
                .options(
                    selectinload(DeviceVariant.device_model).selectinload(DeviceModel.manufacturer),
                    selectinload(DeviceVariant.chipset),
                    selectinload(DeviceVariant.firmware_builds).selectinload(
                        FirmwareBuild.android_version
                    ),
                )
            )
            if criteria.manufacturer_slug:
                stmt = stmt.where(Manufacturer.slug == criteria.manufacturer_slug)
            if criteria.model_query:
                pattern = f"%{criteria.model_query.strip()}%"
                stmt = stmt.where(
                    DeviceModel.name.ilike(pattern) | DeviceVariant.model_number.ilike(pattern)
                )
            if criteria.exact_model_number:
                stmt = stmt.where(
                    DeviceVariant.model_number == criteria.exact_model_number.strip()
                )
            if criteria.chipset_name:
                stmt = stmt.join(Chipset, DeviceVariant.chipset_id == Chipset.id).where(
                    Chipset.name.ilike(f"%{criteria.chipset_name.strip()}%")
                )
            if criteria.android_version or criteria.firmware_build:
                stmt = stmt.join(
                    FirmwareBuild,
                    FirmwareBuild.device_variant_id == DeviceVariant.id,
                )
                if criteria.android_version:
                    stmt = stmt.join(
                        AndroidVersion,
                        FirmwareBuild.android_version_id == AndroidVersion.id,
                    ).where(AndroidVersion.version_name == criteria.android_version.strip())
                if criteria.firmware_build:
                    stmt = stmt.where(
                        FirmwareBuild.build_number.ilike(f"%{criteria.firmware_build.strip()}%")
                    )

            stmt = stmt.distinct().order_by(DeviceVariant.model_number.asc())
            return list(session.scalars(stmt).all())

    def add_hardware_revision(
        self,
        *,
        device_variant_id: str,
        revision_code: str,
        board_id: str | None = None,
        notes: str | None = None,
    ) -> HardwareRevision:
        """Add or update a hardware revision for a device variant."""
        with self._db.session_scope() as session:
            rev = session.scalar(
                select(HardwareRevision).where(
                    HardwareRevision.device_variant_id == device_variant_id,
                    HardwareRevision.revision_code == revision_code,
                )
            )
            if rev is None:
                rev = HardwareRevision(
                    device_variant_id=device_variant_id,
                    revision_code=revision_code,
                    board_id=board_id,
                    notes=notes,
                )
                session.add(rev)
            else:
                rev.board_id = board_id
                rev.notes = notes
            session.flush()
            session.refresh(rev)
            return rev

    def add_firmware_build(
        self,
        *,
        device_variant_id: str,
        build_number: str,
        android_version_name: str | None = None,
        security_patch: str | None = None,
        region: str | None = None,
    ) -> FirmwareBuild:
        """Add or update a firmware build for a device variant."""
        with self._db.session_scope() as session:
            android_id: str | None = None
            if android_version_name:
                av = session.scalar(
                    select(AndroidVersion).where(
                        AndroidVersion.version_name == android_version_name
                    )
                )
                if av is None:
                    raise DatabaseError(
                        f"AndroidVersion '{android_version_name}' does not exist."
                    )
                android_id = av.id

            fw = session.scalar(
                select(FirmwareBuild).where(
                    FirmwareBuild.device_variant_id == device_variant_id,
                    FirmwareBuild.build_number == build_number,
                )
            )
            if fw is None:
                fw = FirmwareBuild(
                    device_variant_id=device_variant_id,
                    android_version_id=android_id,
                    build_number=build_number,
                    security_patch=security_patch,
                    region=region,
                )
                session.add(fw)
            else:
                fw.android_version_id = android_id
                fw.security_patch = security_patch
                fw.region = region
            session.flush()
            session.refresh(fw)
            return fw

    def record_compatibility_with_evidence(
        self,
        *,
        model_number: str,
        operation_code: str,
        connection_mode_code: str,
        compatibility_status: str,
        validation_status: str,
        evidence_type: str,
        source: str,
        summary: str,
        verified_by: str = "system",
        notes: str | None = None,
    ) -> DeviceCompatibility:
        """Create/update a DeviceCompatibility record backed by mandatory CompatibilityEvidence."""
        if not validation_status.strip():
            raise DatabaseError("validation_status is required for compatibility records.")
        if not evidence_type.strip() or not source.strip() or not summary.strip():
            raise DatabaseError(
                "Every compatibility record must include evidence_type, source, and summary."
            )

        with self._db.session_scope() as session:
            variant = session.scalar(
                select(DeviceVariant).where(DeviceVariant.model_number == model_number)
            )
            if variant is None:
                raise DatabaseError(f"DeviceVariant '{model_number}' not found.")
            op = session.scalar(
                select(SupportedOperation).where(SupportedOperation.code == operation_code)
            )
            if op is None:
                raise DatabaseError(f"SupportedOperation '{operation_code}' not found.")
            mode = session.scalar(
                select(ConnectionMode).where(ConnectionMode.code == connection_mode_code)
            )
            if mode is None:
                raise DatabaseError(f"ConnectionMode '{connection_mode_code}' not found.")

            compat = session.scalar(
                select(DeviceCompatibility).where(
                    DeviceCompatibility.device_variant_id == variant.id,
                    DeviceCompatibility.supported_operation_id == op.id,
                    DeviceCompatibility.connection_mode_id == mode.id,
                )
            )
            if compat is None:
                compat = DeviceCompatibility(
                    device_variant_id=variant.id,
                    supported_operation_id=op.id,
                    connection_mode_id=mode.id,
                    compatibility_status=compatibility_status,
                    validation_status=validation_status,
                    notes=notes,
                )
                session.add(compat)
                session.flush()
            else:
                compat.compatibility_status = compatibility_status
                compat.validation_status = validation_status
                compat.notes = notes

            evidence = CompatibilityEvidence(
                device_compatibility_id=compat.id,
                evidence_type=evidence_type,
                source=source,
                summary=summary,
                verified_by=verified_by,
            )
            session.add(evidence)
            session.flush()
            session.refresh(compat)
            return compat

    def list_compatibilities_for_variant(self, model_number: str) -> list[DeviceCompatibility]:
        """Return compatibility records with evidence for a variant."""
        with self._db.session_scope() as session:
            variant = session.scalar(
                select(DeviceVariant).where(DeviceVariant.model_number == model_number)
            )
            if variant is None:
                return []
            stmt = (
                select(DeviceCompatibility)
                .options(
                    selectinload(DeviceCompatibility.supported_operation),
                    selectinload(DeviceCompatibility.connection_mode),
                    selectinload(DeviceCompatibility.evidences),
                )
                .where(DeviceCompatibility.device_variant_id == variant.id)
            )
            return list(session.scalars(stmt).all())
