"""Step 2 — calibrated model selection and its coefficients."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.calibration_catalog import (
    AUTO,
    OIL_WISE,
    CalibrationCatalog,
    card_text,
)
from upscaling_app.gui.ssdi.state import SSDIFormState
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import (
    MetricTile,
    SectionCard,
    Ui,
    clear_layout,
    hbox,
    set_style_property,
    vbox,
)


class ModelOptionButton(QPushButton):
    """Checkable card: title (with lock when disabled), detail, check mark."""

    def __init__(self, ui: Ui, title: str, detail: str) -> None:
        super().__init__()
        self.setObjectName("modelOption")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        row = hbox(ui.space("sm"), parent=self)
        pad = ui.space("md") + 2
        row.setContentsMargins(pad, pad, pad - 2, pad)

        text = vbox(2)
        title_row = hbox(ui.space("xs") + 2)
        self.title = ui.label(title, "modelTitle")
        title_row.addWidget(self.title)
        self.lock = ui.icon_label("lock", 13, COLORS["text_muted"], 2.2)
        title_row.addWidget(self.lock)
        title_row.addStretch()
        text.addLayout(title_row)

        # One line; the sentence under the cards carries the full explanation.
        self.detail = ui.label(detail, "modelDetail")
        self.detail.setMinimumWidth(1)
        text.addWidget(self.detail)
        row.addLayout(text, 1)

        self.check = QLabel()
        side = ui.px(20)
        self.check.setFixedSize(side, side)
        self.check.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.check.setStyleSheet(
            f"background:{COLORS['accent']}; border-radius:{side // 2}px;"
        )
        self.check.setPixmap(icons.pixmap("check", ui.px(12), "#FFFFFF", 3.0))
        row.addWidget(self.check, 0, Qt.AlignmentFlag.AlignTop)

        for child in (self.title, self.lock, self.detail, self.check):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.setMinimumHeight(row.sizeHint().height() + ui.space("xs"))
        self.toggled.connect(self._refresh)
        self._refresh()

    def set_detail(self, text: str) -> None:
        self.detail.setText(text)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self._refresh()

    def _refresh(self, *_args) -> None:
        selected = self.isChecked()
        locked = not self.isEnabled()
        self.check.setVisible(selected)
        self.lock.setVisible(locked)
        set_style_property(self.title, "selected", selected)
        set_style_property(self.title, "locked", locked)
        set_style_property(self.detail, "selected", selected)


class CalibrationSection(SectionCard):
    """Step 2: Automatic by default, with manual choice and evidence on demand.

    Closed, it shows the calibration in use and why; "Advanced settings" opens
    the mode selector and the validation results behind the automatic choice.
    """

    mode_selected = Signal(str)

    def __init__(
        self,
        ui: Ui,
        catalog: CalibrationCatalog,
        state: SSDIFormState,
    ) -> None:
        mode_pill = ui.label("", "modePill")
        super().__init__(
            ui,
            tr("Calibration model"),
            tr("Chosen automatically for each oil from validation results."),
            step=2,
            trailing=mode_pill,
        )
        self._ui = ui
        self._catalog = catalog
        self._state = state
        self.mode_pill = mode_pill

        self.body.addWidget(self._build_summary())

        tiles = hbox(ui.space("md"))
        self.coefficient_a = MetricTile(ui, tr("Coefficient A"))
        self.coefficient_b = MetricTile(ui, tr("Coefficient B"))
        tiles.addWidget(self.coefficient_a, 1)
        tiles.addWidget(self.coefficient_b, 1)
        self.body.addLayout(tiles)

        footer = hbox(ui.space("sm"))
        footer.addWidget(ui.icon_label("file", 14, COLORS["text_muted"]))
        self.source = ui.label("", "sourcePath")
        self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(self.source)
        footer.addStretch()
        self.advanced_button = self._build_advanced_button()
        footer.addWidget(self.advanced_button)
        self.body.addLayout(footer)

        self.advanced = self._build_advanced()
        self.body.addWidget(self.advanced)
        self._apply_advanced_state()

    # ----- construction -------------------------------------------------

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
        panel = QWidget()
        layout = vbox(ui.space("lg"), parent=panel)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        # Mode selector
        mode_row = hbox(ui.space("md"))
        mode_row.addWidget(ui.label(tr("Calibration mode"), "fieldLabel"))
        frame = QFrame()
        frame.setObjectName("segmented")
        frame.setAccessibleName(tr("Calibration mode"))
        segments = hbox(2, parent=frame)
        segments.setContentsMargins(3, 3, 3, 3)
        group = QButtonGroup(frame)
        group.setExclusive(True)
        self.mode_buttons: dict[str, QPushButton] = {}
        for mode in self._catalog.modes:
            text = tr("Automatic (recommended)") if mode == AUTO else card_text(mode)[0]
            button = QPushButton(text)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(ui.px(34))
            button.setAccessibleName(tr("Calibration: {name}", name=self._catalog.name(mode)))
            button.clicked.connect(lambda _checked=False, key=mode: self.mode_selected.emit(key))
            group.addButton(button)
            self.mode_buttons[mode] = button
            segments.addWidget(button)
        mode_row.addWidget(frame)
        mode_row.addStretch()
        layout.addLayout(mode_row)

        self.availability_note = ui.label("", "note", wrap=True)
        layout.addWidget(self.availability_note)

        # Evidence
        heading = vbox(ui.space("xs"))
        self.evidence_title = ui.label("", "evidenceTitle", wrap=True)
        self.evidence_subtitle = ui.label(
            tr(
                "Both methods were refitted without some of this oil’s experiments "
                "and asked to predict them. Lower error is better."
            ),
            "cardSubtitle",
            wrap=True,
        )
        heading.addWidget(self.evidence_title)
        heading.addWidget(self.evidence_subtitle)
        layout.addLayout(heading)

        self.evidence_table = QFrame()
        self.evidence_table.setObjectName("dataTable")
        self.evidence_grid = QGridLayout(self.evidence_table)
        self.evidence_grid.setContentsMargins(0, 0, 0, 0)
        self.evidence_grid.setHorizontalSpacing(0)
        self.evidence_grid.setVerticalSpacing(0)
        layout.addWidget(self.evidence_table)

        self.evidence_note = ui.label("", "note", wrap=True)
        layout.addWidget(self.evidence_note)

        self.footnote = ui.label(
            tr(
                "Error: log-RMSE of D50 on experiments hidden from the fit. "
                "Custom oils always use the global calibration."
            ),
            "helperText",
            wrap=True,
        )
        layout.addWidget(self.footnote)
        return panel

    def _cell(self, widget: QWidget, row: int, column: int, *, right: bool = False) -> None:
        holder = QWidget()
        layout = hbox(0, parent=holder)
        pad = self._ui.space("md")
        layout.setContentsMargins(pad, self._ui.space("sm") + 2, pad, self._ui.space("sm") + 2)
        if right:
            layout.addStretch()
        layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        if not right:
            layout.addStretch()
        self.evidence_grid.addWidget(holder, row, column)

    def _fill_evidence(self, rows) -> None:
        ui = self._ui
        clear_layout(self.evidence_grid)
        columns = (
            (tr("Test"), 34, False),
            (tr("Global"), 13, True),
            (tr("Oil-wise"), 13, True),
            (tr("Needs"), 20, False),
            (tr("Result"), 20, False),
        )
        header = QFrame()
        header.setObjectName("tableHeader")
        self.evidence_grid.addWidget(header, 0, 0, 1, len(columns))
        for column, (title, stretch, right) in enumerate(columns):
            self._cell(ui.label(title, "tableHeaderText", wrap=True), 0, column, right=right)
            self.evidence_grid.setColumnStretch(column, stretch)

        for index, row in enumerate(rows):
            grid_row = 1 + index * 2
            divider = QFrame()
            divider.setObjectName("rowDivider")
            divider.setFixedHeight(1)
            self.evidence_grid.addWidget(divider, grid_row, 0, 1, len(columns))
            grid_row += 1

            name = QWidget()
            name_layout = vbox(1, parent=name)
            name_layout.addWidget(ui.label(row.test, "cellTitle", wrap=True))
            name_layout.addWidget(ui.label(row.subtitle, "cellSub", wrap=True))
            self._cell(name, grid_row, 0)
            self._cell(ui.label(row.global_value, "cellValue"), grid_row, 1, right=True)
            self._cell(ui.label(row.oil_wise_value, "cellValue"), grid_row, 2, right=True)
            self._cell(ui.label(row.needs, "cellSub", wrap=True), grid_row, 3)

            result = QWidget()
            result_layout = hbox(ui.space("xs") + 2, parent=result)
            icon = QLabel()
            icon.setObjectName("resultIcon")
            icon.setProperty("passed", row.passed)
            side = ui.px(18)
            icon.setFixedSize(side, side)
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setPixmap(
                icons.pixmap("check" if row.passed else "close", ui.px(11), "#FFFFFF", 3.0)
            )
            result_layout.addWidget(icon)
            label = ui.label(row.result, "resultText")
            label.setProperty("passed", row.passed)
            result_layout.addWidget(label)
            icon.setAccessibleName(tr("Passed") if row.passed else tr("Not met"))
            self._cell(result, grid_row, 4)

    # ----- state --------------------------------------------------------

    def _toggle_advanced(self) -> None:
        self._state.calibration_advanced = not self._state.calibration_advanced
        self._apply_advanced_state()

    def _apply_advanced_state(self) -> None:
        ui = self._ui
        open_ = self._state.calibration_advanced
        self.advanced.setVisible(open_)
        set_style_property(self.advanced_button, "open", open_)
        set_style_property(self._advanced_text, "open", open_)
        color = COLORS["accent"] if open_ else COLORS["text_secondary"]
        self._gear.setPixmap(icons.pixmap("gear", ui.px(16), color))
        self._chevron.setPixmap(
            icons.pixmap("chevron_down" if open_ else "chevron_right", ui.px(16), color, 2.0)
        )
        self.advanced_button.setAccessibleDescription(
            tr("Expanded") if open_ else tr("Collapsed")
        )

    def refresh(self, oil_id: int | None, oil_label: str) -> None:
        """Update everything from the current mode and oil."""
        catalog = self._catalog
        mode = self._state.selected_model
        explanation = catalog.explain(mode, oil_id, oil_label)

        automatic = mode == AUTO
        self.mode_pill.setText(tr("Automatic") if automatic else tr("Manual"))
        set_style_property(self.mode_pill, "mode", "auto" if automatic else "manual")

        self.summary_title.setText(explanation.title)
        self.summary_text.setText(explanation.text)

        a, b = catalog.coefficients(mode, oil_id)
        self.coefficient_a.value.setText(f"{a:.6f}")
        self.coefficient_b.value.setText(f"{b:.6f}")
        self.source.setText(catalog.selection_source if automatic else catalog.calibration_source)

        self.mode_buttons[mode].setChecked(True)
        status = catalog.oil_wise_status(oil_id, oil_label)
        oil_wise = self.mode_buttons.get(OIL_WISE)
        if oil_wise is not None:
            oil_wise.setEnabled(status.available)
            oil_wise.setToolTip("" if status.available else status.note)
        self.availability_note.setText("" if status.available else status.note)
        self.availability_note.setVisible(not status.available)

        has_evidence = bool(explanation.evidence)
        self.evidence_title.setText(
            explanation.evidence_title if has_evidence else tr("Automatic choice")
        )
        self.evidence_subtitle.setVisible(has_evidence)
        self.evidence_table.setVisible(has_evidence)
        if has_evidence:
            self._fill_evidence(explanation.evidence)
        self.evidence_note.setText(explanation.evidence_note)
        self.evidence_note.setVisible(not has_evidence)
