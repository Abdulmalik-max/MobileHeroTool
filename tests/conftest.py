"""Shared pytest fixtures for MobileHeroTool."""

from __future__ import annotations

from pathlib import Path

import pytest

from mobileherotool.core.config import AppSettings
from mobileherotool.core.logging_setup import shutdown_logging


@pytest.fixture
def isolated_settings(tmp_path: Path) -> AppSettings:
    """Return AppSettings pointing to temporary directories for isolated tests."""
    return AppSettings(
        env="test",
        log_level="DEBUG",
        language="en",
        data_dir=tmp_path / "data",
        config_dir=tmp_path / "config",
        log_dir=tmp_path / "logs",
        cache_dir=tmp_path / "cache",
        db_path=tmp_path / "data" / "test_mobileherotool.db",
    )


@pytest.fixture(autouse=True)
def _cleanup_logging() -> None:
    """Ensure logger file handlers are closed after each test on Windows."""
    yield
    shutdown_logging()
