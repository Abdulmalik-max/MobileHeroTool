"""Programmatic Alembic migration runner."""

from __future__ import annotations

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from mobileherotool.core.exceptions import MigrationError


def get_alembic_root() -> Path:
    """Resolve the repository or PyInstaller bundle root containing alembic.ini."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and (Path(meipass) / "alembic.ini").exists():
        return Path(meipass)
    cwd_ini = Path.cwd() / "alembic.ini"
    if cwd_ini.exists():
        return Path.cwd()
    module_root = Path(__file__).resolve().parents[3]
    if (module_root / "alembic.ini").exists():
        return module_root
    raise MigrationError(
        "Could not locate alembic.ini for database migrations."
    )


def upgrade_database(
    database_url: str,
    *,
    alembic_root: Path | None = None,
    revision: str = "head",
) -> None:
    """Run Alembic migrations up to the target revision (default: head)."""
    root = alembic_root or get_alembic_root()
    ini_path = root / "alembic.ini"
    scripts_path = root / "alembic"

    if not ini_path.exists():
        raise MigrationError(f"Alembic config not found at '{ini_path}'.")
    if not scripts_path.exists():
        raise MigrationError(f"Alembic scripts directory not found at '{scripts_path}'.")

    try:
        cfg = Config(str(ini_path))
        cfg.set_main_option("script_location", str(scripts_path))
        cfg.set_main_option("sqlalchemy.url", database_url)
        command.upgrade(cfg, revision)
    except Exception as exc:
        raise MigrationError(f"Database migration to '{revision}' failed: {exc}") from exc
