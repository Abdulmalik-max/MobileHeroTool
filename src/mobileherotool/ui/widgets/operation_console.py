"""Bottom operation console widget."""

from __future__ import annotations

from datetime import datetime, timezone

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class OperationConsole(QFrame):
    """Resizable bottom console displaying live application and service logs."""

    def __init__(
        self,
        title: str = "Operation Console",
        clear_label: str = "Clear",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ConsoleContainer")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(4)

        toolbar = QHBoxLayout()
        self._title_label = QLabel(title, self)
        self._title_label.setStyleSheet("font-weight: 600;")
        toolbar.addWidget(self._title_label, 1)

        self._clear_btn = QPushButton(clear_label, self)
        self._clear_btn.setProperty("secondary", True)
        self._clear_btn.clicked.connect(self.clear)
        toolbar.addWidget(self._clear_btn, 0)
        layout.addLayout(toolbar)

        self._text = QPlainTextEdit(self)
        self._text.setObjectName("OperationConsole")
        self._text.setReadOnly(True)
        layout.addWidget(self._text, 1)

    def append_log(self, message: str, *, level: str = "INFO") -> None:
        """Append a timestamped log line to the console."""
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self._text.appendPlainText(f"[{ts}] [{level}] {message}")

    def clear(self) -> None:
        """Clear console output."""
        self._text.clear()

    def set_labels(self, title: str, clear_label: str) -> None:
        """Update console labels on language change."""
        self._title_label.setText(title)
        self._clear_btn.setText(clear_label)

    def text_content(self) -> str:
        """Return current console text."""
        return self._text.toPlainText()
