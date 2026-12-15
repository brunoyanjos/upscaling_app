"""On/off switch drawn with the theme colours (Qt has no native switch)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton

from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets.base import Ui


class ToggleSwitch(QAbstractButton):
    """Checkable button painted as a switch; Space toggles it from the keyboard."""

    def __init__(self, ui: Ui, accessible_name: str, *, checked: bool = False) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(accessible_name)
        self._size = QSize(ui.px(44), ui.px(26))
        self.setFixedSize(self._size)

    def sizeHint(self) -> QSize:
        return self._size

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2

        if not self.isEnabled():
            track = QColor(COLORS["border"])
        elif self.isChecked():
            track = QColor(COLORS["accent"])
        else:
            track = QColor(COLORS["border_strong"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(rect, radius, radius)

        if self.hasFocus():
            ring = QColor(COLORS["accent_ring"])
            pen = painter.pen()
            pen.setStyle(Qt.PenStyle.SolidLine)
            pen.setColor(ring)
            pen.setWidthF(2.0)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)
            painter.setPen(Qt.PenStyle.NoPen)

        margin = rect.height() * 0.115
        knob = rect.height() - 2 * margin
        x = rect.right() - margin - knob if self.isChecked() else rect.left() + margin
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(x, rect.top() + margin, knob, knob))
        painter.end()
