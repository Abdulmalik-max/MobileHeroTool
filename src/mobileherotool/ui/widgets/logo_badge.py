"""Vector logo emblem widget for MobileHeroTool."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class LogoBadge(QWidget):
    """Draws the MobileHeroTool navy & blue shield/device emblem."""

    def __init__(self, size: int = 36, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())

        grad = QLinearGradient(0.0, 0.0, w, h)
        grad.setColorAt(0.0, QColor("#1D4ED8"))
        grad.setColorAt(1.0, QColor("#0F172A"))

        shield = QPainterPath()
        shield.moveTo(w * 0.50, h * 0.06)
        shield.lineTo(w * 0.90, h * 0.22)
        shield.lineTo(w * 0.84, h * 0.64)
        shield.quadTo(w * 0.50, h * 0.94, w * 0.50, h * 0.94)
        shield.quadTo(w * 0.50, h * 0.94, w * 0.16, h * 0.64)
        shield.lineTo(w * 0.10, h * 0.22)
        shield.closeSubpath()

        painter.fillPath(shield, grad)
        painter.setPen(QPen(QColor("#60A5FA"), 1.5))
        painter.drawPath(shield)

        # Stylized phone silhouette inside shield
        phone_rect = QRectF(w * 0.36, h * 0.27, w * 0.28, h * 0.44)
        painter.setPen(QPen(QColor("#E2E8F0"), 1.6))
        painter.drawRoundedRect(phone_rect, 3.0, 3.0)
        painter.drawLine(
            int(w * 0.45),
            int(h * 0.65),
            int(w * 0.55),
            int(h * 0.65),
        )
        painter.end()
