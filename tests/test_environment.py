"""Tests for runtime environment validation."""

from __future__ import annotations

import pytest

from mobileherotool.core.environment import validate_environment
from mobileherotool.core.exceptions import EnvironmentValidationError


def test_validate_environment_passes_on_host() -> None:
    report = validate_environment(raise_on_error=True)
    assert report.is_valid is True
    assert report.is_python_valid is True
    assert report.is_windows_64bit is True
    assert report.missing_packages == []


def test_validate_environment_reports_missing_dependency() -> None:
    with pytest.raises(EnvironmentValidationError) as exc_info:
        validate_environment(
            required_packages={"nonexistent-pkg-xyz": "nonexistent_pkg_xyz_mod"},
            raise_on_error=True,
        )

    err = exc_info.value
    assert "nonexistent-pkg-xyz" in err.missing_dependencies
    assert "Missing required dependencies" in str(err)


def test_validate_environment_non_raising_report_on_non_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("platform.system", lambda: "Linux")
    report = validate_environment(required_packages={}, raise_on_error=False)
    assert report.is_valid is False
    assert report.is_windows_64bit is False
    assert any("Windows 10/11 64-bit is required" in e for e in report.errors)
