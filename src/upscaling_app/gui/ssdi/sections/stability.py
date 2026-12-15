"""Step 4: optional droplet-stability correction (Brandvik et al., 2021).

Closed, it shows the treatment, the F95 in use and why, and the resulting
limit; "Advanced settings" opens the F95 mode, the validation evidence, the
seawater properties and how the limit is computed. Off by default.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi import stability as logic
from upscaling_app.gui.ssdi.state import SSDIFormState
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import (
    MetricTile,
    NumericField,
    SectionCard,
    SegmentedChoice,
    ToggleSwitch,
    Ui,
    clear_layout,
    hbox,
    set_style_property,
    short_source,
    vbox,
)
from upscaling_app.upscaling.distributions.f95_catalog import F95Catalog

WATER_FIELD_WIDTH = (150, 220)  # min, max (logical px): a few digits, no stretching
WATER_FIELDS = (
    ("water_density", "Water density", "kg/m³"),
    ("water_viscosity", "Water viscosity", "mPa·s"),
)


def _mm(value_m: float | None) -> str:
    return "—" if value_m is None else f"{value_m * 1e3:.3f}"


class GridTable(QFrame):
    """Bordered table built on a grid: header row, dividers, widget cells."""

    def __init__(self, ui: Ui) -> None:
        super().__init__()
        self.setObjectName("dataTable")
        self._ui = ui
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(0)
        self.grid.setVerticalSpacing(0)

    def _cell(self, widget: QWidget, row: int, column: int, right: bool) -> None:
        holder = QWidget()
        layout = hbox(0, parent=holder)
        pad = self._ui.space("md")
        layout.setContentsMargins(pad, self._ui.space("sm") + 2, pad, self._ui.space("sm") + 2)
        if right:
            layout.addStretch()
        layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        if not right:
            layout.addStretch()
        self.grid.addWidget(holder, row, column)

    def fill(self, columns: list[tuple[str, int, bool]], rows: list[list[QWidget]]) -> None:
        """columns: (title, stretch, right-aligned); rows: one widget per column."""
        clear_layout(self.grid)
        header = QFrame()
        header.setObjectName("tableHeader")
        self.grid.addWidget(header, 0, 0, 1, len(columns))
        for column, (title, stretch, right) in enumerate(columns):
            self._cell(self._ui.label(title, "tableHeaderText", wrap=True), 0, column, right)
            self.grid.setColumnStretch(column, stretch)
        for index, cells in enumerate(rows):
            grid_row = 1 + index * 2
            divider = QFrame()
            divider.setObjectName("rowDivider")
            divider.setFixedHeight(1)
            self.grid.addWidget(divider, grid_row, 0, 1, len(columns))
            for column, widget in enumerate(cells):
                self._cell(widget, grid_row + 1, column, columns[column][2])


class StabilitySection(SectionCard):
    changed = Signal()  # any setting that changes the prediction

    def __init__(
        self,
        ui: Ui,
        catalog: F95Catalog | None,
        state: SSDIFormState,
        source: str,
        *,
        step: int = 4,
        fixed_treatment: str | None = None,
        off_text: str | None = None,
    ) -> None:
        """``fixed_treatment``: shown as text instead of a choice (SSMD page)."""
        settings = state.stability
        trailing = QWidget()
        trailing_layout = hbox(ui.space("sm") + 2, parent=trailing)
        # Qt objects take no attributes before super().__init__(): keep locals.
        mode_pill = ui.label("", "modePill")
        trailing_layout.addWidget(mode_pill, 0, Qt.AlignmentFlag.AlignVCenter)
        switch = ToggleSwitch(
            ui, tr("Droplet stability correction"), checked=settings.enabled and catalog is not None
        )
        trailing_layout.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)

        super().__init__(
            ui,
            tr("Droplet stability"),
            tr("Caps D50 where rising droplets would break up again. Optional."),
            step=step,
            trailing=trailing,
        )
        self._fixed_treatment = fixed_treatment
        self._off_text = off_text or tr("Off. The D50 shown is the jet-breakup prediction.")
        self.mode_pill = mode_pill
        self.switch = switch
        self._ui = ui
        self._catalog = catalog
        self._state = state
        self._source = source
        self._oil_id: int | None = None
        self._oil_label = ""

        self.content = QWidget()
        content = vbox(ui.space("lg") + ui.space("xs"), parent=self.content)
        content.setContentsMargins(0, 0, 0, 0)
        content.addLayout(self._build_treatment())

        self.problem = ui.label("", "note", wrap=True)
        content.addWidget(self.problem)

        content.addWidget(self._build_summary())

        tiles = hbox(ui.space("md"))
        self.f95_tile = MetricTile(ui, tr("F95 · D95 / D50"))
        self.dmax_tile = MetricTile(ui, tr("Max stable diameter · mm"))
        self.limit_tile = MetricTile(ui, tr("D50 limit · mm"))
        for tile in (self.f95_tile, self.dmax_tile, self.limit_tile):
            tiles.addWidget(tile, 1)
        content.addLayout(tiles)

        footer = hbox(ui.space("sm"))
        footer.addWidget(ui.icon_label("file", 14, COLORS["text_muted"]))
        self.source_label = ui.label(short_source(source), "sourcePath")
        self.source_label.setToolTip(source)
        self.source_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(self.source_label)
        footer.addStretch()
        self.advanced_button = self._build_advanced_button()
        footer.addWidget(self.advanced_button)
        content.addLayout(footer)

        self.advanced = self._build_advanced()
        content.addWidget(self.advanced)
        self.body.addWidget(self.content)

        self.switch.toggled.connect(self._on_switch)
        if catalog is None:
            self.switch.setEnabled(False)
        self._apply_enabled()
        self._apply_advanced_state()

    # ----- construction -------------------------------------------------

    def _build_treatment(self):
        ui = self._ui
        block = vbox(ui.space("sm"))
        block.addWidget(ui.label(tr("Treatment"), "fieldLabel"))
        if self._fixed_treatment is not None:
            block.addWidget(ui.label(self._fixed_treatment, "description", wrap=True))
            # Same attributes as the choice below, never shown.
            self.treatment_buttons = {}
            self.treatment_icon = QLabel()
            self.treatment_hint = ui.label("", "hint", wrap=True)
            self.treatment_hint_box = QWidget()
            self.treatment_hint_box.hide()
            return block
        row = hbox(ui.space("md"))
        frame = SegmentedChoice(
            ui,
            tr("Treatment"),
            [(key, tr(text)) for key, text in logic.TREATMENTS],
            self._state.stability.treatment,
            self._select_treatment,
        )
        self.treatment_buttons = frame.buttons
        row.addWidget(frame, 0, Qt.AlignmentFlag.AlignLeft)
        hint = hbox(ui.space("xs") + 2)
        self.treatment_icon = QLabel()
        hint.addWidget(self.treatment_icon)
        self.treatment_hint = ui.label("", "hint", wrap=True)
        hint.addWidget(self.treatment_hint, 1)
        self.treatment_hint_box = QWidget()
        self.treatment_hint_box.setLayout(hint)
        row.addWidget(self.treatment_hint_box, 1)
        block.addLayout(row)
        return block

    def _build_summary(self) -> QFrame:
        ui = self._ui
        box = QFrame()
        box.setObjectName("summaryBox")
        row = hbox(ui.space("md"), parent=box)
        row.setContentsMargins(ui.space("lg"), ui.space("md") + 2, ui.space("lg"), ui.space("md") + 2)
        check = QLabel()
        check.setObjectName("summaryCheck")
        side = ui.px(22)
        check.setFixedSize(side, side)
        check.setAlignment(Qt.AlignmentFlag.AlignCenter)
        check.setPixmap(icons.pixmap("check", ui.px(12), "#FFFFFF", 3.0))
        row.addWidget(check, 0, Qt.AlignmentFlag.AlignTop)
        text = vbox(ui.space("xs"))
        self.summary_title = ui.label("", "summaryTitle")
        self.summary_text = ui.label("", "summaryText", wrap=True)
        text.addWidget(self.summary_title)
        text.addWidget(self.summary_text)
        row.addLayout(text, 1)
        self.summary = box
        return box

    def _build_advanced_button(self) -> QPushButton:
        ui = self._ui
        button = QPushButton()
        button.setObjectName("advancedToggle")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setAccessibleName(tr("Advanced settings"))
        row = hbox(ui.space("sm"), parent=button)
        row.setContentsMargins(ui.space("md"), 0, ui.space("md"), 0)
        self._gear = QLabel()
        self._advanced_text = ui.label(tr("Advanced settings"), "advancedText")
        self._chevron = QLabel()
        for child in (self._gear, self._advanced_text, self._chevron):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            row.addWidget(child)
        button.setMinimumHeight(ui.px(40))
        button.setMinimumWidth(row.sizeHint().width() + ui.px(24))
        button.clicked.connect(self._toggle_advanced)
        return button

    def _build_advanced(self) -> QWidget:
        ui = self._ui
        settings = self._state.stability
        panel = QWidget()
        layout = vbox(ui.space("lg") + ui.space("xs"), parent=panel)
        layout.setContentsMargins(0, 0, 0, 0)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        # F95 mode
        mode_block = vbox(ui.space("sm"))
        mode_block.addWidget(ui.label(tr("F95 calibration"), "fieldLabel"))
        mode_row = hbox(0)
        self.modes = SegmentedChoice(
            ui,
            tr("F95 calibration"),
            [(mode, logic.mode_name(mode)) for mode in logic.F95_MODES],
            settings.f95_mode,
            self._select_mode,
        )
        self.mode_buttons = self.modes.buttons
        mode_row.addWidget(self.modes)
        mode_row.addStretch()
        mode_block.addLayout(mode_row)
        self.availability_note = ui.label("", "note", wrap=True)
        mode_block.addWidget(self.availability_note)
        layout.addLayout(mode_block)

        # Evidence
        evidence = vbox(ui.space("md"))
        heading = vbox(ui.space("xs"))
        self.evidence_title = ui.label("", "evidenceTitle", wrap=True)
        self.evidence_subtitle = ui.label("", "cardSubtitle", wrap=True)
        heading.addWidget(self.evidence_title)
        heading.addWidget(self.evidence_subtitle)
        evidence.addLayout(heading)
        self.evidence_table = GridTable(ui)
        evidence.addWidget(self.evidence_table)
        self.evidence_note = ui.label("", "note", wrap=True)
        evidence.addWidget(self.evidence_note)
        layout.addLayout(evidence)

        # Seawater
        water = vbox(ui.space("md"))
        water_heading = vbox(ui.space("xs"))
        water_heading.addWidget(ui.label(tr("Seawater at the release depth"), "evidenceTitle", wrap=True))
        water_heading.addWidget(
            ui.label(
                tr("Used only for the stability limit; the jet prediction is unchanged."),
                "cardSubtitle",
                wrap=True,
            )
        )
        water.addLayout(water_heading)
        fields = hbox(ui.space("lg"))
        self.water_fields: dict[str, NumericField] = {}
        low, high = WATER_FIELD_WIDTH
        for key, label, unit in WATER_FIELDS:
            field = NumericField(ui, tr(label), unit, value=settings.water.get(key, ""))
            field.setMinimumWidth(ui.px(low))
            field.setMaximumWidth(ui.px(high))
            field.editor.textChanged.connect(lambda text, name=key: self._on_water(name, text))
            fields.addWidget(field, 0, Qt.AlignmentFlag.AlignTop)
            self.water_fields[key] = field
        fields.addStretch()
        water.addLayout(fields)
        layout.addLayout(water)

        # How the limit is computed
        diag = vbox(ui.space("md"))
        diag.addWidget(ui.label(tr("How the limit is computed"), "evidenceTitle", wrap=True))
        self.diag_table = GridTable(ui)
        diag.addWidget(self.diag_table)
        diag.addWidget(
            ui.label(
                tr(
                    "dmax follows Brandvik et al. (2021): 1.8 × dP with dispersant, 3.3 × dP "
                    "untreated. F95 comes from 180 measured distributions; its selection is "
                    "retrospective on laboratory data and not validated at field scale."
                ),
                "helperText",
                wrap=True,
            )
        )
        layout.addLayout(diag)
        return panel

    # ----- layout -------------------------------------------------------

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Modes on one row when they fit the card, otherwise two rows.
        self.modes.fit(self.content.width())

    # ----- user actions -------------------------------------------------

    def _on_switch(self, checked: bool) -> None:
        self._state.stability.enabled = checked
        self._apply_enabled()
        self.changed.emit()

    def _select_treatment(self, treatment: str) -> None:
        if treatment == self._state.stability.treatment:
            return
        self._state.stability.treatment = treatment
        self.changed.emit()

    def _select_mode(self, mode: str) -> None:
        settings = self._state.stability
        if mode == settings.f95_mode or not logic.mode_available(self._catalog, mode, self._oil_id):
            self.mode_buttons[settings.f95_mode].setChecked(True)
            return
        settings.f95_mode = mode
        self.changed.emit()

    def _on_water(self, key: str, text: str) -> None:
        self._state.stability.water[key] = text
        self.changed.emit()

    def _toggle_advanced(self) -> None:
        self._state.stability.advanced = not self._state.stability.advanced
        self._apply_advanced_state()

    # ----- display ------------------------------------------------------

    def _apply_enabled(self) -> None:
        enabled = self._state.stability.enabled and self._catalog is not None
        self.content.setVisible(enabled)
        self.mode_pill.setVisible(enabled)
        if self._catalog is None:
            text = tr("Not available: the F95 catalogue is not loaded.") + " " + tr(logic.REGENERATE_HINT)
        elif enabled:
            text = tr("Caps D50 where rising droplets would break up again. Optional.")
        else:
            text = self._off_text
        self.subtitle_label.setText(text)

    def _apply_advanced_state(self) -> None:
        ui = self._ui
        open_ = self._state.stability.advanced
        self.advanced.setVisible(open_)
        set_style_property(self.advanced_button, "open", open_)
        set_style_property(self._advanced_text, "open", open_)
        color = COLORS["accent"] if open_ else COLORS["text_secondary"]
        self._gear.setPixmap(icons.pixmap("gear", ui.px(16), color))
        self._chevron.setPixmap(
            icons.pixmap("chevron_down" if open_ else "chevron_right", ui.px(16), color, 2.0)
        )
        self.advanced_button.setAccessibleDescription(tr("Expanded") if open_ else tr("Collapsed"))

    def refresh(self, oil_id: int | None, oil_label: str, ift_name: str = "", prediction=None) -> None:
        """Update every number and text from the state, oil and last prediction."""
        self._oil_id = oil_id
        self._oil_label = oil_label
        state = self._state
        settings = state.stability
        catalog = self._catalog
        ui = self._ui
        if catalog is None:
            return

        # A manual Oil-Mechanism-wise choice falls back to Automatic for custom oils.
        if not logic.mode_available(catalog, settings.f95_mode, oil_id):
            settings.f95_mode = logic.F95_AUTO
        for mode, button in self.mode_buttons.items():
            available = logic.mode_available(catalog, mode, oil_id)
            button.setEnabled(available)
            button.setChecked(mode == settings.f95_mode)
            button.setToolTip("" if available else tr("Oil-Mechanism-wise F95 needs a registered oil."))
        self.availability_note.setText(
            tr("Custom oils have no oil-specific F95; Oil-Mechanism-wise is unavailable.")
        )
        self.availability_note.setVisible(not logic.mode_available(catalog, logic.OIL_MECHANISM, oil_id))
        for key, button in self.treatment_buttons.items():
            button.setChecked(key == settings.treatment)

        automatic = settings.f95_mode == logic.F95_AUTO
        self.mode_pill.setText(tr("Automatic") if automatic else tr("Manual"))
        set_style_property(self.mode_pill, "mode", "auto" if automatic else "manual")

        hint = (
            None
            if self._fixed_treatment is not None
            else logic.ift_reference_hint(settings, state.ift_was_applied, state.ift_treatment, ift_name)
        )
        self.treatment_hint_box.setVisible(hint is not None)
        if hint is not None:
            text, matches = hint
            self.treatment_hint.setText(text)
            set_style_property(self.treatment_hint, "tone", "" if matches else "warning")
            color = COLORS["text_muted"] if matches else COLORS["warning"]
            self.treatment_icon.setPixmap(
                icons.pixmap("check" if matches else "alert", ui.px(14), color, 2.0)
            )

        preview = logic.preview(catalog, settings, oil_id, state.values)
        self.problem.setText(preview.problem)
        self.problem.setVisible(bool(preview.problem))
        choice = preview.choice
        self.f95_tile.value.setText(f"{choice.f95:.4f}" if choice else "—")
        physical = preview.physical
        self.dmax_tile.value.setText(_mm(physical.maximum_stable_diameter if physical else None))
        self.limit_tile.value.setText(_mm(preview.d50_limit_m))

        self.summary.setVisible(choice is not None)
        if choice is None:
            self.evidence_title.setText(tr("F95 choice"))
            self.evidence_subtitle.hide()
            self.evidence_table.hide()
            self.evidence_note.hide()
        else:
            explanation = logic.explain(catalog, choice, settings, oil_id, oil_label)
            self.summary_title.setText(explanation.title)
            self.summary_text.setText(explanation.text)
            self._show_evidence(explanation)
        self._show_diagnostics(physical, choice, prediction)

    def _show_evidence(self, explanation: logic.F95Explanation) -> None:
        ui = self._ui
        has_rows = bool(explanation.rows)
        self.evidence_title.setText(explanation.evidence_title or tr("F95 choice"))
        self.evidence_subtitle.setText(explanation.evidence_subtitle)
        self.evidence_subtitle.setVisible(has_rows)
        self.evidence_table.setVisible(has_rows)
        self.evidence_note.setText(explanation.note)
        self.evidence_note.setVisible(bool(explanation.note))
        if not has_rows:
            return
        columns = [
            (tr("Test"), 32, False),
            (explanation.baseline, 13, True),
            (explanation.candidate, 15, True),
            (tr("Needs"), 20, False),
            (tr("Result"), 20, False),
        ]
        rows = []
        for row in explanation.rows:
            name = QWidget()
            name_layout = vbox(1, parent=name)
            name_layout.addWidget(ui.label(row.test, "cellTitle", wrap=True))
            name_layout.addWidget(ui.label(row.subtitle, "cellSub", wrap=True))
            result = QWidget()
            result_layout = hbox(ui.space("xs") + 2, parent=result)
            icon = QLabel()
            icon.setObjectName("resultIcon")
            icon.setProperty("passed", row.passed)
            side = ui.px(18)
            icon.setFixedSize(side, side)
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setPixmap(icons.pixmap("check" if row.passed else "close", ui.px(11), "#FFFFFF", 3.0))
            icon.setAccessibleName(tr("Passed") if row.passed else tr("Not met"))
            result_layout.addWidget(icon)
            label = ui.label(row.result, "resultText")
            label.setProperty("passed", row.passed)
            result_layout.addWidget(label)
            rows.append(
                [
                    name,
                    ui.label(row.baseline_value, "cellValue"),
                    ui.label(row.candidate_value, "cellValue"),
                    ui.label(row.needs, "cellSub", wrap=True),
                    result,
                ]
            )
        self.evidence_table.fill(columns, rows)

    def _show_diagnostics(self, physical, choice, prediction) -> None:
        ui = self._ui
        factor = "1.8" if self._state.stability.treatment == "ssdi" else "3.3"
        stability = getattr(prediction, "stability", None) if prediction is not None else None
        d95 = ratio = "—"
        if stability is not None:
            d95 = f"{stability.correction.d95_predicted * 1e3:.3f} mm"
            ratio = f"{stability.correction.stability_ratio:.2f}"
        values = [
            (tr("Peak diameter"), "dP = 3σ / (ρw·UP²)", _mm(physical.peak_diameter if physical else None)),
            (tr("Max stable diameter"), f"dmax = {factor} × dP", _mm(physical.maximum_stable_diameter if physical else None)),
            (tr("D95 of the jet prediction"), "F95 × D50", d95),
            (tr("Stability ratio"), "D95 / dmax", ratio),
        ]
        rows = []
        for index, (name, formula, value) in enumerate(values):
            if index < 2 and value != "—":
                value = f"{value} mm"
            value_label = ui.label(value, "cellValue")
            if index == 3 and stability is not None:
                set_style_property(
                    value_label, "tone", "warning" if stability.correction.correction_applied else ""
                )
            rows.append([ui.label(name, "cellTitle", wrap=True), ui.label(formula, "cellSub"), value_label])
        if stability is None:
            rows[2][2].setToolTip(tr("Run the prediction to see these values."))
        self.diag_table.fill(
            [(tr("Quantity"), 45, False), (tr("Formula"), 30, False), (tr("Value"), 25, True)], rows
        )
