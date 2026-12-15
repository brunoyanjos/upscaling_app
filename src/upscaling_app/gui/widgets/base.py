"""Small helpers shared by every widget module."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QVBoxLayout, QWidget

from upscaling_app.gui import icons
from upscaling_app.gui.theme import scaled_px, scaled_space, scaled_type

# Labels whose role maps to a type token get a minimum height equal to that
# token's line height, so wrapped text never clips at large text scales.
_ROLE_FONTS = {
    "brand": "body_lg",
    "title": "h1",
    "subtitle": "body_md",
    "cardTitle": "h3",
    "cardSubtitle": "body_sm",
    "description": "body_sm",
    "metricValue": "h2",
    "derivedValue": "h3",
    "resultValue": "display",
}


class Ui:
    """Scale-aware factory for sizes and common widgets."""

    def __init__(self, scale: int) -> None:
        self.scale = scale

    def space(self, name: str) -> int:
        return scaled_space(name, self.scale)

    def px(self, value: float) -> int:
        return scaled_px(value, self.scale)

    def line_height(self, token: str) -> int:
        return scaled_type(token, self.scale)[1]

    def label(self, text: str, role: str, *, wrap: bool = False) -> QLabel:
        widget = QLabel(text)
        widget.setObjectName(role)
        widget.setWordWrap(wrap)
        font_role = _ROLE_FONTS.get(role)
        if font_role:
            widget.setMinimumHeight(self.line_height(font_role))
        return widget

    def icon_label(self, name: str, size: float, color: str, width: float = 1.8) -> QLabel:
        widget = QLabel()
        side = self.px(size)
        widget.setPixmap(icons.pixmap(name, side, color, width))
        widget.setFixedSize(side, side)
        return widget


def short_source(source: str) -> str:
    """File name (plus table) of a data source; the full path goes in a tooltip.

    "/long/path/app.sqlite · f95_coefficients" → "app.sqlite · f95_coefficients",
    so a long absolute path never forces a card wider than its column.
    """
    path, separator, rest = source.partition(" · ")
    name = path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] or path
    return f"{name}{separator}{rest}"


def repolish(*widgets: QWidget) -> None:
    """Re-apply the stylesheet after a dynamic property changed."""
    for widget in widgets:
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
        widget.update()


def set_style_property(widget: QWidget, name: str, value) -> None:
    if widget.property(name) == value:
        return
    widget.setProperty(name, value)
    repolish(widget)


def hbox(spacing: int = 0, *, parent: QWidget | None = None) -> QHBoxLayout:
    layout = QHBoxLayout(parent) if parent is not None else QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


def vbox(spacing: int = 0, *, parent: QWidget | None = None) -> QVBoxLayout:
    layout = QVBoxLayout(parent) if parent is not None else QVBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


def clear_layout(layout: QLayout) -> None:
    """Remove and delete every widget and nested layout."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())
