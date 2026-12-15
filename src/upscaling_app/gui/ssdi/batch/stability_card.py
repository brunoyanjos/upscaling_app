"""Step 2 of the batch page: droplet-stability correction for every row."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QBoxLayout, QWidget

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi import stability as logic
from upscaling_app.gui.ssdi.batch.model import BatchState
from upscaling_app.gui.ssdi.sections.stability import WATER_FIELDS
from upscaling_app.gui.widgets import (
    NumericField,
    SectionCard,
    SegmentedChoice,
    ToggleSwitch,
    Ui,
    hbox,
    vbox,
)
from upscaling_app.upscaling.distributions.f95_catalog import F95Catalog

# Water inputs hold a few digits: keep them compact instead of stretching.
WATER_FIELD_WIDTH = (150, 220)


class BatchStabilityCard(SectionCard):
    changed = Signal()
    toggled = Signal(bool)  # the table changes its columns

    def __init__(
        self,
        ui: Ui,
        catalog: F95Catalog | None,
        state: BatchState,
        *,
        on_text: str | None = None,
        off_text: str | None = None,
        helper_text: str | None = None,
    ) -> None:
        """Texts default to the SSDI batch; the SSMD batch passes its own."""
        settings = state.stability
        on_text = on_text or tr(
            "Applied to every row. Each row’s treatment picks its F95 and stability factor."
        )
        off_text = off_text or tr("Off. D50 is the jet-breakup prediction.")
        helper_text = helper_text or tr(
            "Automatic uses the laboratory selection for each oil and treatment. "
            "Custom oils never get an oil-specific F95."
        )
        # Qt objects take no attributes before super().__init__(): keep a local.
        switch = ToggleSwitch(
            ui, tr("Droplet stability correction"), checked=settings.enabled and catalog is not None
        )
        super().__init__(
            ui,
            tr("Droplet stability"),
            off_text,
            step=2,
            trailing=switch,
        )
        self.switch = switch
        self.subtitle = self.subtitle_label
        self._on_text = on_text
        self._off_text = off_text
        self._ui = ui
        self._catalog = catalog
        self._state = state

        self.content = QWidget()
        content = vbox(ui.space("lg"), parent=self.content)
        content.setContentsMargins(0, 0, 0, 0)

        # [F95 mode] [water density] [water viscosity] on one line when they fit.
        self.controls = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.controls.setSpacing(ui.space("xl"))

        mode = QWidget()
        mode_layout = vbox(ui.space("sm") - 2, parent=mode)
        mode_layout.setContentsMargins(0, 0, 0, 0)
        mode_layout.addWidget(ui.label(tr("F95 calibration"), "fieldLabel"))
        modes = [(logic.F95_AUTO, tr("Automatic"))] + [
            (m, logic.mode_name(m)) for m in logic.F95_MODES[1:]
        ]
        self.modes = SegmentedChoice(
            ui, tr("F95 calibration"), modes, settings.f95_mode, self._select_mode
        )
        self.mode_buttons = self.modes.buttons
        mode_layout.addWidget(self.modes, 0, Qt.AlignmentFlag.AlignLeft)
        self.controls.addWidget(mode, 0, Qt.AlignmentFlag.AlignTop)
        self._mode_block = mode

        water = QWidget()
        water_layout = hbox(ui.space("lg"), parent=water)
        water_layout.setContentsMargins(0, 0, 0, 0)
        self.water_fields: dict[str, NumericField] = {}
        low, high = WATER_FIELD_WIDTH
        for key, label, unit in WATER_FIELDS:
            field = NumericField(ui, tr(label), unit, value=settings.water.get(key, ""))
            field.setMinimumWidth(ui.px(low))
            field.setMaximumWidth(ui.px(high))
            field.editor.textChanged.connect(lambda text, name=key: self._on_water(name, text))
            water_layout.addWidget(field, 0, Qt.AlignmentFlag.AlignTop)
            self.water_fields[key] = field
        water_layout.addStretch()
        self.controls.addWidget(water, 0, Qt.AlignmentFlag.AlignTop)
        self._water_block = water
        self.controls.addStretch()
        content.addLayout(self.controls)

        content.addWidget(
            ui.label(helper_text, "helperText", wrap=True)
        )
        self.body.addWidget(self.content)

        self.switch.toggled.connect(self._on_switch)
        self.switch.setEnabled(catalog is not None)
        self._apply_enabled()

    # ----- layout -------------------------------------------------------

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self) -> None:
        available = self.content.width()
        if available <= 0:
            return
        ui = self._ui
        water = 2 * ui.px(WATER_FIELD_WIDTH[0]) + ui.space("lg")
        one_line = self.modes.single_row_width() + self.controls.spacing() + water
        if available >= one_line:
            self.controls.setDirection(QBoxLayout.Direction.LeftToRight)
            self.modes.set_columns(len(self.mode_buttons))
        else:
            self.controls.setDirection(QBoxLayout.Direction.TopToBottom)
            self.modes.fit(available)

    # ----- state --------------------------------------------------------

    def _apply_enabled(self) -> None:
        enabled = self._state.stability.enabled and self._catalog is not None
        self.content.setVisible(enabled)
        if self._catalog is None:
            text = tr("Not available: the F95 catalogue is not loaded.") + " " + tr(logic.REGENERATE_HINT)
        elif enabled:
            text = self._on_text
        else:
            text = self._off_text
        self.subtitle.setText(text)
        if enabled:
            self._arrange()

    def _on_switch(self, checked: bool) -> None:
        self._state.stability.enabled = checked
        self._apply_enabled()
        self.toggled.emit(checked)
        self.changed.emit()

    def _select_mode(self, mode: str) -> None:
        if mode == self._state.stability.f95_mode:
            return
        self._state.stability.f95_mode = mode
        self.changed.emit()

    def _on_water(self, key: str, text: str) -> None:
        self._state.stability.water[key] = text
        self.changed.emit()
