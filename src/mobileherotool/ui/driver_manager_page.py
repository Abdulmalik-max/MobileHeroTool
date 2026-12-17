"""PySide6 Windows Driver Manager page (read-only status + official links)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.services.driver_manager import DriverManagerService
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader


class DriverManagerPage(BaseWorkspacePage):
    """Displays connected USB driver status and official OEM driver links."""

    def __init__(
        self,
        driver_service: DriverManagerService,
        translator: Translator,
        *,
        on_log: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._drivers = driver_service
        self._on_log = on_log

        self._header = SectionHeader(
            translator.t("nav.driver_manager"),
            "Windows USB driver status inspection and official OEM driver download links (no silent installation of unverified drivers).",
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        btn_row = QHBoxLayout()
        self._refresh_btn = QPushButton("Check Driver Status", self._content)
        self._refresh_btn.clicked.connect(self.refresh_status)
        btn_row.addWidget(self._refresh_btn)
        btn_row.addStretch(1)
        self._layout.addLayout(btn_row)

        self._layout.addWidget(QLabel("Connected USB Driver Status:", self._content))
        self._status_table = QTableWidget(0, 4, self._content)
        self._status_table.setHorizontalHeaderLabels(["VID:PID", "Description", "COM Port", "Driver Status"])
        self._status_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._status_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._layout.addWidget(self._status_table)

        self._layout.addWidget(QLabel("Official OEM Driver Download Links:", self._content))
        self._links_table = QTableWidget(0, 4, self._content)
        self._links_table.setHorizontalHeaderLabels(["Vendor", "Driver Name", "Official HTTPS URL", "Notes"])
        self._links_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._links_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._layout.addWidget(self._links_table, 1)

        links = self._drivers.list_official_driver_links()
        self._links_table.setRowCount(len(links))
        for r, lnk in enumerate(links):
            self._links_table.setItem(r, 0, QTableWidgetItem(lnk.vendor))
            self._links_table.setItem(r, 1, QTableWidgetItem(lnk.driver_name))
            self._links_table.setItem(r, 2, QTableWidgetItem(lnk.official_url))
            self._links_table.setItem(r, 3, QTableWidgetItem(lnk.notes))

    def refresh_status(self) -> None:
        endpoints = self._drivers.list_connected_driver_statuses()
        self._status_table.setRowCount(len(endpoints))
        for r, ep in enumerate(endpoints):
            vid_pid = f"{ep.usb_vid or '----'}:{ep.usb_pid or '----'}"
            self._status_table.setItem(r, 0, QTableWidgetItem(vid_pid))
            self._status_table.setItem(r, 1, QTableWidgetItem(ep.description or ""))
            self._status_table.setItem(r, 2, QTableWidgetItem(ep.com_port or ""))
            self._status_table.setItem(r, 3, QTableWidgetItem(ep.driver_status or "UNKNOWN"))
        if self._on_log:
            self._on_log(f"Driver status check completed: {len(endpoints)} USB endpoint(s) inspected.")

    def retranslate(self, translator: Translator) -> None:
        self._header.set_text(
            translator.t("nav.driver_manager"),
            "Windows USB driver status inspection and official OEM driver download links (no silent installation of unverified drivers).",
        )
