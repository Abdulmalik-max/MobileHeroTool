"""Signed update checking and Ed25519 package verification."""

from __future__ import annotations

import hashlib
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel

from mobileherotool import __version__
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.models import UpdateInfo
from mobileherotool.domain.statuses import FeatureStatus


class SignedUpdateManifest(BaseModel):
    """Metadata for a signed application update package."""

    version: str
    download_url: str
    sha256_hex: str
    signature_hex: str
    release_notes: str = ""


class DefaultUpdateManager:
    """Verifies update manifests and Ed25519 signatures over HTTPS."""

    def __init__(
        self,
        *,
        current_version: str = __version__,
        public_key_bytes: bytes | None = None,
        latest_manifest: SignedUpdateManifest | None = None,
    ) -> None:
        self._current_version = current_version
        self._public_key = (
            Ed25519PublicKey.from_public_bytes(public_key_bytes)
            if public_key_bytes is not None
            else None
        )
        self._latest_manifest = latest_manifest

    def check_for_updates(self) -> UpdateInfo:
        if self._latest_manifest is None:
            return UpdateInfo(
                current_version=self._current_version,
                latest_version=self._current_version,
                update_available=False,
                release_notes="No remote update manifest configured (local mode).",
                status=FeatureStatus.IMPLEMENTED,
            )
        if not self._latest_manifest.download_url.startswith("https://"):
            raise MobileHeroError(
                "Update download URL must use HTTPS.",
                code="MHT_INSECURE_UPDATE_URL",
            )
        available = self._latest_manifest.version != self._current_version
        return UpdateInfo(
            current_version=self._current_version,
            latest_version=self._latest_manifest.version,
            update_available=available,
            release_notes=self._latest_manifest.release_notes,
            status=FeatureStatus.IMPLEMENTED,
        )

    def verify_signed_package(
        self,
        package_path: Path,
        manifest: SignedUpdateManifest,
    ) -> bool:
        """Verify SHA-256 and Ed25519 signature of a downloaded update package."""
        if self._public_key is None:
            raise MobileHeroError(
                "Trusted Ed25519 public key is required to verify update packages.",
                code="MHT_UPDATE_KEY_MISSING",
            )
        resolved = package_path.expanduser().resolve()
        if not resolved.exists() or not resolved.is_file():
            raise MobileHeroError(f"Update package not found: '{resolved}'.")

        raw = resolved.read_bytes()
        actual_sha = hashlib.sha256(raw).hexdigest()
        if actual_sha.lower() != manifest.sha256_hex.strip().lower():
            raise MobileHeroError(
                "Update package SHA-256 mismatch.",
                code="MHT_UPDATE_HASH_MISMATCH",
            )

        try:
            self._public_key.verify(bytes.fromhex(manifest.signature_hex), raw)
        except (InvalidSignature, ValueError) as exc:
            raise MobileHeroError(
                "Update package failed Ed25519 signature verification.",
                code="MHT_UPDATE_SIGNATURE_INVALID",
            ) from exc
        return True
