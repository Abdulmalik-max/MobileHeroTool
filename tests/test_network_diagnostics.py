"""Tests for MobileHeroTool Network Diagnostics and gated configuration writes."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.diagnostics.network_diagnostics import (
    ApnConfigInput,
    DefaultNetworkDiagnosticsService,
)
from mobileherotool.domain.models import CompatibilityEvaluationInput, DeviceEndpoint
from mobileherotool.domain.statuses import (
    CompatibilityStatus,
    ConnectionTransport,
    DeviceMode,
    DiagnosticOutcome,
)
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository
from mobileherotool.services.compatibility_engine import CompatibilityEngine


class _MockNetworkTransport:
    transport = ConnectionTransport.ADB

    def identify(self, endpoint: DeviceEndpoint):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        del endpoint, timeout_seconds
        cmd = list(args)
        if cmd == ["shell", "getprop"]:
            return (
                "[gsm.sim.state]: [READY,ABSENT]\n"
                "[gsm.operator.alpha]: [CarrierOne,]\n"
                "[gsm.operator.numeric]: [310260,]\n"
                "[persist.radio.multisim.config]: [dsds]\n"
                "[ro.telephony.lte_bands]: [B2,B4,B12,B66]\n"
                "[persist.dbg.volte_avail_ovr]: [1]\n"
                "[ro.csc.sales_code]: [XAA]\n"
                "[ril.official_cscver]: [S911BXXU3]\n"
                "[ro.csc.country_code]: [US]\n"
            )
        if cmd == ["shell", "dumpsys", "telephony.registry"]:
            return "mSignalStrength=SignalStrength: rsrp=-92 rsrq=-8 rssnr=14 earfcn=5230\n"
        if cmd == ["shell", "dumpsys", "ims"]:
            return "mImsRegistered=true VoiceOverLTE=available\n"
        if cmd == ["shell", "content", "query", "--uri", "content://telephony/carriers"]:
            return "Row: 0 name=CarrierOne LTE, apn=fast.carrier.com, mcc=310, mnc=260, type=default,supl\n"
        if cmd == ["shell", "settings", "get", "global", "preferred_network_mode"]:
            return "26\n"
        return ""


def test_network_diagnostics_read_only_parses_all_13_features(
    isolated_settings: AppSettings,
    tmp_path: Path,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        audit_repo = ctx.container.resolve(SqlAlchemyAuditLogRepository)
        net = DefaultNetworkDiagnosticsService(
            _MockNetworkTransport(),
            audit_repository=audit_repo,
        )
        ep = DeviceEndpoint(
            endpoint_id="adb:354809104567891",
            transport=ConnectionTransport.ADB,
            serial_or_port="354809104567891",
            mode=DeviceMode.ANDROID_OS,
        )

        report = net.inspect_network(ep)
        assert report.outcome == DiagnosticOutcome.VERIFIED
        assert "354809104567891" not in report.serial_masked
        assert report.carrier_name == "CarrierOne"
        assert report.carrier_numeric == "310260"
        assert report.is_dual_sim is True
        assert len(report.sim_slots) == 2
        assert report.sim_slots[0].state == "READY"
        assert report.sim_slots[1].state == "ABSENT"
        assert len(report.apn_entries) == 1
        assert report.apn_entries[0].apn == "fast.carrier.com"
        assert report.preferred_network_mode == "26"
        assert report.lte_info.rsrp == "-92"
        assert report.supported_bands == ["B2", "B4", "B12", "B66"]
        assert report.ims_status == "REGISTERED"
        assert report.volte_status == "ENABLED"
        assert report.csc_info.sales_code == "XAA"
        assert len(report.troubleshooting_findings) >= 1

        json_p = net.export_configuration_report(report, tmp_path / "net.json", fmt="json")
        md_p = net.export_configuration_report(report, tmp_path / "net.md", fmt="md")
        assert json.loads(json_p.read_text(encoding="utf-8"))["ims_status"] == "REGISTERED"
        assert "CarrierOne" in md_p.read_text(encoding="utf-8")
    finally:
        ctx.shutdown()


def test_network_write_gates_enforce_compat_backup_confirm_and_identity_protection(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        catalog = ctx.container.resolve(SqlAlchemyDeviceCatalogRepository)
        compat = ctx.container.resolve(CompatibilityEngine)
        audit_repo = ctx.container.resolve(SqlAlchemyAuditLogRepository)

        catalog.upsert_chipset(vendor="Qualcomm", name="Snapdragon 8 Gen 2")
        model = catalog.upsert_model(manufacturer_slug="samsung", name="Galaxy S23")
        variant = catalog.upsert_variant(
            device_model_id=model.id,
            model_number="SM-S911B",
            chipset_name="Snapdragon 8 Gen 2",
        )
        catalog.add_firmware_build(
            device_variant_id=variant.id,
            build_number="S911BXXU3",
            android_version_name="14",
        )
        with ctx.database_manager.session_scope() as session:
            from mobileherotool.db.catalog_models import SupportedOperation

            session.add(
                SupportedOperation(
                    code="network.apn_configure",
                    name="Configure APN",
                    risk_level="STANDARD",
                )
            )
        catalog.record_compatibility_with_evidence(
            model_number="SM-S911B",
            operation_code="network.apn_configure",
            connection_mode_code="ADB",
            compatibility_status=CompatibilityStatus.COMPATIBLE.value,
            validation_status="VERIFIED",
            evidence_type="LAB_TEST",
            source="MobileHero Lab",
            summary="Verified authorized APN configuration flow.",
        )

        net = DefaultNetworkDiagnosticsService(
            _MockNetworkTransport(),
            compatibility_engine=compat,
            audit_repository=audit_repo,
        )
        ep = DeviceEndpoint(
            endpoint_id="adb:SM-S911B",
            transport=ConnectionTransport.ADB,
            serial_or_port="SM-S911B",
            mode=DeviceMode.ANDROID_OS,
        )
        eval_in = CompatibilityEvaluationInput(
            manufacturer="Samsung",
            exact_model="Galaxy S23",
            variant="SM-S911B",
            chipset="Snapdragon 8 Gen 2",
            android_version="14",
            firmware="S911BXXU3",
            connection_mode="ADB",
            operation_id="network.apn_configure",
        )
        apn = ApnConfigInput(name="CarrierOne", apn="fast.carrier.com", mcc="310", mnc="260")

        # 1. Forbidden identity modification
        with pytest.raises(MobileHeroError) as exc_id:
            net.apply_apn_configuration(
                ep,
                eval_in,
                apn,
                backup_completed=True,
                user_confirmed=True,
                extra_params={"imei": "123456789012345"},
            )
        assert exc_id.value.code == "MHT_FORBIDDEN_IDENTITY_WRITE"

        # 2. Requires confirmation
        with pytest.raises(MobileHeroError) as exc_conf:
            net.apply_apn_configuration(ep, eval_in, apn, backup_completed=True, user_confirmed=False)
        assert exc_conf.value.code == "MHT_CONFIRM_REQUIRED"

        # 3. Requires backup
        with pytest.raises(MobileHeroError) as exc_bkp:
            net.apply_apn_configuration(ep, eval_in, apn, backup_completed=False, user_confirmed=True)
        assert exc_bkp.value.code == "MHT_BACKUP_REQUIRED"

        # 4. Succeeds with all gates satisfied and verifies post-operation state
        res = net.apply_apn_configuration(ep, eval_in, apn, backup_completed=True, user_confirmed=True)
        assert res.outcome == DiagnosticOutcome.VERIFIED
    finally:
        ctx.shutdown()
