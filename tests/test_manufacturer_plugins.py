"""Tests for the MobileHeroTool manufacturer plugin system."""

from __future__ import annotations

import pytest

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.domain.models import DeviceIdentity
from mobileherotool.domain.statuses import CompatibilityStatus, DiagnosticOutcome, FeatureStatus
from mobileherotool.plugins import (
    DefaultPluginRegistry,
    FailingMockPlugin,
    GenericAndroidPlugin,
    MockManufacturerPlugin,
    SamsungPlugin,
)

EXPECTED_PLUGIN_IDS = {
    "generic.android",
    "oem.samsung",
    "chipset.qualcomm",
    "chipset.mediatek",
    "chipset.unisoc",
    "oem.xiaomi",
    "oem.other",
}


def test_all_7_plugin_groups_load_and_declare_required_metadata(
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    try:
        registry = ctx.container.resolve(DefaultPluginRegistry)
        descriptors = registry.list_descriptors()
        ids = {d.plugin_id for d in descriptors}
        assert EXPECTED_PLUGIN_IDS == ids
        assert registry.load_errors == []

        for desc in descriptors:
            assert desc.name
            assert desc.version
            assert isinstance(desc.supported_models, list)
            assert isinstance(desc.supported_chipsets, list)
            assert isinstance(desc.connection_modes, list)
            assert isinstance(desc.dependencies, list)
            assert isinstance(desc.available_capabilities, list)
            assert isinstance(desc.diagnostic_operations, list)
            assert isinstance(desc.backup_capabilities, list)
            assert isinstance(desc.firmware_inspection_capabilities, list)
            assert isinstance(desc.compatibility_evidence, list)
            assert desc.validation_status
    finally:
        ctx.shutdown()


def test_plugin_enable_disable_and_device_resolution() -> None:
    registry = DefaultPluginRegistry()
    registry.load_plugins()

    samsung_dev = DeviceIdentity(
        device_id="adb:R58N",
        manufacturer="Samsung",
        model="Galaxy S23",
    )
    resolved = registry.resolve_for_device(samsung_dev)
    assert resolved is not None
    assert resolved.descriptor.plugin_id == "oem.samsung"

    # Disable Samsung plugin -> falls back to Generic Android
    registry.disable_plugin("oem.samsung")
    assert registry.is_enabled("oem.samsung") is False
    fallback = registry.resolve_for_device(samsung_dev)
    assert fallback is not None
    assert fallback.descriptor.plugin_id == "generic.android"

    # Re-enable Samsung plugin
    registry.enable_plugin("oem.samsung")
    assert registry.is_enabled("oem.samsung") is True
    assert registry.resolve_for_device(samsung_dev).descriptor.plugin_id == "oem.samsung"  # type: ignore[union-attr]

    with pytest.raises(KeyError):
        registry.enable_plugin("nonexistent.plugin")


def test_individual_plugin_failures_do_not_crash_registry() -> None:
    registry = DefaultPluginRegistry(
        plugin_factories=[
            lambda: FailingMockPlugin(fail_on_load=True),  # type: ignore[return-value]
            lambda: FailingMockPlugin(fail_on_load=False),  # type: ignore[return-value]
            SamsungPlugin,
            GenericAndroidPlugin,
        ]
    )
    descriptors = registry.load_plugins()
    # Failing load is recorded, remaining 3 plugins still load cleanly
    assert len(registry.load_errors) == 1
    assert len(descriptors) == 3

    # FailingMockPlugin raises in supports_device, registry must isolate and continue
    dev = DeviceIdentity(device_id="adb:123", manufacturer="Samsung", model="Galaxy A54")
    resolved = registry.resolve_for_device(dev)
    assert resolved is not None
    assert resolved.descriptor.plugin_id == "oem.samsung"


def test_mock_plugins_and_proprietary_oem_honesty() -> None:
    mock = MockManufacturerPlugin(manufacturer="MockOEM")
    assert mock.descriptor.is_mock is True
    assert mock.descriptor.status == FeatureStatus.EXPERIMENTAL

    dev = DeviceIdentity(device_id="adb:mock1", manufacturer="MockOEM", model="MockPhone X1")
    compat = mock.check_operation_compatibility(dev, "diag.device_info")
    assert compat.status == CompatibilityStatus.COMPATIBLE

    # Proprietary OEM plugins must not fake success
    samsung = SamsungPlugin()
    s_dev = DeviceIdentity(device_id="adb:s1", manufacturer="Samsung", model="Galaxy S23")
    s_compat = samsung.check_operation_compatibility(s_dev, "oem.odin_flash")
    assert s_compat.status == CompatibilityStatus.UNKNOWN
    diags = samsung.run_oem_diagnostics(s_dev)
    assert diags[0].outcome == DiagnosticOutcome.NOT_APPLICABLE
