"""Dismissible notification banner widget."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


class NotificationBar(QFrame):
    """Inline notification area for system and device events."""

    def __init__(
        self,
        initial_message: str,
        dismiss_label: str = "Dismiss",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("NotificationBar")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        self._message_label = QLabel(initial_message, self)
        self._message_label.setWordWrap(True)
        layout.addWidget(self._message_label, 1)

        self._dismiss_btn = QPushButton(dismiss_label, self)
        self._dismiss_btn.setProperty("secondary", True)
        self._dismiss_btn.clicked.connect(self.hide)
        layout.addWidget(self._dismiss_btn, 0)

    def show_message(self, message: str) -> None:
        """Display a new notification message and ensure bar is visible."""
        self._message_label.setText(message)
        self.show()

    def set_dismiss_label(self, label: str) -> None:
        """Update dismiss button text on language change."""
        self._dismiss_btn.setText(label)
