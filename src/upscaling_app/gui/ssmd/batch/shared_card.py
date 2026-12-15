"""Step 1 of the SSMD batch: calibrations, release and water jet for every oil."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QWidget

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.scenario import gas_density_required, parse_number
from upscaling_app.gui.ssdi.sections.release_conditions import RELEASE_FIELDS, placeholder_text
from upscaling_app.gui.ssmd import scenario as logic
from upscaling_app.gui.ssmd.batch.model import SSMDBatchState
from upscaling_app.gui.ssmd.sections.calibration import selection_summary
from upscaling_app.gui.ssmd.sections.water_jet import WATER_FIELDS
from upscaling_app.gui.widgets import (
    NumericField,
    SectionCard,
    SegmentedChoice,
    Ui,
    hbox,
    set_style_property,
    vbox,
)


class SSMDSharedCard(SectionCard):
    changed = Signal()

    def __init__(self, ui: Ui, state: SSMDBatchState, ssmd_catalog=None) -> None:
        super().__init__(ui, tr("Shared conditions"), tr("Applied to every oil in the batch."), step=1)
        self._ui = ui
        self._state = state

        # Calibrations: read-only, resolved per oil when the batch runs.
        calibration = vbox(ui.space("sm"))
        calibration.addWidget(ui.label(tr("Calibration"), "fieldLabel"))
        chain = QFrame()
        chain.setObjectName("chainBox")
        rows = vbox(0, parent=chain)
        _total, chosen, _worse = selection_summary(ssmd_catalog)
        for index, (name, value, accent) in enumerate(
            (
                (tr("Untreated jet · SSDI A/B"), tr("Automatic per oil"), False),
                (
                    tr("Water jet · reduction factor dR"),
                    tr("Automatic per oil") if chosen else tr("Global C·D · every oil"),
                    True,
                ),
            )
        ):
            if index:
                divider = QFrame()
                divider.setObjectName("rowDivider")
                divider.setFixedHeight(1)
                rows.addWidget(divider)
            row_widget = QWidget()
            row = hbox(ui.space("md"), parent=row_widget)
            pad = ui.space("md") + 2
            row.setContentsMargins(pad, ui.space("sm") + 2, pad, ui.space("sm") + 2)
            row.addWidget(ui.label(name, "noteText", wrap=True), 1)
            value_label = ui.label(value, "chainValue")
            set_style_property(value_label, "accent", accent)
            row.addWidget(value_label, 0, Qt.AlignmentFlag.AlignVCenter)
            rows.addWidget(row_widget)
        calibration.addWidget(chain)
        self.body.addLayout(calibration)

        # Release conditions
        fields = QGridLayout()
        fields.setHorizontalSpacing(ui.space("lg"))
        fields.setVerticalSpacing(ui.space("lg"))
        per_row = 4 if ui.scale < 125 else 2
        self.fields: dict[str, NumericField] = {}
        for index, (key, (label, unit, placeholder)) in enumerate(RELEASE_FIELDS.items()):
            field = self._field(key, label, unit, placeholder)
            fields.addWidget(field, index // per_row, index % per_row, Qt.AlignmentFlag.AlignTop)
        for column in range(per_row):
            fields.setColumnStretch(column, 1)
        self.body.addLayout(fields)

        # Water jet
        water = vbox(ui.space("md"))
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        water.addWidget(divider)
        heading = hbox(ui.space("md"))
        heading.addWidget(ui.label(tr("Water jet"), "fieldLabel"))
        heading.addStretch()
        self.water_choice = SegmentedChoice(
            ui,
            tr("Set the water flow by"),
            [(key, tr(text)) for key, text in logic.WATER_INPUTS],
            state.water_input,
            self._select_input,
        )
        heading.addWidget(self.water_choice)
        water.addLayout(heading)

        grid = QGridLayout()
        grid.setHorizontalSpacing(ui.space("lg"))
        grid.setVerticalSpacing(ui.space("lg"))
        for key, (label, unit, placeholder) in WATER_FIELDS.items():
            self._field(key, label, unit, placeholder)
        grid.addWidget(self.fields["water_nozzle_diameter"], 0, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.fields["water_ratio"], 0, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.fields["water_flow"], 0, 1, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        water.addLayout(grid)
        self.water_hint = ui.label("", "hint", wrap=True)
        water.addWidget(self.water_hint)
        self.body.addLayout(water)

        self._apply_input()
        self._update_warnings()

    def _field(self, key: str, label: str, unit: str, placeholder: str) -> NumericField:
        field = NumericField(
            self._ui,
            tr(label),
            tr(unit),
            value=self._state.values.get(key, ""),
            placeholder=placeholder_text(placeholder),
        )
        field.editor.textChanged.connect(lambda text, name=key: self._on_text(name, text))
        self.fields[key] = field
        return field

    # ----- user actions -------------------------------------------------

    def _on_text(self, key: str, text: str) -> None:
        self._state.values[key] = text
        self._update_warnings()
        self.changed.emit()

    def _select_input(self, target: str) -> None:
        state = self._state
        if target == state.water_input:
            return
        text = logic.convert_water_input(state.values, target)
        state.water_input = target
        key = "water_ratio" if target == logic.WATER_BY_RATIO else "water_flow"
        if text is not None:
            editor = self.fields[key].editor
            editor.blockSignals(True)
            editor.setText(text)
            editor.blockSignals(False)
            state.values[key] = text
        self._apply_input()
        self._update_warnings()
        self.changed.emit()

    # ----- display ------------------------------------------------------

    def _apply_input(self) -> None:
        mode = self._state.water_input
        self.fields["water_ratio"].setVisible(mode == logic.WATER_BY_RATIO)
        self.fields["water_flow"].setVisible(mode == logic.WATER_BY_FLOW)
        for key, button in self.water_choice.buttons.items():
            button.setChecked(key == mode)

    def _update_warnings(self) -> None:
        values = self._state.values
        gas = parse_number(values.get("gas_density", ""))
        missing = gas_density_required(values) and (gas is None or gas <= 0)
        self.fields["gas_density"].set_warning(tr("Required because GOR > 0") if missing else None)

        mode = self._state.water_input
        ratio = logic.water_ratio(values, mode)
        warning = logic.ratio_warning(ratio)
        target = "water_ratio" if mode == logic.WATER_BY_RATIO else "water_flow"
        other = "water_flow" if target == "water_ratio" else "water_ratio"
        self.fields[other].set_warning(None)
        if mode == logic.WATER_BY_FLOW and warning is not None:
            warning = tr("Water-to-oil ratio {value} %.", value=f"{ratio * 100:.3g}") + " " + warning
        self.fields[target].set_warning(warning)
        low, high = logic.LAB_WATER_RATIO_RANGE
        if mode == logic.WATER_BY_RATIO:
            hint = tr("Laboratory tests used {low}–{high} % of the oil flow.",
                      low=f"{low * 100:g}", high=f"{high * 100:g}")
        else:
            flow = logic.water_flow_day(values, mode)
            hint = (
                tr("Water-to-oil ratio {value} %.", value=f"{ratio * 100:.3g}")
                if ratio is not None and flow is not None
                else ""
            )
        self.water_hint.setText(hint)
        self.water_hint.setVisible(bool(hint) and warning is None)
