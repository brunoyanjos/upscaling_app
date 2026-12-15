"""Form inputs: numeric fields with the unit inside the box."""

from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import QLabel, QLineEdit, QWidget

from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets.base import Ui, hbox, set_style_property, vbox


def attach_number_validator(
    editor: QLineEdit, *, top: float = 1e12, decimals: int = 8
) -> None:
    """Accept non-negative numbers written with a dot, no group separators."""
    validator = QDoubleValidator(0.0, top, decimals, editor)
    locale = QLocale.c()
    locale.setNumberOptions(QLocale.NumberOption.RejectGroupSeparator)
    validator.setLocale(locale)
    editor.setValidator(validator)


class UnitLineEdit(QLineEdit):
    """QLineEdit with a unit label drawn inside its right edge."""

    def __init__(self, ui: Ui, unit: str = "", *, mono: bool = True) -> None:
        super().__init__()
        self.setObjectName("fieldInput")
        self.setProperty("mono", mono)
        self.setMinimumHeight(ui.space("huge") - ui.space("xs"))
        self._gap = ui.space("md")

        self._unit = QLabel(unit, self)
        self._unit.setObjectName("unitSuffix")
        self._unit.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._unit.setVisible(bool(unit))
        self._unit.ensurePolished()
        self._unit.adjustSize()

        if unit:
            self.setTextMargins(0, 0, self._unit.width() + self._gap // 2, 0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._unit.adjustSize()
        self._unit.move(
            self.width() - self._unit.width() - self._gap,
            (self.height() - self._unit.height()) // 2,
        )


class NumericField(QWidget):
    """Label + numeric input with unit + optional hint below."""

    def __init__(
        self,
        ui: Ui,
        label: str,
        unit: str,
        *,
        value: str = "",
        placeholder: str = "",
        top: float = 1e12,
        decimals: int = 8,
    ) -> None:
        super().__init__()
        self._ui = ui

        layout = vbox(ui.space("sm") - 2, parent=self)

        self.label = ui.label(label, "fieldLabel", wrap=True)
        layout.addWidget(self.label)

        self.editor = UnitLineEdit(ui, unit)
        self.editor.setText(value)
        self.editor.setPlaceholderText(placeholder)
        self.editor.setAccessibleName(f"{label} ({unit})" if unit else label)
        attach_number_validator(self.editor, top=top, decimals=decimals)
        self.label.setBuddy(self.editor)
        layout.addWidget(self.editor)

        self._hint_row = QWidget()
        hint_layout = hbox(ui.space("xs") + 2, parent=self._hint_row)
        self._hint_icon = ui.icon_label("alert", 14, COLORS["warning"], 2.0)
        self._hint = ui.label("", "hint", wrap=True)
        hint_layout.addWidget(self._hint_icon, 0, Qt.AlignmentFlag.AlignTop)
        hint_layout.addWidget(self._hint, 1)
        self._hint_row.hide()
        layout.addWidget(self._hint_row)

    def set_warning(self, message: str | None) -> None:
        """Show (or clear, with None) a warning state and message."""
        warning = bool(message)
        set_style_property(self.editor, "state", "warning" if warning else "")
        set_style_property(self._hint, "tone", "warning" if warning else "")
        self._hint.setText(message or "")
        self._hint_row.setVisible(warning)
        self.editor.setAccessibleDescription(message or "")
