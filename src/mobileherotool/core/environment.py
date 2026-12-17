"""Runtime environment validation for MobileHeroTool."""

from __future__ import annotations

import importlib.util
import platform
import struct
import sys
from dataclasses import dataclass, field

from mobileherotool.core.exceptions import EnvironmentValidationError

# Mapping of PyPI package name -> Python import module name
REQUIRED_PACKAGES: dict[str, str] = {
    "PySide6": "PySide6",
    "SQLAlchemy": "sqlalchemy",
    "alembic": "alembic",
    "pydantic": "pydantic",
    "pydantic-settings": "pydantic_settings",
    "pyserial": "serial",
    "httpx": "httpx",
    "cryptography": "cryptography",
    "platformdirs": "platformdirs",
}


@dataclass(frozen=True)
class EnvironmentReport:
    """Result of runtime environment validation."""

    python_version: str
    is_python_valid: bool
    platform_system: str
    platform_release: str
    platform_machine: str
    is_windows_64bit: bool
    missing_packages: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Return True when all mandatory environment checks pass."""
        return len(self.errors) == 0


def validate_environment(
    *,
    required_packages: dict[str, str] | None = None,
    raise_on_error: bool = True,
) -> EnvironmentReport:
    """Validate Python version, Windows 64-bit platform, and required dependencies."""
    packages = required_packages if required_packages is not None else REQUIRED_PACKAGES
    errors: list[str] = []
    warnings: list[str] = []
    missing_packages: list[str] = []

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    is_python_valid = sys.version_info >= (3, 12)
    if not is_python_valid:
        errors.append(f"Python 3.12+ is required, but found Python {py_ver}.")

    sys_name = platform.system()
    sys_release = platform.release()
    machine = platform.machine()
    pointer_bits = struct.calcsize("P") * 8
    is_windows_64bit = sys_name == "Windows" and pointer_bits == 64

    if sys_name != "Windows":
        errors.append(f"Windows 10/11 64-bit is required, but detected '{sys_name}'.")
    elif pointer_bits != 64:
        errors.append(f"64-bit Python/Windows is required, but detected {pointer_bits}-bit.")
    else:
        try:
            win_ver = sys.getwindowsversion()  # type: ignore[attr-defined]
            if win_ver.major < 10:
                warnings.append(
                    f"Windows {win_ver.major}.{win_ver.minor} detected; "
                    "Windows 10/11 64-bit is recommended."
                )
        except AttributeError:
            pass

    for pkg_name, import_name in packages.items():
        if importlib.util.find_spec(import_name) is None:
            missing_packages.append(pkg_name)

    if missing_packages:
        errors.append(
            "Missing required dependencies: "
            + ", ".join(missing_packages)
            + ". Install them with: pip install -r requirements.txt"
        )

    report = EnvironmentReport(
        python_version=py_ver,
        is_python_valid=is_python_valid,
        platform_system=sys_name,
        platform_release=sys_release,
        platform_machine=machine,
        is_windows_64bit=is_windows_64bit,
        missing_packages=missing_packages,
        warnings=warnings,
        errors=errors,
    )

    if raise_on_error and not report.is_valid:
        raise EnvironmentValidationError(
            " | ".join(report.errors),
            missing_dependencies=report.missing_packages,
            issues=report.errors,
        )

    return report
