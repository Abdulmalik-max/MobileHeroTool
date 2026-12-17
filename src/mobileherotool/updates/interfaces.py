"""Update management layer interfaces."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import UpdateInfo


@runtime_checkable
class UpdateManager(Protocol):
    """Checks and verifies signed application updates."""

    def check_for_updates(self) -> UpdateInfo:
        """Query the update manifest over HTTPS without auto-installing unverified binaries."""
        ...
