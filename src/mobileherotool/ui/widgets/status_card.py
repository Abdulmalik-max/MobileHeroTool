"""Reusable modern status card widget."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mobileherotool.domain.statuses import FeatureStatus


class StatusCard(QFrame):
    """Card displaying a module or diagnostic summary, status pill, and optional real action."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        status: FeatureStatus,
        *,
        action_label: str | None = None,
        on_action: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StatusCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        self._title_label = QLabel(title, self)
        self._title_label.setObjectName("CardTitle")
        self._title_label.setWordWrap(True)

        self._status_pill = QLabel(status.value, self)
        self._status_pill.setObjectName("StatusPill")
        self._status_pill.setProperty("status", status.value)

        top_row.addWidget(self._title_label, 1)
        top_row.addWidget(self._status_pill, 0)
        layout.addLayout(top_row)

        self._subtitle_label = QLabel(subtitle, self)
        self._subtitle_label.setObjectName("CardSubtitle")
        self._subtitle_label.setWordWrap(True)
        layout.addWidget(self._subtitle_label)

        self._action_btn: QPushButton | None = None
        if action_label and on_action is not None:
            btn_row = QHBoxLayout()
            btn_row.addStretch(1)
            self._action_btn = QPushButton(action_label, self)
            self._action_btn.clicked.connect(on_action)
            btn_row.addWidget(self._action_btn)
            layout.addLayout(btn_row)

    def set_text(self, title: str, subtitle: str, action_label: str | None = None) -> None:
        """Update card labels (used on live language switch)."""
        self._title_label.setText(title)
        self._subtitle_label.setText(subtitle)
        if self._action_btn is not None and action_label is not None:
            self._action_btn.setText(action_label)
