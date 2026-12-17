"""Configuration management using Pydantic Settings and Windows platformdirs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from platformdirs import PlatformDirs
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from mobileherotool import APP_AUTHOR, APP_NAME
from mobileherotool.core.exceptions import ConfigurationError


def _default_dirs() -> PlatformDirs:
    return PlatformDirs(appname=APP_NAME, appauthor=APP_AUTHOR, ensure_exists=False)


class AppSettings(BaseSettings):
    """Typed application settings loaded from environment / .env and Windows dirs."""

    model_config = SettingsConfigDict(
        env_prefix="MHT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = Field(default="development", description="Runtime environment name.")
    log_level: str = Field(default="INFO", description="Logging level.")
    language: str = Field(default="en", description="UI language code ('en' or 'ar').")
    db_echo: bool = Field(default=False, description="Enable SQLAlchemy SQL echo.")

    data_dir: Path = Field(default_factory=lambda: Path(_default_dirs().user_data_dir))
    config_dir: Path = Field(default_factory=lambda: Path(_default_dirs().user_config_dir))
    log_dir: Path = Field(default_factory=lambda: Path(_default_dirs().user_log_dir))
    cache_dir: Path = Field(default_factory=lambda: Path(_default_dirs().user_cache_dir))
    db_path: Path | None = Field(default=None, description="Optional explicit SQLite path.")

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in allowed:
            raise ValueError(f"Invalid log_level '{value}'. Must be one of {sorted(allowed)}.")
        return normalized

    @field_validator("language")
    @classmethod
    def _validate_language(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"en", "ar"}:
            raise ValueError(f"Invalid language '{value}'. Supported: 'en', 'ar'.")
        return normalized

    @property
    def resolved_db_path(self) -> Path:
        """Return the resolved SQLite database file path."""
        return self.db_path if self.db_path is not None else self.data_dir / "mobileherotool.db"

    @property
    def database_url(self) -> str:
        """Return the SQLAlchemy SQLite connection URL."""
        return f"sqlite:///{self.resolved_db_path.as_posix()}"

    @property
    def user_preferences_path(self) -> Path:
        """Return path to the user preferences JSON file."""
        return self.config_dir / "settings.json"


class ConfigManager:
    """Manages application settings, Windows directories, and user preferences."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        try:
            self._settings = settings or AppSettings()
        except Exception as exc:
            raise ConfigurationError(f"Failed to load configuration: {exc}") from exc

    @property
    def settings(self) -> AppSettings:
        """Return the active AppSettings instance."""
        return self._settings

    def ensure_directories(self) -> None:
        """Create required Windows user directories if they do not exist."""
        dirs_to_create = (
            self._settings.data_dir,
            self._settings.config_dir,
            self._settings.log_dir,
            self._settings.cache_dir,
            self._settings.resolved_db_path.parent,
        )
        for directory in dirs_to_create:
            try:
                directory.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ConfigurationError(
                    f"Cannot create application directory '{directory}': {exc}"
                ) from exc

    def load_preferences(self) -> dict[str, Any]:
        """Load user preferences JSON from the Windows config directory."""
        pref_path = self._settings.user_preferences_path
        if not pref_path.exists():
            return {}
        try:
            raw = pref_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ConfigurationError("User preferences file must contain a JSON object.")
            return data
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigurationError(f"Failed to read user preferences: {exc}") from exc

    def save_preferences(self, preferences: dict[str, Any]) -> None:
        """Persist user preferences JSON into the Windows config directory."""
        self.ensure_directories()
        pref_path = self._settings.user_preferences_path
        try:
            pref_path.write_text(
                json.dumps(preferences, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError as exc:
            raise ConfigurationError(f"Failed to save user preferences: {exc}") from exc
