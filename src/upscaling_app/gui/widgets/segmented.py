"""Segmented choice (one checked button) that wraps to two rows only when narrow."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QFrame, QGridLayout, QPushButton, QSizePolicy

from upscaling_app.gui.widgets.base import Ui


class SegmentedChoice(QFrame):
    """Row of exclusive segment buttons; ``fit(width)`` picks one or two rows."""

    def __init__(
        self,
        ui: Ui,
        name: str,
        options: list[tuple[str, str]],
        selected: str,
        on_click: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.setObjectName("segmented")
        self.setAccessibleName(name)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(3, 3, 3, 3)
        self._grid.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            button = QPushButton(text)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setChecked(key == selected)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(ui.px(34))
            button.clicked.connect(lambda _checked=False, value=key: on_click(value))
            self._group.addButton(button)
            self.buttons[key] = button
        self._columns = 0
        self.set_columns(len(options))

    def set_columns(self, columns: int) -> None:
        columns = max(1, min(columns, len(self.buttons)))
        if columns == self._columns:
            return
        self._columns = columns
        for button in self.buttons.values():
            self._grid.removeWidget(button)
        for index, button in enumerate(self.buttons.values()):
            self._grid.addWidget(button, index // columns, index % columns)
        for column in range(self._grid.columnCount()):
            self._grid.setColumnStretch(column, 1 if column < columns else 0)

    def single_row_width(self) -> int:
        """Width needed to show every option on one row."""
        margins = self._grid.contentsMargins()
        widths = sum(button.sizeHint().width() for button in self.buttons.values())
        return widths + self._grid.spacing() * (len(self.buttons) - 1) + margins.left() + margins.right()

    def fit(self, available: int) -> None:
        """One row when it fits in ``available`` pixels, otherwise two."""
        if available <= 0:
            return
        if self.single_row_width() <= available:
            self.set_columns(len(self.buttons))
        else:
            self.set_columns((len(self.buttons) + 1) // 2)
