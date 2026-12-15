"""Step 4 — the SSMD water jet: nozzle, flow and what follows from them."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QWidget

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.sections.release_conditions import placeholder_text
from upscaling_app.gui.ssmd import scenario as logic
from upscaling_app.gui.ssmd.state import SSMDFormState
from upscaling_app.gui.widgets import (
    NumericField,
    SectionCard,
    SegmentedChoice,
    Ui,
    hbox,
    set_style_property,
    vbox,
)
from upscaling_app.upscaling.ssmd.field_prediction import calculate_field_ssmd_hydrodynamics

# key → (label, unit, placeholder)
WATER_FIELDS = {
    "water_nozzle_diameter": ("Water-jet nozzle diameter", "mm", "100"),
    "water_ratio": ("Water-to-oil ratio", "%", "50"),
    "water_flow": ("Water flow rate", "m³/day", "6000"),
}


class DerivedTile(QFrame):
    """Name, value with unit and an optional note; amber when ``warn``."""

    def __init__(self, ui: Ui, name: str, unit: str) -> None:
        super().__init__()
        self.setObjectName("metricTile")
        layout = vbox(ui.space("xs") + 2, parent=self)
        margin = ui.space("lg")
        layout.setContentsMargins(margin, ui.space("md") + 2, margin, ui.space("md") + 2)
        self.name = ui.label(name, "metricName", wrap=True)
        layout.addWidget(self.name)
        row = hbox(ui.space("xs") + 2)
        self.value = ui.label("—", "derivedValue")
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(self.value, 0, Qt.AlignmentFlag.AlignBottom)
        self.unit = ui.label(unit, "derivedUnit")
        row.addWidget(self.unit, 0, Qt.AlignmentFlag.AlignBottom)
        row.addStretch()
        layout.addLayout(row)
        self.note = ui.label("", "tileNote", wrap=True)
        self.note.hide()
        layout.addWidget(self.note)
        layout.addStretch()

    def show_value(self, value: str, *, note: str = "", warn: bool = False) -> None:
        self.value.setText(value)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        set_style_property(self, "tone", "warning" if warn else "")
        set_style_property(self.note, "tone", "warning" if warn else "")
        set_style_property(self.name, "tone", "warning" if warn else "")


class WaterJetSection(SectionCard):
    inputs_changed = Signal()

    def __init__(self, ui: Ui, state: SSMDFormState) -> None:
        badge = ui.label(tr("New in SSMD"), "newBadge")
        super().__init__(
            ui,
            tr("Water jet"),
            tr("The SSMD water jet that hits the release. Its momentum sets the reduction factor."),
            step=4,
            trailing=badge,
        )
        self._ui = ui
        self._state = state

        choice_row = hbox(ui.space("md"))
        choice_row.addWidget(ui.label(tr("Set the water flow by"), "fieldLabel"))
        self.water_choice = SegmentedChoice(
            ui,
            tr("Set the water flow by"),
            [(key, tr(text)) for key, text in logic.WATER_INPUTS],
            state.water_input,
            self._select_input,
        )
        choice_row.addWidget(self.water_choice)
        choice_row.addStretch()
        self.body.addLayout(choice_row)

        grid = QGridLayout()
        grid.setHorizontalSpacing(ui.space("lg"))
        grid.setVerticalSpacing(ui.space("lg"))
        self.fields: dict[str, NumericField] = {}
        for key, (label, unit, placeholder) in WATER_FIELDS.items():
            field = NumericField(
                ui,
                tr(label),
                tr(unit),
                value=state.values.get(key, ""),
                placeholder=placeholder_text(placeholder),
            )
            field.editor.textChanged.connect(lambda text, name=key: self._on_text_changed(name, text))
            self.fields[key] = field
        self.flow_hint = ui.label(
            tr("Stays fixed if you change the oil flow; the ratio is recalculated."), "hint", wrap=True
        )
        flow_box = QWidget()
        flow_layout = vbox(ui.space("sm") - 2, parent=flow_box)
        flow_layout.addWidget(self.fields["water_flow"])
        flow_layout.addWidget(self.flow_hint)
        self.ratio_hint = ui.label(
            tr("Laboratory tests used {low}–{high} % of the oil flow.",
               low=f"{logic.LAB_WATER_RATIO_RANGE[0] * 100:g}",
               high=f"{logic.LAB_WATER_RATIO_RANGE[1] * 100:g}"),
            "hint",
            wrap=True,
        )
        ratio_box = QWidget()
        ratio_layout = vbox(ui.space("sm") - 2, parent=ratio_box)
        ratio_layout.addWidget(self.fields["water_ratio"])
        ratio_layout.addWidget(self.ratio_hint)
        self._flow_boxes = {logic.WATER_BY_RATIO: ratio_box, logic.WATER_BY_FLOW: flow_box}

        grid.addWidget(self.fields["water_nozzle_diameter"], 0, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(ratio_box, 0, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(flow_box, 0, 1, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.body.addLayout(grid)

        derived = vbox(ui.space("sm") + 2)
        derived.addWidget(ui.label(tr("DERIVED"), "sectionEyebrow"))
        tiles = hbox(ui.space("md"))
        self.amount_tile = DerivedTile(ui, "", "")
        self.velocity_tile = DerivedTile(ui, tr("Jet velocity"), "m/s")
        self.amplification_tile = DerivedTile(ui, tr("Momentum amplification"), tr("× oil"))
        for tile in (self.amount_tile, self.velocity_tile, self.amplification_tile):
            tiles.addWidget(tile, 1)
        derived.addLayout(tiles)
        self.derived_hint = ui.label(
            tr("Fill in the oil and release inputs to see the jet velocity and momentum."),
            "note",
            wrap=True,
        )
        derived.addWidget(self.derived_hint)
        self.body.addLayout(derived)

        self.body.addWidget(
            ui.label(tr("The jet water is taken at 1000 kg/m³, as in the laboratory model."), "note", wrap=True)
        )
        self._apply_input()

    # ----- user actions -------------------------------------------------

    def _on_text_changed(self, key: str, text: str) -> None:
        self._state.values[key] = text
        self.inputs_changed.emit()

    def _select_input(self, target: str) -> None:
        state = self._state
        if target == state.water_input:
            return
        # Keep the same water flow in the other unit when it can be computed.
        text = logic.convert_water_input(state.values, target)
        state.water_input = target
        key = "water_ratio" if target == logic.WATER_BY_RATIO else "water_flow"
        if text is not None:
            self.fields[key].editor.blockSignals(True)
            self.fields[key].editor.setText(text)
            self.fields[key].editor.blockSignals(False)
            state.values[key] = text
        self._apply_input()
        self.inputs_changed.emit()

    def _apply_input(self) -> None:
        mode = self._state.water_input
        for key, box in self._flow_boxes.items():
            box.setVisible(key == mode)
        for key, button in self.water_choice.buttons.items():
            button.setChecked(key == mode)
        if mode == logic.WATER_BY_RATIO:
            self.amount_tile.name.setText(tr("Water flow rate"))
            self.amount_tile.unit.setText(tr("m³/day"))
        else:
            self.amount_tile.name.setText(tr("Water-to-oil ratio"))
            self.amount_tile.unit.setText("%")

    # ----- display ------------------------------------------------------

    def refresh(self) -> None:
        """Recompute the derived tiles and the laboratory-range warning."""
        state = self._state
        values, mode = state.values, state.water_input
        ratio = logic.water_ratio(values, mode)
        warning = logic.ratio_warning(ratio)

        if mode == logic.WATER_BY_RATIO:
            self.fields["water_ratio"].set_warning(warning)
            self.ratio_hint.setVisible(warning is None)
            flow = logic.water_flow_day(values, mode)
            self.amount_tile.show_value("—" if flow is None else f"{flow:.5g}")
        else:
            self.fields["water_ratio"].set_warning(None)
            self.amount_tile.show_value(
                "—" if ratio is None else f"{ratio * 100:.3g}",
                note=warning or "",
                warn=warning is not None,
            )

        try:
            hydro = calculate_field_ssmd_hydrodynamics(logic.read_scenario(values, mode))
        except (ValueError, KeyError):
            hydro = None
        if hydro is None:
            self.velocity_tile.show_value("—")
            self.amplification_tile.show_value("—")
        else:
            self.velocity_tile.show_value(f"{hydro['water_velocity']:.4g}")
            self.amplification_tile.show_value(
                f"{hydro['momentum_amplification']:.4g}", note="(Mo + Mw) / Mo"
            )
        self.derived_hint.setVisible(hydro is None)

    def progress(self) -> tuple[int, int]:
        return logic.water_progress(self._state.values, self._state.water_input)
