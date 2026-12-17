"""Reusable section header widget with title, subtitle, and readiness badge."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from mobileherotool.domain.statuses import FeatureStatus


class SectionHeader(QWidget):
    """Consistent page header for every sidebar workspace."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        status: FeatureStatus,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 8)
        layout.setSpacing(4)

        top = QHBoxLayout()
        self._title_label = QLabel(title, self)
        self._title_label.setObjectName("SectionTitle")

        self._status_pill = QLabel(status.value, self)
        self._status_pill.setObjectName("StatusPill")
        self._status_pill.setProperty("status", status.value)

        top.addWidget(self._title_label, 1)
        top.addWidget(self._status_pill, 0)
        layout.addLayout(top)

        self._subtitle_label = QLabel(subtitle, self)
        self._subtitle_label.setObjectName("SectionSubtitle")
        self._subtitle_label.setWordWrap(True)
        layout.addWidget(self._subtitle_label)

    def set_text(self, title: str, subtitle: str) -> None:
        """Update header text on language switch."""
        self._title_label.setText(title)
        self._subtitle_label.setText(subtitle)
