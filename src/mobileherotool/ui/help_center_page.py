"""PySide6 Help Center & Tutorials page backed by official documentation."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHeaderView,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from mobileherotool.domain.statuses import FeatureStatus
from mobileherotool.services.help_center import HelpCenterService
from mobileherotool.ui.i18n import Translator
from mobileherotool.ui.pages import BaseWorkspacePage
from mobileherotool.ui.widgets import SectionHeader


class HelpCenterPage(BaseWorkspacePage):
    """Searchable bilingual Help Center displaying official docs and verification dates."""

    def __init__(
        self,
        help_service: HelpCenterService,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._help = help_service
        self._translator = translator

        self._header = SectionHeader(
            translator.t("help.title"),
            translator.t("help.subtitle"),
            FeatureStatus.IMPLEMENTED,
            self._content,
        )
        self._layout.addWidget(self._header)

        self._search_input = QLineEdit(self._content)
        self._search_input.setPlaceholderText(translator.t("help.search_placeholder"))
        self._search_input.textChanged.connect(self.refresh_articles)
        self._layout.addWidget(self._search_input)

        self._table = QTableWidget(0, 5, self._content)
        self._table.setHorizontalHeaderLabels(
            ["Category", "Title", "Official Source URL", "Last Verified", "Summary"]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._layout.addWidget(self._table, 1)

        self.refresh_articles()

    def refresh_articles(self) -> None:
        articles = self._help.list_articles(
            language=self._translator.language,
            query=self._search_input.text(),
        )
        self._table.setRowCount(len(articles))
        for r, art in enumerate(articles):
            self._table.setItem(r, 0, QTableWidgetItem(art.category.value))
            self._table.setItem(r, 1, QTableWidgetItem(art.title))
            self._table.setItem(r, 2, QTableWidgetItem(art.official_url))
            self._table.setItem(
                r,
                3,
                QTableWidgetItem(
                    f"{self._translator.format_date(art.last_verified_date)} ({art.freshness_status})"
                ),
            )
            self._table.setItem(r, 4, QTableWidgetItem(art.summary))

    def retranslate(self, translator: Translator) -> None:
        self._translator = translator
        self._header.set_text(translator.t("help.title"), translator.t("help.subtitle"))
        self._search_input.setPlaceholderText(translator.t("help.search_placeholder"))
        self.refresh_articles()
