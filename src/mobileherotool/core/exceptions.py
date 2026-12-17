"""Structured exception hierarchy and global error handling."""

from __future__ import annotations

import logging
import sys
import threading
from types import TracebackType
from typing import Any


class MobileHeroError(Exception):
    """Base exception for all MobileHeroTool errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "MHT_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


class EnvironmentValidationError(MobileHeroError):
    """Raised when the runtime environment fails validation."""

    def __init__(
        self,
        message: str,
        *,
        missing_dependencies: list[str] | None = None,
        issues: list[str] | None = None,
    ) -> None:
        self.missing_dependencies = missing_dependencies or []
        self.issues = issues or []
        super().__init__(
            message,
            code="MHT_ENV_INVALID",
            details={
                "missing_dependencies": self.missing_dependencies,
                "issues": self.issues,
            },
        )


class ConfigurationError(MobileHeroError):
    """Raised when application configuration is invalid or unreadable."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code="MHT_CONFIG_ERROR", details=details)


class DatabaseError(MobileHeroError):
    """Raised when database initialization or operations fail."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code="MHT_DB_ERROR", details=details)


class MigrationError(DatabaseError):
    """Raised when Alembic database migrations fail."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, details=details)
        self.code = "MHT_MIGRATION_ERROR"


class DependencyResolutionError(MobileHeroError):
    """Raised when the DI container cannot resolve a requested dependency."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code="MHT_DI_ERROR", details=details)


class ShutdownError(MobileHeroError):
    """Raised when a shutdown hook encounters an error."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code="MHT_SHUTDOWN_ERROR", details=details)


def install_global_exception_handlers(logger: logging.Logger) -> None:
    """Install global sys and threading exception hooks that log unhandled errors."""

    def _sys_excepthook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_traceback: TracebackType | None,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical(
            "Unhandled application exception: %s",
            exc_value,
            exc_info=(exc_type, exc_value, exc_traceback),
        )

    def _threading_excepthook(args: threading.ExceptHookArgs) -> None:
        logger.critical(
            "Unhandled thread exception in %s: %s",
            args.thread.name if args.thread else "unknown-thread",
            args.exc_value,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = _sys_excepthook
    threading.excepthook = _threading_excepthook
