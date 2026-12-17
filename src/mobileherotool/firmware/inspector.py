"""Offline, read-only Firmware Manager and Partition Inspector."""

from __future__ import annotations

import hashlib
import json
import re
import struct
import tarfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.models import (
    CompatibilityEvaluation,
    CompatibilityEvaluationInput,
    DeviceIdentity,
    FirmwareSummary,
)
from mobileherotool.domain.statuses import CompatibilityDecision, DiagnosticOutcome
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository
from mobileherotool.services.compatibility_engine import CompatibilityEngine

_PROTECTED_PARTITIONS = frozenset(
    {"frp", "persist", "efs", "sec_efs", "nvram", "nvdata", "proinfo", "protect1", "protect2"}
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FirmwareFormat(StrEnum):
    """Supported offline firmware package formats."""

    ANDROID_IMAGE = "ANDROID_IMAGE"
    XML_FIRMWARE = "XML_FIRMWARE"
    MEDIATEK_SCATTER = "MEDIATEK_SCATTER"
    UNISOC_PAC = "UNISOC_PAC"
    SAMSUNG_ODIN = "SAMSUNG_ODIN"
    UNKNOWN = "UNKNOWN"


class PartitionEntry(BaseModel):
    """Partition metadata extracted from a firmware package or device."""

    name: str
    file_name: str = ""
    start_address: str = ""
    size_bytes: int | None = None
    is_protected: bool = False
    notes: str = ""


class FirmwareComponentInfo(BaseModel):
    """Component file inside a firmware package."""

    name: str
    size_bytes: int = 0
    sha256_hash: str = ""


class FirmwarePackageReport(BaseModel):
    """Read-only firmware inspection report."""

    source_path: str
    package_format: FirmwareFormat
    manufacturer: str = "Unknown"
    model_hint: str = ""
    matched_catalog_models: list[str] = Field(default_factory=list)
    firmware_version: str = "Unknown"
    android_version: str | None = None
    sha256_hash: str
    integrity_status: str = "VALID"
    components: list[FirmwareComponentInfo] = Field(default_factory=list)
    partitions: list[PartitionEntry] = Field(default_factory=list)
    outcome: DiagnosticOutcome = DiagnosticOutcome.VERIFIED
    inspected_at: datetime = Field(default_factory=_utc_now)


class DryRunMaintenancePlan(BaseModel):
    """Read-only dry-run plan (never writes firmware automatically)."""

    dry_run: bool = True
    source_path: str
    compatibility_decision: CompatibilityDecision
    steps: list[str] = Field(default_factory=list)
    skipped_protected_partitions: list[str] = Field(default_factory=list)


class DefaultFirmwareInspector:
    """Inspects local firmware packages read-only and maintains a firmware inventory."""

    def __init__(
        self,
        *,
        inventory_path: Path | None = None,
        catalog_repository: SqlAlchemyDeviceCatalogRepository | None = None,
        compatibility_engine: CompatibilityEngine | None = None,
        audit_repository: SqlAlchemyAuditLogRepository | None = None,
    ) -> None:
        self._inventory_path = inventory_path
        self._catalog = catalog_repository
        self._compat = compatibility_engine
        self._audit = audit_repository

    @staticmethod
    def compute_sha256(file_path: Path) -> str:
        h = hashlib.sha256()
        with file_path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def detect_format(package_path: Path) -> FirmwareFormat:
        """Detect firmware package format from filename and header bytes."""
        name_lower = package_path.name.lower()
        if name_lower.endswith(".tar.md5") or name_lower.endswith(".tar"):
            return FirmwareFormat.SAMSUNG_ODIN
        if name_lower.endswith(".pac"):
            return FirmwareFormat.UNISOC_PAC
        if name_lower.endswith(".xml"):
            return FirmwareFormat.XML_FIRMWARE
        if name_lower.endswith(".img"):
            return FirmwareFormat.ANDROID_IMAGE
        if name_lower.endswith(".txt"):
            try:
                head = package_path.read_text(encoding="utf-8", errors="replace")[:4096]
                if "partition_name:" in head or "partition_index:" in head:
                    return FirmwareFormat.MEDIATEK_SCATTER
            except OSError:
                pass
        return FirmwareFormat.UNKNOWN

    def verify_package_sha256(self, package_path: Path, expected_sha256: str) -> bool:
        resolved = self._validate_file(package_path)
        return self.compute_sha256(resolved).lower() == expected_sha256.strip().lower()

    def _validate_file(self, package_path: Path) -> Path:
        resolved = package_path.expanduser().resolve()
        if not resolved.exists() or not resolved.is_file():
            raise MobileHeroError(
                f"Firmware package not found: '{resolved}'.",
                code="MHT_FIRMWARE_NOT_FOUND",
            )
        return resolved

    def inspect_package(self, package_path: Path) -> FirmwareSummary:
        """FirmwareInspector interface method returning FirmwareSummary."""
        report = self.inspect_package_detailed(package_path)
        return FirmwareSummary(
            source_path=report.source_path,
            manufacturer=report.manufacturer,
            android_version=report.android_version,
            partition_count=len(report.partitions),
            partitions=[p.name for p in report.partitions],
            outcome=report.outcome,
        )

    def inspect_device_partitions(self, device: DeviceIdentity) -> FirmwareSummary:
        """Live partition inspection requires authorized device interfaces (UNKNOWN when offline)."""
        return FirmwareSummary(
            source_path=f"device:{device.device_id}",
            manufacturer=device.manufacturer,
            android_version=device.android_version,
            partition_count=0,
            partitions=[],
            outcome=DiagnosticOutcome.UNKNOWN,
        )

    def inspect_package_detailed(
        self,
        package_path: Path,
        *,
        save_to_inventory: bool = True,
    ) -> FirmwarePackageReport:
        """Perform offline, read-only inspection of a firmware package."""
        resolved = self._validate_file(package_path)
        fmt = self.detect_format(resolved)
        sha256 = self.compute_sha256(resolved)

        if fmt == FirmwareFormat.ANDROID_IMAGE:
            report = self._inspect_android_image(resolved, sha256)
        elif fmt == FirmwareFormat.XML_FIRMWARE:
            report = self._inspect_xml_package(resolved, sha256)
        elif fmt == FirmwareFormat.MEDIATEK_SCATTER:
            report = self._inspect_mediatek_scatter(resolved, sha256)
        elif fmt == FirmwareFormat.UNISOC_PAC:
            report = self._inspect_unisoc_pac(resolved, sha256)
        elif fmt == FirmwareFormat.SAMSUNG_ODIN:
            report = self._inspect_samsung_odin(resolved, sha256)
        else:
            report = FirmwarePackageReport(
                source_path=str(resolved),
                package_format=FirmwareFormat.UNKNOWN,
                sha256_hash=sha256,
                integrity_status="UNKNOWN_FORMAT",
                outcome=DiagnosticOutcome.UNKNOWN,
            )

        if report.model_hint and self._catalog is not None:
            matches = self._catalog.search_models(report.model_hint)
            report.matched_catalog_models = [m.name for m in matches]

        if save_to_inventory and self._inventory_path is not None:
            self._append_inventory(report)

        if self._audit is not None:
            self._audit.record(
                event_type="FIRMWARE_INSPECTED",
                actor="firmware_inspector",
                target=resolved.name,
                outcome=report.outcome,
                details={
                    "format": report.package_format.value,
                    "integrity": report.integrity_status,
                    "partitions": len(report.partitions),
                },
            )
        return report

    def _make_partition(
        self,
        name: str,
        *,
        file_name: str = "",
        start_address: str = "",
        size_bytes: int | None = None,
    ) -> PartitionEntry:
        clean = name.strip()
        protected = clean.lower() in _PROTECTED_PARTITIONS
        notes = "Protected security/NV partition (never modified)." if protected else ""
        return PartitionEntry(
            name=clean,
            file_name=file_name.strip(),
            start_address=start_address.strip(),
            size_bytes=size_bytes,
            is_protected=protected,
            notes=notes,
        )

    def _inspect_android_image(self, path: Path, sha256: str) -> FirmwarePackageReport:
        size = path.stat().st_size
        header = path.read_bytes()[:16]
        if header.startswith(b"ANDROID!"):
            img_type = "Android Boot/Recovery Image (ANDROID!)"
            part_name = "boot"
        elif len(header) >= 4 and struct.unpack("<I", header[:4])[0] == 0xED26FF3A:
            img_type = "Android Sparse Image"
            part_name = path.stem
        else:
            img_type = "Raw Android Image"
            part_name = path.stem

        return FirmwarePackageReport(
            source_path=str(path),
            package_format=FirmwareFormat.ANDROID_IMAGE,
            firmware_version=img_type,
            sha256_hash=sha256,
            integrity_status="VALID",
            components=[FirmwareComponentInfo(name=path.name, size_bytes=size, sha256_hash=sha256)],
            partitions=[self._make_partition(part_name, file_name=path.name, size_bytes=size)],
            outcome=DiagnosticOutcome.VERIFIED,
        )

    def _inspect_xml_package(self, path: Path, sha256: str) -> FirmwarePackageReport:
        try:
            raw = path.read_text(encoding="utf-8")
            if "<!ENTITY" in raw or "<!DOCTYPE" in raw:
                raise ValueError("External XML entities are forbidden.")
            root = ET.fromstring(raw)
        except Exception:
            return FirmwarePackageReport(
                source_path=str(path),
                package_format=FirmwareFormat.XML_FIRMWARE,
                sha256_hash=sha256,
                integrity_status="CORRUPT",
                outcome=DiagnosticOutcome.ERROR,
            )

        partitions: list[PartitionEntry] = []
        components: list[FirmwareComponentInfo] = []
        for elem in root.iter():
            tag = elem.tag.lower()
            if tag in {"program", "step", "partition"}:
                pname = (
                    elem.attrib.get("label")
                    or elem.attrib.get("partition")
                    or elem.attrib.get("name")
                    or ""
                )
                fname = elem.attrib.get("filename") or elem.attrib.get("file") or ""
                start = elem.attrib.get("start_sector") or elem.attrib.get("offset") or ""
                if pname:
                    partitions.append(
                        self._make_partition(pname, file_name=fname, start_address=start)
                    )
                if fname:
                    components.append(FirmwareComponentInfo(name=fname))

        model_hint = root.attrib.get("model") or root.attrib.get("product") or ""
        fw_ver = root.attrib.get("version") or root.attrib.get("build") or "XML Firmware Package"
        return FirmwarePackageReport(
            source_path=str(path),
            package_format=FirmwareFormat.XML_FIRMWARE,
            model_hint=model_hint,
            firmware_version=fw_ver,
            sha256_hash=sha256,
            integrity_status="VALID",
            components=components,
            partitions=partitions,
            outcome=DiagnosticOutcome.VERIFIED,
        )

    def _inspect_mediatek_scatter(self, path: Path, sha256: str) -> FirmwarePackageReport:
        text = path.read_text(encoding="utf-8", errors="replace")
        partitions: list[PartitionEntry] = []
        components: list[FirmwareComponentInfo] = []
        platform_hint = ""
        current: dict[str, str] = {}

        for line in text.splitlines():
            stripped = line.strip()
            if "platform:" in stripped and not platform_hint:
                platform_hint = stripped.split(":", 1)[1].strip()
            if stripped.startswith("- partition_index:"):
                if current.get("partition_name"):
                    partitions.append(
                        self._make_partition(
                            current["partition_name"],
                            file_name=current.get("file_name", ""),
                            start_address=current.get("linear_start_addr", ""),
                        )
                    )
                    if current.get("file_name") and current["file_name"] != "NONE":
                        components.append(FirmwareComponentInfo(name=current["file_name"]))
                current = {}
            elif ":" in stripped:
                k, v = stripped.split(":", 1)
                current[k.strip()] = v.strip()

        if current.get("partition_name"):
            partitions.append(
                self._make_partition(
                    current["partition_name"],
                    file_name=current.get("file_name", ""),
                    start_address=current.get("linear_start_addr", ""),
                )
            )
            if current.get("file_name") and current["file_name"] != "NONE":
                components.append(FirmwareComponentInfo(name=current["file_name"]))

        return FirmwarePackageReport(
            source_path=str(path),
            package_format=FirmwareFormat.MEDIATEK_SCATTER,
            manufacturer="MediaTek",
            firmware_version=platform_hint or "MediaTek Scatter",
            sha256_hash=sha256,
            integrity_status="VALID" if partitions else "INCOMPLETE",
            components=components,
            partitions=partitions,
            outcome=DiagnosticOutcome.VERIFIED if partitions else DiagnosticOutcome.UNKNOWN,
        )

    def _inspect_unisoc_pac(self, path: Path, sha256: str) -> FirmwarePackageReport:
        data = path.read_bytes()
        size = len(data)
        if size < 24:
            return FirmwarePackageReport(
                source_path=str(path),
                package_format=FirmwareFormat.UNISOC_PAC,
                manufacturer="UNISOC",
                sha256_hash=sha256,
                integrity_status="CORRUPT",
                outcome=DiagnosticOutcome.ERROR,
            )
        # Extract printable UTF-16LE or ASCII product/version hints safely
        version_hint = "UNISOC PAC"
        if b"PAC_" in data[:64]:
            m = re.search(rb"(PAC_[A-Za-z0-9_.\-]+)", data[:128])
            if m:
                version_hint = m.group(1).decode("ascii", errors="replace")

        return FirmwarePackageReport(
            source_path=str(path),
            package_format=FirmwareFormat.UNISOC_PAC,
            manufacturer="UNISOC",
            firmware_version=version_hint,
            sha256_hash=sha256,
            integrity_status="VALID",
            components=[FirmwareComponentInfo(name=path.name, size_bytes=size, sha256_hash=sha256)],
            partitions=[],
            outcome=DiagnosticOutcome.VERIFIED,
        )

    def _inspect_samsung_odin(self, path: Path, sha256: str) -> FirmwarePackageReport:
        integrity = "VALID"
        components: list[FirmwareComponentInfo] = []
        partitions: list[PartitionEntry] = []

        # Verify trailing MD5 line if .tar.md5
        if path.name.lower().endswith(".tar.md5"):
            raw = path.read_bytes()
            md5_match = re.search(rb"([0-9a-fA-F]{32})\s+[^\r\n]+\r?\n?$", raw)
            if md5_match is not None:
                tar_body = raw[: md5_match.start()]
                expected_md5 = md5_match.group(1).decode("ascii")
                actual_md5 = hashlib.md5(tar_body).hexdigest()
                if actual_md5.lower() != expected_md5.lower():
                    integrity = "CORRUPT_MD5"

        try:
            with tarfile.open(path, "r:*") as tf:
                for member in tf.getmembers():
                    if not member.isfile():
                        continue
                    components.append(
                        FirmwareComponentInfo(name=member.name, size_bytes=member.size)
                    )
                    part_name = member.name.split(".")[0]
                    partitions.append(
                        self._make_partition(
                            part_name,
                            file_name=member.name,
                            size_bytes=member.size,
                        )
                    )
        except Exception:
            integrity = "CORRUPT_TAR"

        model_match = re.search(r"(SM-[A-Z0-9]+)", path.name.upper())
        return FirmwarePackageReport(
            source_path=str(path),
            package_format=FirmwareFormat.SAMSUNG_ODIN,
            manufacturer="Samsung",
            model_hint=model_match.group(1) if model_match else "",
            firmware_version=path.stem,
            sha256_hash=sha256,
            integrity_status=integrity,
            components=components,
            partitions=partitions,
            outcome=(
                DiagnosticOutcome.VERIFIED
                if integrity == "VALID"
                else DiagnosticOutcome.ERROR
            ),
        )

    def _append_inventory(self, report: FirmwarePackageReport) -> None:
        assert self._inventory_path is not None
        self._inventory_path.parent.mkdir(parents=True, exist_ok=True)
        existing = self.list_inventory()
        filtered = [r for r in existing if r.source_path != report.source_path]
        filtered.insert(0, report)
        self._inventory_path.write_text(
            json.dumps([r.model_dump(mode="json") for r in filtered], indent=2),
            encoding="utf-8",
        )

    def list_inventory(self) -> list[FirmwarePackageReport]:
        """Return persisted offline firmware inventory."""
        if self._inventory_path is None or not self._inventory_path.exists():
            return []
        try:
            raw = json.loads(self._inventory_path.read_text(encoding="utf-8"))
            return [FirmwarePackageReport.model_validate(item) for item in raw]
        except Exception:
            return []

    def create_dry_run_plan(
        self,
        report: FirmwarePackageReport,
        eval_input: CompatibilityEvaluationInput,
    ) -> DryRunMaintenancePlan:
        """Create a read-only dry-run maintenance plan without modifying firmware."""
        evaluation: CompatibilityEvaluation
        if self._compat is not None:
            evaluation = self._compat.evaluate(eval_input)
        else:
            evaluation = CompatibilityEvaluation(
                decision=CompatibilityDecision.UNKNOWN,
                operation_id=eval_input.operation_id,
                explanation="CompatibilityEngine not configured.",
            )

        skipped_protected = [p.name for p in report.partitions if p.is_protected]
        writable_candidates = [p.name for p in report.partitions if not p.is_protected]

        steps = [
            f"[DRY-RUN] Verified package integrity={report.integrity_status} (SHA-256={report.sha256_hash[:16]}...).",
            f"[DRY-RUN] Compatibility decision: {evaluation.decision.value}.",
            f"[DRY-RUN] Non-protected partition candidates: {', '.join(writable_candidates) or 'None'}.",
            "[DRY-RUN] No firmware was written. Actual flashing requires verified, authorized OEM interfaces.",
        ]
        if skipped_protected:
            steps.append(
                f"[DRY-RUN] Protected partitions excluded: {', '.join(skipped_protected)}."
            )

        return DryRunMaintenancePlan(
            dry_run=True,
            source_path=report.source_path,
            compatibility_decision=evaluation.decision,
            steps=steps,
            skipped_protected_partitions=skipped_protected,
        )
