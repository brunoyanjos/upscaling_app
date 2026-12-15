"""Right-hand panel: D50 result, input checklist and the Predict action."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QWidget

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.scenario import PredictionView
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import Ui, hbox, set_style_property, vbox



class ListRow(QFrame):
    """Row with a divider above: [icon] name ........ value."""

    def __init__(self, ui: Ui, name: str, *, step: int | None = None) -> None:
        super().__init__()
        self.setObjectName("listRow")
        self._ui = ui
        self._step = step

        row = hbox(ui.space("md"), parent=self)
        row.setContentsMargins(0, ui.space("sm") + 2, 0, ui.space("sm") + 2)

        self.icon = None
        if step is not None:
            self.icon = QLabel()
            self.icon.setObjectName("checkIcon")
            self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            side = ui.px(22)
            self.icon.setFixedSize(side, side)
            row.addWidget(self.icon)

        self.name = ui.label(name, "rowName")
        row.addWidget(self.name, 1)
        self.value = ui.label("—", "rowValue")
        self.value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.value)

    def set_status(self, done: bool, text: str) -> None:
        if self.icon is not None:
            set_style_property(self.icon, "state", "done" if done else "todo")
            if done:
                self.icon.setText("")
                self.icon.setPixmap(icons.pixmap("check", self._ui.px(12), "#FFFFFF", 3.0))
            else:
                self.icon.clear()
                self.icon.setText(str(self._step))
        set_style_property(self.value, "tone", "ok" if done else "warning")
        self.value.setText(text)


class PredictionPanel(QFrame):
    predict_requested = Signal()

    def __init__(self, ui: Ui) -> None:
        super().__init__()
        self.setObjectName("card")
        self._ui = ui

        layout = vbox(ui.space("lg") + ui.space("xs"), parent=self)
        margin = ui.space("xl")
        layout.setContentsMargins(margin, margin, margin, margin)

        heading = vbox(ui.space("xs"))
        heading.addWidget(ui.label(tr("SSDI prediction"), "cardTitle", wrap=True))
        heading.addWidget(
            ui.label(
                tr("Median droplet diameter from the selected calibration and release conditions."),
                "cardSubtitle",
                wrap=True,
            )
        )
        layout.addLayout(heading)

        layout.addWidget(self._build_result_tile())

        self.error = ui.label("", "predictionError", wrap=True)
        self.error.hide()
        layout.addWidget(self.error)

        layout.addLayout(self._build_checklist())

        self.predict_button = QPushButton(tr("Predict D50"))
        self.predict_button.setObjectName("primaryButton")
        self.predict_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.predict_button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.predict_button.setMinimumHeight(ui.space("huge"))
        self.predict_button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.predict_button.setIcon(icons.icon("arrow_right", ui.px(18), "#FFFFFF", 2.0))
        self.predict_button.setIconSize(QSize(ui.px(18), ui.px(18)))
        self.predict_button.clicked.connect(self.predict_requested.emit)
        layout.addWidget(self.predict_button)

        self.helper = ui.label("", "helperText", wrap=True)
        self.helper.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.helper)

        self.details = self._build_details()
        self.details.hide()
        layout.addWidget(self.details)

    # ----- construction -------------------------------------------------

    def _build_result_tile(self) -> QFrame:
        ui = self._ui
        tile = QFrame()
        tile.setObjectName("resultTile")
        layout = vbox(ui.space("xs") + 2, parent=tile)
        pad = ui.space("lg") + ui.space("xs")
        layout.setContentsMargins(pad, pad, pad, pad)

        layout.addWidget(ui.label(tr("PREDICTED D50"), "resultEyebrow"))

        value_row = hbox(ui.space("sm"))
        self.value = ui.label("—", "resultValue")
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        value_row.addWidget(self.value, 0, Qt.AlignmentFlag.AlignBottom)
        self.unit = ui.label("mm", "resultUnit")
        value_row.addWidget(self.unit, 0, Qt.AlignmentFlag.AlignBottom)
        value_row.addStretch()
        layout.addLayout(value_row)

        # Droplet stability: chip plus jet and limit values (hidden when off).
        chip_row = hbox(0)
        self.stability_chip = ui.label("", "resultChip")
        chip_row.addWidget(self.stability_chip)
        chip_row.addStretch()
        layout.addLayout(chip_row)
        self.stability_box = QFrame()
        self.stability_box.setObjectName("resultDivider")
        rows = vbox(ui.space("xs"), parent=self.stability_box)
        rows.setContentsMargins(0, ui.space("sm"), 0, 0)
        self.jet_value = self._result_row(rows, tr("Jet breakup (modified Weber)"))
        self.limit_value = self._result_row(rows, tr("Stability limit · dmax / F95"))
        layout.addWidget(self.stability_box)
        self._hide_stability()

        self.meta = ui.label(tr("Not calculated yet"), "resultMeta", wrap=True)
        layout.addWidget(self.meta)
        self.model_info = ui.label("", "resultMeta", wrap=True)
        self.model_info.hide()
        layout.addWidget(self.model_info)
        return tile

    def _result_row(self, layout, name: str) -> QLabel:
        ui = self._ui
        row = hbox(ui.space("md"))
        row.addWidget(ui.label(name, "resultRowName", wrap=True), 1)
        value = ui.label("", "resultRowValue")
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(value, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(row)
        return value

    def _hide_stability(self) -> None:
        self.stability_chip.hide()
        self.stability_box.hide()

    def _build_checklist(self):
        ui = self._ui
        layout = vbox(0)
        title = ui.label(tr("INPUTS"), "sectionEyebrow")
        title.setContentsMargins(0, 0, 0, ui.space("sm"))
        layout.addWidget(title)

        self.oil_row = ListRow(ui, tr("Oil properties"), step=1)
        self.calibration_row = ListRow(ui, tr("Calibration"), step=2)
        self.release_row = ListRow(ui, tr("Release conditions"), step=3)
        self.stability_row = ListRow(ui, tr("Droplet stability"), step=4)
        for row in (self.oil_row, self.calibration_row, self.release_row, self.stability_row):
            layout.addWidget(row)
        return layout

    def _build_details(self) -> QWidget:
        ui = self._ui
        details = QWidget()
        layout = vbox(ui.space("lg"), parent=details)

        groups = vbox(0)
        title = ui.label(tr("DIMENSIONLESS GROUPS"), "sectionEyebrow")
        title.setContentsMargins(0, 0, 0, ui.space("sm"))
        groups.addWidget(title)
        self.reynolds = ListRow(ui, tr("Reynolds number"))
        self.weber = ListRow(ui, tr("Weber number"))
        self.capillary = ListRow(ui, tr("Capillary number"))
        for row in (self.reynolds, self.weber, self.capillary):
            groups.addWidget(row)
        layout.addLayout(groups)

        self.callout = QFrame()
        self.callout.setObjectName("callout")
        callout_layout = hbox(ui.space("md") - 2, parent=self.callout)
        pad = ui.space("md") + 2
        callout_layout.setContentsMargins(pad, pad, pad, pad)
        self.callout_icon = QLabel()
        icon_side = ui.px(16)
        self.callout_icon.setFixedSize(icon_side, icon_side + 2)
        callout_layout.addWidget(self.callout_icon, 0, Qt.AlignmentFlag.AlignTop)
        text = vbox(ui.space("xs"))
        self.callout_title = ui.label("", "calloutTitle", wrap=True)
        self.callout_text = ui.label("", "calloutText", wrap=True)
        text.addWidget(self.callout_title)
        text.addWidget(self.callout_text)
        callout_layout.addLayout(text, 1)
        layout.addWidget(self.callout)
        return details

    # ----- updates ------------------------------------------------------

    def update_checklist(
        self,
        oil: tuple[int, int],
        calibration: str,
        release: tuple[int, int],
        stability: tuple[bool, str] = (True, ""),
    ) -> None:
        """``stability``: (ready, text) for the droplet-stability row."""
        self.oil_row.set_status(oil[0] == oil[1], self._progress(oil))
        self.calibration_row.set_status(True, calibration)
        self.release_row.set_status(release[0] == release[1], self._progress(release))
        self.stability_row.set_status(stability[0], stability[1] or tr("Off"))

        missing = (oil[1] - oil[0]) + (release[1] - release[0])
        if missing == 1:
            self.helper.setText(tr("Fill the {count} missing input to run the prediction.", count=missing))
        elif missing:
            self.helper.setText(tr("Fill the {count} missing inputs to run the prediction.", count=missing))
        else:
            self.helper.setText(tr("All inputs are set."))

    @staticmethod
    def _progress(counts: tuple[int, int]) -> str:
        filled, total = counts
        return tr("Complete") if filled == total else tr("{filled} of {total}", filled=filled, total=total)

    def set_busy(self, busy: bool) -> None:
        self.predict_button.setEnabled(not busy)
        self.predict_button.setText(tr("Calculating…") if busy else tr("Predict D50"))

    def show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()

    def clear_error(self) -> None:
        self.error.hide()

    def clear_result(self) -> None:
        self.value.setText("—")
        set_style_property(self.value, "ready", False)
        self.meta.setText(tr("Not calculated yet"))
        self.model_info.hide()
        self.details.hide()
        self._hide_stability()

    def show_result(self, view: PredictionView) -> None:
        self.value.setText(view.d50)
        self.unit.setText(view.d50_unit)
        set_style_property(self.value, "ready", True)
        self.meta.setText(view.ratio)
        self.model_info.setText(view.model)
        self.model_info.show()

        stability = view.stability
        if stability is None:
            self._hide_stability()
        else:
            self.stability_chip.setText(stability.chip)
            set_style_property(self.stability_chip, "tone", "limited" if stability.limited else "ok")
            self.jet_value.setText(stability.jet)
            self.limit_value.setText(stability.limit)
            self.stability_chip.show()
            self.stability_box.show()

        self.reynolds.value.setText(view.reynolds)
        self.weber.value.setText(view.weber)
        self.capillary.value.setText(view.capillary)

        note = view.applicability
        warning = note.severity == "warning"
        set_style_property(self.callout, "tone", note.severity)
        set_style_property(self.callout_title, "tone", note.severity)
        color = COLORS["warning"] if warning else COLORS["text_muted"]
        self.callout_icon.setPixmap(
            icons.pixmap("alert" if warning else "info", self._ui.px(16), color, 2.0)
        )
        self.callout_title.setText(note.title)
        self.callout_text.setText(note.text)

        self.details.show()
