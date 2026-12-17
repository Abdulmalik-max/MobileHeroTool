"""Tests for dependency injection container and application state manager."""

from __future__ import annotations

import pytest

from mobileherotool.core.container import ServiceContainer
from mobileherotool.core.exceptions import DependencyResolutionError
from mobileherotool.core.state import AppStateManager, AppStateSnapshot
from mobileherotool.domain.statuses import AppLifecycleState


def test_service_container_singleton_and_transient() -> None:
    container = ServiceContainer()
    container.register_instance("config", {"env": "test"})
    assert container.has("config") is True
    assert container.resolve("config") == {"env": "test"}

    counter = {"n": 0}

    def make_obj() -> dict[str, int]:
        counter["n"] += 1
        return {"id": counter["n"]}

    container.register_factory("singleton_svc", make_obj, singleton=True)
    first = container.resolve("singleton_svc")
    second = container.resolve("singleton_svc")
    assert first is second

    container.register_factory("transient_svc", make_obj, singleton=False)
    t1 = container.resolve("transient_svc")
    t2 = container.resolve("transient_svc")
    assert t1 is not t2


def test_service_container_missing_raises() -> None:
    container = ServiceContainer()
    with pytest.raises(DependencyResolutionError):
        container.resolve("missing")


def test_app_state_manager_transitions_and_observers() -> None:
    state = AppStateManager()
    assert state.lifecycle_state == AppLifecycleState.UNINITIALIZED
    assert state.connected_devices == 0

    observed: list[AppStateSnapshot] = []
    state.subscribe(observed.append)

    state.transition_to(AppLifecycleState.READY)
    state.set_connected_devices(1)
    state.transition_to(AppLifecycleState.ERROR, error="boom")

    assert len(observed) == 3
    assert observed[0].lifecycle_state == AppLifecycleState.READY
    assert observed[1].connected_devices == 1
    assert observed[2].lifecycle_state == AppLifecycleState.ERROR
    assert observed[2].last_error == "boom"

    state.unsubscribe(observed.append)
    state.transition_to(AppLifecycleState.STOPPED)
    assert len(observed) == 3
