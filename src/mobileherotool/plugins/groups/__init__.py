"""Independent manufacturer plugin groups."""

from mobileherotool.plugins.groups.generic_android import GenericAndroidPlugin
from mobileherotool.plugins.groups.mediatek import MediaTekPlugin
from mobileherotool.plugins.groups.other_oems import OtherOemsPlugin
from mobileherotool.plugins.groups.qualcomm import QualcommPlugin
from mobileherotool.plugins.groups.samsung import SamsungPlugin
from mobileherotool.plugins.groups.unisoc import UnisocPlugin
from mobileherotool.plugins.groups.xiaomi import XiaomiPlugin

BUILTIN_PLUGIN_CLASSES = (
    SamsungPlugin,
    XiaomiPlugin,
    QualcommPlugin,
    MediaTekPlugin,
    UnisocPlugin,
    OtherOemsPlugin,
    GenericAndroidPlugin,
)

__all__ = [
    "BUILTIN_PLUGIN_CLASSES",
    "GenericAndroidPlugin",
    "MediaTekPlugin",
    "OtherOemsPlugin",
    "QualcommPlugin",
    "SamsungPlugin",
    "UnisocPlugin",
    "XiaomiPlugin",
]
