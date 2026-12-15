"""Step 3 of the SSMD batch: editable oils table with the untreated jet, dR and D50."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QLineEdit, QMenu, QPushButton, QWidget

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.batch.model import ROW_FIELDS, BatchRow
from upscaling_app.gui.ssdi.calibration_catalog import card_text
from upscaling_app.gui.ssdi.oil_catalog import OilCatalog
from upscaling_app.gui.ssdi.scenario import parse_number
from upscaling_app.gui.ssdi.stability import model_short
from upscaling_app.gui.ssmd.batch.model import (
    SSMDBatchState,
    SSMDRowOutcome,
    custom_row,
    registered_row,
    row_f95,
    row_problem,
    shared_applicability,
)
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
    ("oil", "Oil", 18, False),
    ("density", "Density · kg/m³", 11, False),
    ("viscosity", "Viscosity · mPa·s", 11, False),
    ("ift", "IFT · mN/m", 10, False),
    ("untreated", "Untreated D50 · mm", 11, True),
    ("dr", "dR", 8, True),
    ("d50", "D50 · mm", 11, True),
    ("status", "Status", 16, False),
    ("remove", "", 0, False),
)
# With the droplet-stability cap on: the F95 of each row before the status.
STABILITY_COLUMNS = COLUMNS[:7] + (("f95", "F95", 9, True),) + COLUMNS[7:]


class _RowWidgets:
    def __init__(self) -> None:
        self.inputs: dict[str, UnitLineEdit] = {}
        self.untreated: QLabel | None = None
        self.dr: QLabel | None = None
        self.d50: QLabel | None = None
        self.d50_sub: QLabel | None = None
        self.f95: QLabel | None = None
        self.f95_sub: QLabel | None = None
        self.status: QLabel | None = None
        self.sub: QLabel | None = None
        self.kind = ""


class SSMDOilsTableCard(SectionCard):
    changed = Signal()  # any edit, add or remove

    def __init__(self, ui: Ui, oils: OilCatalog, state: SSMDBatchState, service=None, f95=None) -> None:
        trailing = QWidget()
        buttons = hbox(ui.space("md") - 2, parent=trailing)
        self.add_registered = self._toolbar_button(ui, tr("Add registered oil"))
        self.add_custom = self._toolbar_button(ui, tr("Add custom oil"))
        buttons.addWidget(self.add_registered)
        buttons.addWidget(self.add_custom)

        super().__init__(
            ui,
            tr("Oils and results"),
            tr("IFT is the untreated value. The untreated D50 uses each oil’s automatic SSDI calibration."),
            step=3,
            trailing=trailing,
        )
        self._ui = ui
        self._oils = oils
        self._state = state
        self._service = service
        self._f95 = f95
        self._columns = COLUMNS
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
        row.addWidget(self.callout_text, 1)
        callout.hide()
        return callout

    def _cell(self, widget: QWidget, row: int, column: int, *, right: bool = False, expand: bool = False) -> None:
        holder = QWidget()
        layout = hbox(0, parent=holder)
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

    def _value_box(self, row: int, column: int) -> tuple[QLabel, QLabel]:
        box = QWidget()
        layout = vbox(1, parent=box)
        value = self._ui.label("—", "cellValue")
        value.setAlignment(Qt.AlignmentFlag.AlignRight)
        sub = self._ui.label("", "cellSub")
        sub.setAlignment(Qt.AlignmentFlag.AlignRight)
        sub.hide()
        layout.addWidget(value)
        layout.addWidget(sub)
        self._cell(box, row, column, right=True)
        return value, sub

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
            if right:
                label.setAlignment(Qt.AlignmentFlag.AlignRight)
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
        position = {key: index for index, (key, *_rest) in enumerate(self._columns)}

        name_box = QWidget()
        name_layout = vbox(1, parent=name_box)
        if row.registered:
            name = ui.label(row.name, "cellTitle", wrap=True)
            widgets.kind = tr("Registered")
        else:
            name = QLineEdit(row.name)
            name.setObjectName("fieldInput")
            name.setProperty("mono", False)
            name.setProperty("compact", True)
            name.setMinimumHeight(ui.px(34))
            name.setMinimumWidth(ui.px(104))
            name.setAccessibleName(tr("Oil name"))
            name.textChanged.connect(lambda text, r=row: setattr(r, "name", text))
            widgets.kind = tr("Custom")
        name_layout.addWidget(name)
        widgets.sub = ui.label(widgets.kind, "cellSub", wrap=True)
        name_layout.addWidget(widgets.sub)
        self._cell(name_box, grid_row, 0, expand=True)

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

        widgets.untreated = ui.label("—", "cellValue")
        self._cell(widgets.untreated, grid_row, position["untreated"], right=True)
        widgets.dr = ui.label("—", "cellValue")
        self._cell(widgets.dr, grid_row, position["dr"], right=True)
        widgets.d50, widgets.d50_sub = self._value_box(grid_row, position["d50"])
        if "f95" in position:
            widgets.f95, widgets.f95_sub = self._value_box(grid_row, position["f95"])
            widgets.f95_sub.show()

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
        available = [
            (oil_id, label) for oil_id, label in self._oils.options if oil_id is not None and oil_id not in used
        ]
        if not available:
            action = self.menu.addAction(tr("All registered oils are in the batch"))
            action.setEnabled(False)
            return
        for oil_id, label in available:
            action = self.menu.addAction(label)
            action.triggered.connect(lambda _checked=False, value=oil_id: self.add_registered_oil(value))

    def add_registered_oil(self, oil_id: int) -> None:
        self._state.rows.append(registered_row(self._oils, oil_id))
        self._after_structure_change()

    def _add_custom(self) -> None:
        self._state.rows.append(custom_row(self._state))
        self._after_structure_change()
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

    def _on_edit(self, row: BatchRow, field: str, text: str) -> None:
        setattr(row, field, text)
        self._state.outcomes = {}
        self.changed.emit()

    # ----- refresh ------------------------------------------------------

    def _ab_name(self, oil_id: int | None) -> str:
        """Short name of the untreated-jet A/B calibration this oil uses."""
        if self._service is None:
            return ""
        try:
            version = self._service.resolve_models(oil_id=oil_id).ab.model_version
        except ValueError:
            return ""
        return card_text(version)[0]

    def refresh(self) -> None:
        """Update warnings, results and status chips from the state."""
        state = self._state
        any_ok = False
        note = shared_applicability(state)
        extrapolated = note is not None and note.severity == "warning"
        for row in state.rows:
            widgets = self._widgets.get(row.key)
            if widgets is None:
                continue
            for field, editor in widgets.inputs.items():
                value = parse_number(getattr(row, field))
                set_style_property(editor, "state", "" if value and value > 0 else "warning")
            ab = self._ab_name(row.oil_id)
            widgets.sub.setText(f"{widgets.kind} · A/B {ab}" if ab else widgets.kind)

            outcome = state.outcomes.get(row.key)
            self._show_outcome(row, widgets, outcome, extrapolated)
            any_ok = any_ok or (outcome is not None and outcome.status == "ok")

        show = any_ok and extrapolated
        if show:
            self.callout_text.setText(note.text)
        self.callout.setVisible(show)

    def _show_outcome(
        self, row: BatchRow, widgets: _RowWidgets, outcome: SSMDRowOutcome | None, extrapolated: bool
    ) -> None:
        if widgets.f95 is not None:
            choice = row_f95(self._state, row, self._f95)
            widgets.f95.setText(f"{choice.f95:.2f}" if choice else "—")
            widgets.f95_sub.setText(model_short(choice.model) if choice else "")
            set_style_property(widgets.f95, "muted", choice is None)

        values = (widgets.untreated, widgets.dr, widgets.d50)
        if outcome is not None and outcome.status == "ok":
            result = outcome.result
            widgets.untreated.setText(f"{result.untreated_d50_m * 1e3:.4f}")
            widgets.dr.setText(f"{result.dR:.4f}")
            widgets.d50.setText(f"{result.final_d50_m * 1e3:.4f}")
            for label in values:
                set_style_property(label, "muted", False)
            correction = result.stability.correction if result.stability is not None else None
            if correction is not None:
                if correction.correction_applied:
                    sub = tr("SSMD {value}", value=f"{result.ssmd_d50_m * 1e3:.4f}")
                else:
                    sub = tr("limit {value}", value=f"{correction.d50_limit * 1e3:.4f}")
                widgets.d50_sub.setText(sub)
                widgets.d50_sub.show()
            else:
                widgets.d50_sub.hide()

            if correction is not None and correction.correction_applied:
                self._chip(widgets.status, tr("Limited"), "warning", tr("Limited by droplet stability"))
            elif correction is not None:
                self._chip(widgets.status, tr("Within limit"), "ok")
            elif extrapolated:
                self._chip(widgets.status, tr("Extrapolated"), "warning")
            else:
                self._chip(widgets.status, tr("Within lab range"), "ok")
            return

        for label in values:
            label.setText("—")
            set_style_property(label, "muted", True)
        widgets.d50_sub.hide()
        if outcome is not None and outcome.status == "error":
            self._chip(widgets.status, tr("Error"), "error", outcome.message)
        else:
            # Recomputed (not the stored message) so it follows the language.
            problem = row_problem(row, self._state, self._f95)
            text = problem or (outcome.message if outcome is not None else "") or tr("Ready")
            self._chip(widgets.status, text, "neutral")

    @staticmethod
    def _chip(label: QLabel, text: str, tone: str, tooltip: str = "") -> None:
        label.setText(text)
        label.setToolTip(tooltip)
        set_style_property(label, "tone", tone)

    def set_editable(self, editable: bool) -> None:
        self.table.setEnabled(editable)
        self.add_registered.setEnabled(editable)
        self.add_custom.setEnabled(editable)
