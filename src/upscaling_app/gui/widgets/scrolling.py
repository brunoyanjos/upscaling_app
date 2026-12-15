"""Animated scrolling inside a QScrollArea."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEasingCurve, QObject, QPoint, QPropertyAnimation
from PySide6.QtWidgets import QScrollArea, QWidget
from shiboken6 import isValid


class SmoothScroller(QObject):
    DURATION_MS = 280

    def __init__(self, area: QScrollArea, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.area = area
        self._animation: QPropertyAnimation | None = None

    def content_y(self, widget: QWidget) -> int | None:
        """Vertical position of ``widget`` inside the scrolled content."""
        content = self.area.widget()
        if content is None or not isValid(widget):
            return None
        return widget.mapTo(content, QPoint(0, 0)).y()

    def animate_to(self, target: int, on_finish: Callable[[], None] | None = None) -> None:
        scrollbar = self.area.verticalScrollBar()
        target = max(0, min(int(target), scrollbar.maximum()))

        previous = self._animation
        if previous is not None and isValid(previous):
            previous.stop()
            previous.deleteLater()
        self._animation = None

        if target == scrollbar.value():
            if on_finish is not None:
                on_finish()
            return

        animation = QPropertyAnimation(scrollbar, b"value", self)
        animation.setDuration(self.DURATION_MS)
        animation.setStartValue(scrollbar.value())
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        if on_finish is not None:
            animation.finished.connect(on_finish)

        self._animation = animation
        animation.start()

    def scroll_to(self, widget: QWidget, offset: int = 0, on_finish=None) -> None:
        """Bring ``widget``'s top edge to ``offset`` px below the viewport top."""
        y = self.content_y(widget)
        if y is not None:
            self.animate_to(y - offset, on_finish)

    def reveal(
        self,
        widget: QWidget,
        margin: int,
        *,
        extra_below: int = 0,
        on_finish=None,
    ) -> None:
        """Scroll the minimum needed so ``widget`` (+extra_below) is visible."""
        top = self.content_y(widget)
        if top is None:
            return

        scrollbar = self.area.verticalScrollBar()
        viewport = self.area.viewport().height()
        bottom = top + widget.height() + extra_below
        current = scrollbar.value()

        if top < current + margin:
            target = top - margin
        elif bottom > current + viewport - margin:
            target = min(top - margin, bottom - viewport + margin)
        else:
            target = current

        self.animate_to(target, on_finish)
