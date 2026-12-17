"""Manufacturer plugins package."""

from mobileherotool.plugins.base import BaseManufacturerPlugin
from mobileherotool.plugins.groups import (
    BUILTIN_PLUGIN_CLASSES,
    GenericAndroidPlugin,
    MediaTekPlugin,
    OtherOemsPlugin,
    QualcommPlugin,
    SamsungPlugin,
    UnisocPlugin,
    XiaomiPlugin,
)
from mobileherotool.plugins.mock_plugins import FailingMockPlugin, MockManufacturerPlugin
from mobileherotool.plugins.registry import DefaultPluginRegistry

__all__ = [
    "BUILTIN_PLUGIN_CLASSES",
    "BaseManufacturerPlugin",
    "DefaultPluginRegistry",
    "FailingMockPlugin",
    "GenericAndroidPlugin",
    "MediaTekPlugin",
    "MockManufacturerPlugin",
    "OtherOemsPlugin",
    "QualcommPlugin",
    "SamsungPlugin",
    "UnisocPlugin",
    "XiaomiPlugin",
]
