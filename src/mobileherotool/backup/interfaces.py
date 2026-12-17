"""Encrypted backup and restoration management layer interfaces."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from mobileherotool.domain.models import BackupManifest, DeviceIdentity, OperationResult


@runtime_checkable
class BackupManager(Protocol):
    """Manages encrypted device backups and user-confirmed restorations."""

    def create_encrypted_backup(
        self,
        device: DeviceIdentity,
        destination_dir: Path,
        *,
        passphrase: str,
    ) -> BackupManifest:
        """Create an encrypted backup archive in a validated directory."""
        ...

    def verify_backup(self, manifest: BackupManifest) -> bool:
        """Verify integrity of an encrypted backup archive."""
        ...

    def restore_backup(
        self,
        device: DeviceIdentity,
        manifest: BackupManifest,
        *,
        passphrase: str,
        user_confirmed: bool,
    ) -> OperationResult:
        """Restore a verified backup only after explicit user confirmation."""
        ...
