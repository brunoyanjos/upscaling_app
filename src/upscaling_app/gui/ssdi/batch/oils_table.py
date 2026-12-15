"""Step 2 of the batch page: editable oils table with results per row."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QWidget,
)

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.batch.model import (
    ROW_FIELDS,
    BatchRow,
    BatchState,
    RowOutcome,
    custom_row,
    nozzle_extrapolated,
    registered_row,
    row_f95,
    row_problem,
)
from upscaling_app.gui.ssdi.stability import TREATMENTS, model_short
from upscaling_app.gui.ssdi.calibration_catalog import CalibrationCatalog, card_text
from upscaling_app.gui.ssdi.oil_catalog import OilCatalog
from upscaling_app.gui.ssdi.scenario import LAB_NOZZLE_RANGE_MM, parse_number
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import (
    SectionCard,
    Ui,
    UnitLineEdit,
    attach_number_validator,
    clear_layout,
    hbox,
    set_style_property,
    vbox,
)

# (key, header, stretch, right-aligned)
COLUMNS = (
    ("oil", "Oil", 20, False),
    ("density", "Density · kg/m³", 12, False),
    ("viscosity", "Viscosity · mPa·s", 12, False),
    ("ift", "IFT · mN/m", 12, False),
    ("d50", "D50 · mm", 10, True),
    ("ratio", "D50 / D", 10, True),
    ("status", "Status", 18, False),
    ("remove", "", 0, False),
)
# With the droplet-stability correction on: treatment and F95 instead of D50 / D.
STABILITY_COLUMNS = (
    ("oil", "Oil", 16, False),
    ("treatment", "Treatment", 13, False),
    ("density", "Density · kg/m³", 10, False),
    ("viscosity", "Viscosity · mPa·s", 10, False),
    ("ift", "IFT · mN/m", 10, False),
    ("d50", "D50 · mm", 11, True),
    ("f95", "F95", 10, False),
    ("status", "Status", 16, False),
    ("remove", "", 0, False),
)


class _RowWidgets:
    """Widgets of one table row, kept so edits update in place (no rebuild)."""

    def __init__(self) -> None:
        self.inputs: dict[str, UnitLineEdit] = {}
        self.d50: QLabel | None = None
        self.d50_sub: QLabel | None = None
        self.ratio: QLabel | None = None
        self.f95: QLabel | None = None
        self.f95_sub: QLabel | None = None
        self.treatment: QComboBox | None = None
        self.status: QLabel | None = None
        self.sub: QLabel | None = None
        self.kind = ""


class OilsTableCard(SectionCard):
    changed = Signal()  # any edit, add or remove

    def __init__(
        self,
        ui: Ui,
        oils: OilCatalog,
        calibrations: CalibrationCatalog,
        state: BatchState,
        f95=None,
    ) -> None:
        trailing = QWidget()
        buttons = hbox(ui.space("md") - 2, parent=trailing)
        self.add_registered = self._toolbar_button(ui, tr("Add registered oil"))
        self.add_custom = self._toolbar_button(ui, tr("Add custom oil"))
        buttons.addWidget(self.add_registered)
        buttons.addWidget(self.add_custom)

        super().__init__(
            ui,
            tr("Oils and results"),
            tr("Edit properties in the table. D50 is calculated at the shared nozzle diameter."),
            step=3,
            trailing=trailing,
        )
        self._ui = ui
        self._oils = oils
        self._f95 = f95
        self._columns = COLUMNS
        self._calibrations = calibrations
        self._state = state
        self._widgets: dict[int, _RowWidgets] = {}

        self.menu = QMenu(self)
        self.add_registered.setMenu(self.menu)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.add_custom.clicked.connect(self._add_custom)

        self.table = QFrame()
        self.table.setObjectName("dataTable")
        self.grid = QGridLayout(self.table)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(0)
        self.grid.setVerticalSpacing(0)
        self.body.addWidget(self.table)

        self.empty = ui.label(
            tr("No oils yet. Add a registered oil or a custom one to start."), "hint", wrap=True
        )
        self.body.addWidget(self.empty)

        self.callout = self._build_callout()
        self.body.addWidget(self.callout)

        self.rebuild()

    # ----- construction -------------------------------------------------

    @staticmethod
    def _toolbar_button(ui: Ui, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("secondaryButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(ui.px(40))
        button.setIcon(icons.icon("plus", ui.px(16), COLORS["text_secondary"], 2.0))
        button.setIconSize(QSize(ui.px(16), ui.px(16)))
        return button

    def _build_callout(self) -> QFrame:
        ui = self._ui
        callout = QFrame()
        callout.setObjectName("callout")
        callout.setProperty("tone", "warning")
        row = hbox(ui.space("md") - 2, parent=callout)
        pad = ui.space("md")
        row.setContentsMargins(pad + 2, pad, pad + 2, pad)
        row.addWidget(ui.icon_label("alert", 16, COLORS["warning"], 2.0), 0, Qt.AlignmentFlag.AlignTop)
        self.callout_text = ui.label("", "calloutText", wrap=True)
        self.callout_text.setTextFormat(Qt.TextFormat.RichText)
        row.addWidget(self.callout_text, 1)
        callout.hide()
        return callout

    def _cell(
        self, widget: QWidget, row: int, column: int, *, right: bool = False, expand: bool = False
    ) -> None:
        holder = QWidget()
        layout = hbox(0, parent=holder)
        # Nine columns with the stability correction: tighter cells.
        pad = self._ui.space("sm") if self._columns is STABILITY_COLUMNS else self._ui.space("md")
        layout.setContentsMargins(pad, self._ui.space("sm"), pad, self._ui.space("sm"))
        if right:
            layout.addStretch()
        if expand:
            layout.addWidget(widget, 1)
        else:
            layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        if not right and not expand:
            layout.addStretch()
        self.grid.addWidget(holder, row, column)

    def rebuild(self) -> None:
        """Rebuild the whole table (after adding or removing a row)."""
        ui = self._ui
        clear_layout(self.grid)
        self._widgets.clear()

        self._columns = STABILITY_COLUMNS if self._stability_on() else COLUMNS
        rows = self._state.rows
        self.table.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        if not rows:
            self.refresh()
            return

        header_bg = QFrame()
        header_bg.setObjectName("tableHeader")
        self.grid.addWidget(header_bg, 0, 0, 1, len(self._columns))
        for column in range(self.grid.columnCount()):
            self.grid.setColumnStretch(column, 0)
        for column, (_key, title, stretch, right) in enumerate(self._columns):
            label = ui.label(tr(title) if title else "", "tableHeaderText", wrap=True)
            self._cell(label, 0, column, right=right)
            self.grid.setColumnStretch(column, stretch)

        for index, row in enumerate(rows):
            grid_row = 1 + index * 2
            divider = QFrame()
            divider.setObjectName("rowDivider")
            divider.setFixedHeight(1)
            self.grid.addWidget(divider, grid_row, 0, 1, len(self._columns))
            self._build_row(row, grid_row + 1)

        self.refresh()

    def _build_row(self, row: BatchRow, grid_row: int) -> None:
        ui = self._ui
        widgets = _RowWidgets()

        # Oil name
        name_box = QWidget()
        name_layout = vbox(1, parent=name_box)
        if row.registered:
            name = ui.label(row.name, "cellTitle", wrap=True)
            sub = tr("Registered")
        else:
            name = QLineEdit(row.name)
            name.setObjectName("fieldInput")
            name.setProperty("mono", False)
            name.setMinimumHeight(ui.px(34))
            name.setMinimumWidth(ui.px(104))
            name.setProperty("compact", True)
            name.setAccessibleName(tr("Oil name"))
            name.textChanged.connect(lambda text, r=row: setattr(r, "name", text))
            sub = tr("Custom")
        name_layout.addWidget(name)
        widgets.kind = sub
        widgets.sub = ui.label(sub, "cellSub", wrap=True)
        name_layout.addWidget(widgets.sub)
        self._cell(name_box, grid_row, 0, expand=True)

        position = {key: index for index, (key, *_rest) in enumerate(self._columns)}

        # Treatment (droplet stability only)
        if "treatment" in position:
            combo = QComboBox()
            combo.setObjectName("fieldSelect")
            combo.setMinimumHeight(ui.px(36))
            combo.setAccessibleName(tr("{name} treatment", name=row.name))
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10)
            for key, text in TREATMENTS:
                # Short label in the table; the card explains the treatment.
                combo.addItem(tr("Dispersant") if key == "ssdi" else tr(text), key)
            combo.setCurrentIndex(max(0, combo.findData(row.treatment)))
            combo.currentIndexChanged.connect(
                lambda _index, r=row, c=combo: self._on_treatment(r, c.currentData())
            )
            widgets.treatment = combo
            self._cell(combo, grid_row, position["treatment"], expand=True)

        # Properties
        headers = {key: title for key, title, *_rest in self._columns}
        for field in ROW_FIELDS:
            editor = UnitLineEdit(ui)
            editor.setMinimumHeight(ui.px(36))
            editor.setMinimumWidth(ui.px(58))
            editor.setProperty("compact", True)
            editor.setText(getattr(row, field))
            editor.setAccessibleName(f"{row.name} · {tr(headers[field])}")
            attach_number_validator(editor)
            editor.textChanged.connect(lambda text, r=row, f=field: self._on_edit(r, f, text))
            widgets.inputs[field] = editor
            self._cell(editor, grid_row, position[field], expand=True)

        d50_box = QWidget()
        d50_layout = vbox(1, parent=d50_box)
        widgets.d50 = ui.label("—", "cellValue")
        widgets.d50.setAlignment(Qt.AlignmentFlag.AlignRight)
        widgets.d50_sub = ui.label("", "cellSub")
        widgets.d50_sub.setAlignment(Qt.AlignmentFlag.AlignRight)
        widgets.d50_sub.hide()
        d50_layout.addWidget(widgets.d50)
        d50_layout.addWidget(widgets.d50_sub)
        self._cell(d50_box, grid_row, position["d50"], right=True)

        if "ratio" in position:
            widgets.ratio = ui.label("—", "cellValue")
            self._cell(widgets.ratio, grid_row, position["ratio"], right=True)
        if "f95" in position:
            f95_box = QWidget()
            f95_layout = vbox(1, parent=f95_box)
            widgets.f95 = ui.label("—", "cellValue")
            widgets.f95_sub = ui.label("", "cellSub", wrap=True)
            f95_layout.addWidget(widgets.f95)
            f95_layout.addWidget(widgets.f95_sub)
            self._cell(f95_box, grid_row, position["f95"])

        widgets.status = ui.label("", "statusChip")
        self._cell(widgets.status, grid_row, position["status"])

        remove = QPushButton()
        remove.setObjectName("iconButton")
        remove.setCursor(Qt.CursorShape.PointingHandCursor)
        remove.setAccessibleName(tr("Remove {name}", name=row.name))
        remove.setToolTip(tr("Remove from batch"))
        remove.setIcon(icons.icon("close", ui.px(16), COLORS["text_soft"], 2.0))
        remove.setIconSize(QSize(ui.px(16), ui.px(16)))
        side = ui.px(32)
        remove.setFixedSize(side, side)
        remove.clicked.connect(lambda _checked=False, r=row: self._remove(r))
        self._cell(remove, grid_row, position["remove"], right=True)

        self._widgets[row.key] = widgets

    # ----- editing ------------------------------------------------------

    def _fill_menu(self) -> None:
        self.menu.clear()
        used = {row.oil_id for row in self._state.rows if row.registered}
        available = [(oil_id, label) for oil_id, label in self._oils.options if oil_id is not None and oil_id not in used]
        if not available:
            action = self.menu.addAction(tr("All registered oils are in the batch"))
            action.setEnabled(False)
            return
        for oil_id, label in available:
            action = self.menu.addAction(label)
            action.triggered.connect(lambda _checked=False, value=oil_id: self._add_registered(value))

    def _add_registered(self, oil_id: int) -> None:
        self._state.rows.append(registered_row(self._oils, oil_id))
        self._after_structure_change()

    def _add_custom(self) -> None:
        self._state.rows.append(custom_row(self._state))
        self._after_structure_change()
        # Put the cursor in the new row's name.
        last = self.grid.itemAtPosition(len(self._state.rows) * 2, 0)
        if last is not None:
            editor = last.widget().findChild(QLineEdit)
            if editor is not None:
                editor.setFocus(Qt.FocusReason.OtherFocusReason)
                editor.selectAll()

    def _remove(self, row: BatchRow) -> None:
        self._state.rows = [r for r in self._state.rows if r.key != row.key]
        self._after_structure_change()

    def _after_structure_change(self) -> None:
        self._state.outcomes = {}
        self.rebuild()
        self.changed.emit()

    def _stability_on(self) -> bool:
        return self._state.stability.enabled and self._f95 is not None

    def _on_treatment(self, row: BatchRow, treatment: str) -> None:
        if treatment == row.treatment:
            return
        row.treatment = treatment
        self._state.outcomes = {}
        self.changed.emit()

    def _on_edit(self, row: BatchRow, field: str, text: str) -> None:
        setattr(row, field, text)
        self._state.outcomes = {}
        self.changed.emit()

    # ----- refresh ------------------------------------------------------

    def refresh(self) -> None:
        """Update warnings, results and status chips from the state."""
        state = self._state
        any_ok = False
        for row in state.rows:
            widgets = self._widgets.get(row.key)
            if widgets is None:
                continue
            for field, editor in widgets.inputs.items():
                value = parse_number(getattr(row, field))
                set_style_property(editor, "state", "" if value and value > 0 else "warning")

            # Calibration this row uses (resolved per oil in Automatic mode).
            version = self._calibrations.resolve(state.selected_model, row.oil_id)
            widgets.sub.setText(f"{widgets.kind} · {card_text(version)[0]}")

            outcome = state.outcomes.get(row.key)
            self._show_outcome(row, widgets, outcome)
            any_ok = any_ok or (outcome is not None and outcome.status == "ok")

        extrapolated = any_ok and nozzle_extrapolated(state)
        if extrapolated:
            low, high = LAB_NOZZLE_RANGE_MM
            self.callout_text.setText(
                "<b style='color:%s'>%s</b> %s"
                % (
                    COLORS["warning"],
                    tr("Extrapolated:"),
                    tr(
                        "{diameter} mm is outside the {low}–{high} mm laboratory nozzle range "
                        "for every oil in this batch.",
                        diameter=state.values.get("nozzle_diameter", "").strip(),
                        low=f"{low:g}",
                        high=f"{high:g}",
                    ),
                )
            )
        self.callout.setVisible(extrapolated)

    def _show_outcome(self, row: BatchRow, widgets: _RowWidgets, outcome: RowOutcome | None) -> None:
        if widgets.f95 is not None:
            choice = row_f95(self._state, row, self._f95)
            widgets.f95.setText(f"{choice.f95:.2f}" if choice else "—")
            widgets.f95_sub.setText(model_short(choice.model) if choice else "")
            set_style_property(widgets.f95, "muted", choice is None)

        if outcome is not None and outcome.status == "ok":
            result = outcome.result
            final = outcome.d50_final_m
            widgets.d50.setText(f"{final * 1e3:.4f}")
            set_style_property(widgets.d50, "muted", False)
            if widgets.ratio is not None:
                widgets.ratio.setText(f"{final / outcome.scenario['nozzle_diameter']:.5g}")
                set_style_property(widgets.ratio, "muted", False)
            correction = outcome.stability.correction if outcome.stability is not None else None
            if correction is not None:
                if correction.correction_applied:
                    sub = tr("jet {value}", value=f"{result['d50_m'] * 1e3:.4f}")
                else:
                    sub = tr("limit {value}", value=f"{correction.d50_limit * 1e3:.4f}")
                widgets.d50_sub.setText(sub)
                widgets.d50_sub.show()
            else:
                widgets.d50_sub.hide()

            if correction is not None and correction.correction_applied:
                self._chip(
                    widgets.status, tr("Limited"), "warning", tr("Limited by droplet stability")
                )
            elif correction is not None:
                self._chip(widgets.status, tr("Within limit"), "ok")
            elif nozzle_extrapolated(self._state):
                self._chip(widgets.status, tr("Extrapolated"), "warning")
            else:
                self._chip(widgets.status, tr("Within lab range"), "ok")
            return

        widgets.d50.setText("—")
        widgets.d50_sub.hide()
        set_style_property(widgets.d50, "muted", True)
        if widgets.ratio is not None:
            widgets.ratio.setText("—")
            set_style_property(widgets.ratio, "muted", True)

        if outcome is not None and outcome.status == "error":
            self._chip(widgets.status, tr("Error"), "error", outcome.message)
        elif outcome is not None:
            self._chip(widgets.status, outcome.message, "neutral")
        else:
            problem = row_problem(row, self._state, self._calibrations, self._f95)
            if problem:
                self._chip(widgets.status, problem, "neutral")
            else:
                self._chip(widgets.status, tr("Ready"), "neutral")

    @staticmethod
    def _chip(label: QLabel, text: str, tone: str, tooltip: str = "") -> None:
        label.setText(text)
        label.setToolTip(tooltip)
        set_style_property(label, "tone", tone)

    def set_editable(self, editable: bool) -> None:
        self.table.setEnabled(editable)
        self.add_registered.setEnabled(editable)
        self.add_custom.setEnabled(editable)
