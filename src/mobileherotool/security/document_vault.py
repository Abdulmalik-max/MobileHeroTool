"""Encrypted storage vault for sensitive purchase and ownership documents."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet

from mobileherotool.core.exceptions import MobileHeroError


@dataclass(frozen=True)
class StoredDocument:
    """Metadata of an encrypted document stored in the vault."""

    original_filename: str
    encrypted_path: Path
    sha256_hash: str
    size_bytes: int


class DocumentVault:
    """Encrypts and stores sensitive recovery case attachments using Fernet (AES-128-CBC + HMAC)."""

    def __init__(self, vault_dir: Path, *, key_path: Path | None = None) -> None:
        self._vault_dir = vault_dir.resolve()
        self._key_path = (key_path or (self._vault_dir / ".vault.key")).resolve()
        self._vault_dir.mkdir(parents=True, exist_ok=True)
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self) -> bytes:
        if self._key_path.exists():
            return self._key_path.read_bytes().strip()
        key = Fernet.generate_key()
        self._key_path.parent.mkdir(parents=True, exist_ok=True)
        self._key_path.write_bytes(key)
        return key

    def store_encrypted(self, case_id: str, source_file: Path) -> StoredDocument:
        """Read source_file, compute SHA-256, encrypt bytes, and store under vault_dir/case_id."""
        src = source_file.expanduser().resolve()
        if not src.exists() or not src.is_file():
            raise MobileHeroError(
                f"Attachment file not found: '{src}'.",
                code="MHT_VAULT_NOT_FOUND",
            )

        raw_bytes = src.read_bytes()
        return self.store_bytes_encrypted(case_id, src.name, raw_bytes)

    def store_bytes_encrypted(
        self,
        folder_id: str,
        filename: str,
        raw_bytes: bytes,
    ) -> StoredDocument:
        """Compute SHA-256, encrypt raw_bytes in memory, and store under vault_dir/folder_id."""
        digest = hashlib.sha256(raw_bytes).hexdigest()
        encrypted_bytes = self._fernet.encrypt(raw_bytes)

        case_dir = (self._vault_dir / folder_id).resolve()
        if self._vault_dir not in case_dir.parents and case_dir != self._vault_dir:
            raise MobileHeroError("Invalid vault path.", code="MHT_VAULT_PATH_ERROR")
        case_dir.mkdir(parents=True, exist_ok=True)

        dest = case_dir / f"{uuid.uuid4()}.enc"
        dest.write_bytes(encrypted_bytes)

        return StoredDocument(
            original_filename=Path(filename).name,
            encrypted_path=dest,
            sha256_hash=digest,
            size_bytes=len(raw_bytes),
        )

    def read_decrypted(self, encrypted_file: Path) -> bytes:
        """Decrypt and return plaintext bytes of a stored attachment."""
        enc_path = encrypted_file.expanduser().resolve()
        if not enc_path.exists() or not enc_path.is_file():
            raise MobileHeroError(
                f"Encrypted document not found: '{enc_path}'.",
                code="MHT_VAULT_NOT_FOUND",
            )
        return self._fernet.decrypt(enc_path.read_bytes())
