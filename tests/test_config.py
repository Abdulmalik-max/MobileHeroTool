"""Tests for configuration manager and Windows directory handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from mobileherotool.core.config import AppSettings, ConfigManager
from mobileherotool.core.exceptions import ConfigurationError


def test_default_settings_use_windows_user_dirs() -> None:
    settings = AppSettings()
    assert "MobileHeroTool" in str(settings.data_dir)
    assert "MobileHeroTool" in str(settings.config_dir)
    assert "MobileHeroTool" in str(settings.log_dir)
    assert settings.database_url.startswith("sqlite:///")


def test_config_manager_creates_dirs_and_persists_preferences(
    isolated_settings: AppSettings,
) -> None:
    manager = ConfigManager(settings=isolated_settings)
    manager.ensure_directories()

    assert isolated_settings.data_dir.is_dir()
    assert isolated_settings.config_dir.is_dir()
    assert isolated_settings.log_dir.is_dir()
    assert isolated_settings.cache_dir.is_dir()

    assert manager.load_preferences() == {}
    manager.save_preferences({"theme": "dark", "language": "ar"})
    loaded = manager.load_preferences()
    assert loaded == {"theme": "dark", "language": "ar"}


def test_invalid_settings_raise_configuration_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        AppSettings(log_level="INVALID_LEVEL", data_dir=tmp_path)

    with pytest.raises(ValueError):
        AppSettings(language="fr", data_dir=tmp_path)

    # Corrupted preferences file raises ConfigurationError
    settings = AppSettings(
        data_dir=tmp_path / "d",
        config_dir=tmp_path / "c",
        log_dir=tmp_path / "l",
        cache_dir=tmp_path / "ca",
    )
    mgr = ConfigManager(settings=settings)
    mgr.ensure_directories()
    settings.user_preferences_path.write_text("{not-valid-json", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        mgr.load_preferences()
