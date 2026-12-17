"""Alembic environment configuration for MobileHeroTool."""

from __future__ import annotations

from alembic import context
from sqlalchemy import engine_from_config, pool

from mobileherotool.db.base import Base
from mobileherotool.db import backup_models as _backup_models  # noqa: F401
from mobileherotool.db import catalog_models as _catalog_models  # noqa: F401
from mobileherotool.db import enterprise_models as _enterprise_models  # noqa: F401
from mobileherotool.db import models as _models  # noqa: F401 - register ORM models
from mobileherotool.db import recovery_models as _recovery_models  # noqa: F401
from mobileherotool.db import seller_comm_models as _seller_comm_models  # noqa: F401

config = context.config
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
