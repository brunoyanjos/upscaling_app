"""Step 1 of the batch page: calibration and release conditions for every oil."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QGridLayout

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.batch.model import BatchState
from upscaling_app.gui.ssdi.calibration_catalog import OIL_WISE, CalibrationCatalog, card_text
from upscaling_app.gui.ssdi.scenario import gas_density_required, parse_number
from upscaling_app.gui.ssdi.sections.calibration import ModelOptionButton
from upscaling_app.gui.ssdi.sections.release_conditions import RELEASE_FIELDS, placeholder_text
from upscaling_app.gui.widgets import NumericField, SectionCard, Ui, vbox


class SharedConditionsCard(SectionCard):
    changed = Signal()

    def __init__(self, ui: Ui, catalog: CalibrationCatalog, state: BatchState) -> None:
        super().__init__(
            ui,
            tr("Shared conditions"),
            tr("Applied to every oil in the batch."),
            step=1,
        )
        self._state = state

        # Calibration
        calibration = vbox(ui.space("sm"))
        calibration.addWidget(ui.label(tr("Calibration"), "fieldLabel"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(ui.space("md") - 2)
        grid.setVerticalSpacing(ui.space("md") - 2)
        versions = catalog.modes  # Automatic first
        columns = len(versions) if len(versions) <= 3 else (2 if ui.scale >= 125 else 4)

        group = QButtonGroup(self)
        group.setExclusive(True)
        self.model_buttons: dict[str, ModelOptionButton] = {}
        for index, version in enumerate(versions):
            title, detail = card_text(version)
            if version == OIL_WISE:
                detail = tr("Each oil’s own fit")
            button = ModelOptionButton(ui, title, detail)
            button.setAccessibleName(tr("Calibration: {name}", name=catalog.name(version)))
            button.setChecked(version == state.selected_model)
            button.clicked.connect(lambda _checked=False, key=version: self._select(key))
            group.addButton(button)
            self.model_buttons[version] = button
            grid.addWidget(button, index // columns, index % columns)
        for column in range(columns):
            grid.setColumnStretch(column, 1)
        calibration.addLayout(grid)
        self.body.addLayout(calibration)

        # Release conditions
        fields = QGridLayout()
        fields.setHorizontalSpacing(ui.space("lg"))
        fields.setVerticalSpacing(ui.space("lg"))
        per_row = 4 if ui.scale < 125 else 2
        self.fields: dict[str, NumericField] = {}
        for index, (key, (label, unit, placeholder)) in enumerate(RELEASE_FIELDS.items()):
            field = NumericField(
                ui,
                tr(label),
                tr(unit),
                value=state.values.get(key, ""),
                placeholder=placeholder_text(placeholder),
            )
            field.editor.textChanged.connect(lambda text, name=key: self._on_text(name, text))
            fields.addWidget(field, index // per_row, index % per_row, Qt.AlignmentFlag.AlignTop)
            self.fields[key] = field
        for column in range(per_row):
            fields.setColumnStretch(column, 1)
        self.body.addLayout(fields)
        self._update_gas_warning()

    def _select(self, version: str) -> None:
        if version == self._state.selected_model:
            return
        self._state.selected_model = version
        self.changed.emit()

    def _on_text(self, key: str, text: str) -> None:
        self._state.values[key] = text
        self._update_gas_warning()
        self.changed.emit()

    def _update_gas_warning(self) -> None:
        values = self._state.values
        gas = parse_number(values.get("gas_density", ""))
        missing = gas_density_required(values) and (gas is None or gas <= 0)
        self.fields["gas_density"].set_warning(tr("Required because GOR > 0") if missing else None)
