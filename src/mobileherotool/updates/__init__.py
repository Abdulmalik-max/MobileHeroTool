"""Update management package."""

from mobileherotool.updates.interfaces import UpdateManager
from mobileherotool.updates.service import DefaultUpdateManager, SignedUpdateManifest

__all__ = ["DefaultUpdateManager", "SignedUpdateManifest", "UpdateManager"]
