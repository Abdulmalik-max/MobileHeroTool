"""Tests for application bootstrap, shutdown, and headless CLI entry."""

from __future__ import annotations

from sqlalchemy import func, select

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.shutdown import ShutdownManager
from mobileherotool.db.models import AuditLogRecord
from mobileherotool.domain.statuses import AppLifecycleState


def test_bootstrap_and_reliable_shutdown(isolated_settings: AppSettings) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    assert ctx.state_manager.lifecycle_state == AppLifecycleState.READY
    assert ctx.state_manager.connected_devices == 0
    assert isolated_settings.resolved_db_path.exists()

    with ctx.database_manager.session_scope() as session:
        count = session.scalar(select(func.count()).select_from(AuditLogRecord))
        assert count == 1

    errors = ctx.shutdown()
    assert errors == []
    assert ctx.state_manager.lifecycle_state == AppLifecycleState.STOPPED
    assert ctx.shutdown_manager.has_run is True

    # Calling shutdown a second time must be a safe no-op
    assert ctx.shutdown() == []


def test_shutdown_manager_runs_lifo_and_isolates_errors() -> None:
    order: list[str] = []
    mgr = ShutdownManager()
    mgr.register("first", lambda: order.append("first"))
    mgr.register("failing", lambda: (_ for _ in ()).throw(RuntimeError("hook fail")))
    mgr.register("last", lambda: order.append("last"))

    errors = mgr.shutdown()
    assert order == ["last", "first"]
    assert len(errors) == 1
    assert errors[0][0] == "failing"
