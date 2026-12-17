"""Application entry point for MobileHeroTool."""

from __future__ import annotations

import argparse
import signal
import sys
from collections.abc import Sequence

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.exceptions import EnvironmentValidationError, MobileHeroError


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mobileherotool",
        description="MobileHeroTool — Used Device Recovery Center",
    )
    parser.add_argument(
        "--headless-check",
        action="store_true",
        help="Bootstrap core services, verify database and shutdown, then exit without GUI.",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def run(argv: Sequence[str] | None = None) -> int:
    """Launch MobileHeroTool and return the process exit code."""
    args = _parse_args(argv)

    try:
        context = bootstrap_application()
    except EnvironmentValidationError as exc:
        print(f"Environment validation failed:\n{exc}", file=sys.stderr)
        return 2
    except MobileHeroError as exc:
        print(f"Startup failed:\n{exc}", file=sys.stderr)
        return 1

    if args.headless_check:
        context.logger.info("Headless check passed; shutting down cleanly.")
        errors = context.shutdown()
        return 1 if errors else 0

    from PySide6.QtWidgets import QApplication
    from mobileherotool.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    app.aboutToQuit.connect(context.shutdown)

    def _handle_signal(_signum: int, _frame: object) -> None:
        app.quit()

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    window = MainWindow(context)
    window.show()

    exit_code = app.exec()
    context.shutdown()
    return exit_code
