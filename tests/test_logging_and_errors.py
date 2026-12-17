"""Tests for logging setup, sensitive data masking, and error handling."""

from __future__ import annotations

from pathlib import Path

from mobileherotool.core.exceptions import (
    DatabaseError,
    MigrationError,
    MobileHeroError,
)
from mobileherotool.core.logging_setup import (
    mask_sensitive_text,
    setup_logging,
    shutdown_logging,
)


def test_mask_sensitive_text_masks_imei_and_secrets() -> None:
    raw = "Device IMEI 354809104567891 with password=MySecret123 token:abc987"
    masked = mask_sensitive_text(raw)
    assert "354809104567891" not in masked
    assert "MySecret123" not in masked
    assert "abc987" not in masked
    assert "3548*******891" in masked
    assert "password=***" in masked
    assert "token:***" in masked


def test_setup_logging_writes_masked_file_and_releases_lock(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    logger = setup_logging(log_dir, log_level="INFO", console=False)
    logger.info("Connected device 354809104567891 password=supersecret")
    shutdown_logging()

    log_file = log_dir / "mobileherotool.log"
    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "354809104567891" not in content
    assert "supersecret" not in content
    assert "3548*******891" in content


def test_exception_hierarchy_codes() -> None:
    base = MobileHeroError("base error", code="MHT_TEST")
    assert "[MHT_TEST]" in str(base)
    assert isinstance(MigrationError("mig"), DatabaseError)
    assert MigrationError("mig").code == "MHT_MIGRATION_ERROR"
