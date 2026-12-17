"""Licensing architecture layer interfaces."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import LicenseStatus


@runtime_checkable
class LicenseManager(Protocol):
    """Validates and manages application licensing state."""

    def get_status(self) -> LicenseStatus:
        """Return the current license status."""
        ...

    def activate(self, license_key: str) -> LicenseStatus:
        """Validate and store a license key."""
        ...
