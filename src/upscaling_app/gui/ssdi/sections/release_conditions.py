"""Step 3 — release geometry and operating conditions."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.scenario import RELEASE_KEYS, gas_density_required, parse_number
from upscaling_app.gui.ssdi.state import SSDIFormState
from upscaling_app.gui.widgets import NumericField, SectionCard, Ui

# key → (label, unit, placeholder); a number placeholder is shown as "e.g. …"
RELEASE_FIELDS = {
    "nozzle_diameter": ("Nozzle diameter", "mm", "470"),
    "oil_flow": ("Oil flow rate", "m³/day", "12000"),
    "gor": ("Local GOR", "m³/m³", "0.9"),
    "gas_density": ("Gas density at release", "kg/m³", "Required if GOR > 0"),
}


def placeholder_text(text: str) -> str:
    if parse_number(text) is not None:
        return tr("e.g. {value}", value=text)
    return tr(text)
assert tuple(RELEASE_FIELDS) == RELEASE_KEYS


class ReleaseConditionsSection(SectionCard):
    inputs_changed = Signal()

    def __init__(self, ui: Ui, state: SSDIFormState) -> None:
        super().__init__(
            ui,
            tr("Release conditions"),
            tr(
                "Configure the release geometry and operating conditions. "
                "Initial values are illustrative."
            ),
            step=3,
        )
        self._state = state

        grid = QGridLayout()
        grid.setHorizontalSpacing(ui.space("lg"))
        grid.setVerticalSpacing(ui.space("lg"))
        self.fields: dict[str, NumericField] = {}

        for index, (key, (label, unit, placeholder)) in enumerate(RELEASE_FIELDS.items()):
            field = NumericField(
                ui,
                tr(label),
                tr(unit),
                value=state.values.get(key, ""),
                placeholder=placeholder_text(placeholder),
            )
            field.editor.textChanged.connect(
                lambda text, name=key: self._on_text_changed(name, text)
            )
            grid.addWidget(field, index // 2, index % 2, Qt.AlignmentFlag.AlignTop)
            self.fields[key] = field

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.body.addLayout(grid)
        self._update_gas_density_warning()

    def _on_text_changed(self, key: str, text: str) -> None:
        self._state.values[key] = text
        self._update_gas_density_warning()
        self.inputs_changed.emit()

    def _update_gas_density_warning(self) -> None:
        values = self._state.values
        gas = parse_number(values.get("gas_density", ""))
        missing = gas_density_required(values) and (gas is None or gas <= 0)
        self.fields["gas_density"].set_warning(
            tr("Required because GOR > 0") if missing else None
        )
