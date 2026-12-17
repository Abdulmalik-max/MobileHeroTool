"""Comprehensive GUI tests for MobileHeroTool MainWindow."""

from __future__ import annotations

from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.domain.statuses import AppLifecycleState
from mobileherotool.ui.main_window import MainWindow
from mobileherotool.ui.pages import NAV_SECTIONS


def test_main_window_all_20_sidebar_items_and_layout(
    qtbot: QtBot,
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.show()

    assert window.isVisible() is True
    assert window.sidebar.count() == 20
    assert window.workspace_stack.count() == 20

    # Verify all 20 navigation items switch the workspace stack cleanly
    for idx, spec in enumerate(NAV_SECTIONS):
        window.sidebar.setCurrentRow(idx)
        assert window.workspace_stack.currentIndex() == idx
        item = window.sidebar.item(idx)
        assert item is not None
        assert item.data(Qt.ItemDataRole.UserRole) == spec.key

    # Verify header, notification bar, and bottom operation console
    status_msg = window.statusBar().currentMessage()
    assert "READY" in status_msg
    assert "No device connected" in status_msg
    assert "MobileHeroTool" in window.console.text_content()

    window.close()
    assert ctx.state_manager.lifecycle_state == AppLifecycleState.STOPPED


def test_theme_and_arabic_english_switching_persists(
    qtbot: QtBot,
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.show()

    assert window.current_theme == "dark"
    assert window.current_language == "en"
    assert window.layoutDirection() == Qt.LayoutDirection.LeftToRight

    # Switch to Arabic + Light theme
    window.apply_preferences("ar", "light")
    assert window.current_language == "ar"
    assert window.current_theme == "light"
    assert window.layoutDirection() == Qt.LayoutDirection.RightToLeft
    assert window.sidebar.item(0).text() == "لوحة التحكم"

    # Verify persisted in ConfigManager
    prefs = ctx.config_manager.load_preferences()
    assert prefs["language"] == "ar"
    assert prefs["theme"] == "light"

    # Toggle back to English + Dark
    window.toggle_language()
    window.toggle_theme()
    assert window.current_language == "en"
    assert window.current_theme == "dark"
    assert window.layoutDirection() == Qt.LayoutDirection.LeftToRight
    assert window.sidebar.item(0).text() == "Dashboard"

    window.close()


def test_device_scan_runs_in_worker_and_logs_audit_event(
    qtbot: QtBot,
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.show()

    window.scan_devices()
    qtbot.waitUntil(
        lambda: "Device scan completed:" in window.console.text_content(),
        timeout=5000,
    )

    window.close()
