"""Collapsible reference tools: viscosity estimate and laboratory IFT."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QWidget

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.oil_catalog import IFT_TREATMENTS, OilCatalog
from upscaling_app.gui.ssdi.state import SSDIFormState
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import (
    NumericField,
    SmoothScroller,
    Ui,
    hbox,
    set_style_property,
    vbox,
)


class PropertyAssistant(QFrame):
    # Text to put in the matching oil-property field ("" clears it).
    viscosity_estimated = Signal(str)
    ift_value_changed = Signal(str)

    def __init__(
        self,
        ui: Ui,
        scroller: SmoothScroller,
        catalog: OilCatalog,
        state: SSDIFormState,
        *,
        treatments=None,
    ) -> None:
        """``treatments``: (key, title) IFT references to offer; all by default."""
        super().__init__()
        self.setObjectName("propertyAssistant")
        self._treatments = tuple(treatments) if treatments else IFT_TREATMENTS
        self._ui = ui
        self._scroller = scroller
        self._catalog = catalog
        self._state = state

        layout = vbox(ui.space("lg"), parent=self)
        margin = ui.space("lg")
        layout.setContentsMargins(margin, ui.space("md") + 2, margin, ui.space("md") + 2)

        layout.addLayout(self._build_header())
        self.content = self._build_content()
        layout.addWidget(self.content)

        self.set_oil(state.selected_oil_id)

    # ----- construction -------------------------------------------------

    def _build_header(self):
        ui = self._ui
        header = hbox(ui.space("md") + 2)

        icon_box = QLabel()
        icon_box.setObjectName("assistantIconBox")
        side = ui.px(36)
        icon_box.setFixedSize(side, side)
        icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_box.setPixmap(icons.pixmap("list", ui.px(18), COLORS["text_soft"]))
        header.addWidget(icon_box)

        text = vbox(2)
        self.toggle_button = QPushButton(tr("Property assistant"))
        self.toggle_button.setObjectName("assistantToggle")
        self.toggle_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_button.clicked.connect(self.toggle)
        text.addWidget(self.toggle_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.hint = ui.label("", "assistantSubtitle", wrap=True)
        text.addWidget(self.hint)
        header.addLayout(text, 1)

        self.status = ui.label("", "statusBadge")
        header.addWidget(self.status, 0, Qt.AlignmentFlag.AlignVCenter)

        self.arrow = QPushButton()
        self.arrow.setObjectName("iconButton")
        self.arrow.setCursor(Qt.CursorShape.PointingHandCursor)
        self.arrow.setAccessibleName(tr("Toggle property assistant"))
        arrow_side = ui.px(32)
        self.arrow.setFixedSize(arrow_side, arrow_side)
        self.arrow.clicked.connect(self.toggle)
        header.addWidget(self.arrow)
        return header

    def _build_content(self) -> QWidget:
        ui = self._ui
        content = QWidget()
        layout = vbox(ui.space("sm"), parent=content)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        layout.addSpacing(ui.space("sm"))

        # Viscosity estimate
        layout.addWidget(ui.label(tr("Dynamic viscosity"), "subheading"))
        layout.addWidget(
            ui.label(
                tr(
                    "Estimate stabilized-oil viscosity between 20 and 50°C, "
                    "or enter the viscosity manually."
                ),
                "cardSubtitle",
                wrap=True,
            )
        )

        row = hbox(ui.space("md"))
        self.temperature = NumericField(
            ui,
            tr("Oil temperature"),
            "°C",
            value=self._state.values.get("oil_temperature", ""),
            placeholder=tr("e.g. 35"),
            top=200.0,
            decimals=4,
        )
        self.temperature.editor.textChanged.connect(
            lambda value: self._state.values.__setitem__("oil_temperature", value)
        )
        row.addWidget(self.temperature, 1)

        estimate = QPushButton(tr("Estimate μ"))
        estimate.setObjectName("secondaryButton")
        estimate.setCursor(Qt.CursorShape.PointingHandCursor)
        estimate.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        estimate.setMinimumHeight(self.temperature.editor.minimumHeight())
        estimate.clicked.connect(self._estimate_viscosity)
        row.addWidget(estimate, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(row)

        self.viscosity_note = ui.label("", "note", wrap=True)
        self.viscosity_note.hide()
        layout.addWidget(self.viscosity_note)

        layout.addSpacing(ui.space("md"))

        # Laboratory IFT references
        layout.addWidget(ui.label(tr("Interfacial tension · Laboratory references"), "subheading"))

        chips = hbox(ui.space("sm"))
        group = QButtonGroup(content)
        group.setExclusive(True)
        for treatment, title in self._treatments:
            chip = QPushButton(tr(title))
            chip.setObjectName("chipOption")
            chip.setCheckable(True)
            chip.setChecked(treatment == self._state.ift_treatment)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.setMinimumHeight(ui.px(40))
            chip.clicked.connect(
                lambda _checked=False, value=treatment: self._select_treatment(value)
            )
            group.addButton(chip)
            chips.addWidget(chip, 1)
        layout.addLayout(chips)
        # A single reference needs no choice.
        if len(self._treatments) == 1:
            for button in group.buttons():
                button.hide()

        self.ift_preview = ui.label("", "note", wrap=True)
        layout.addWidget(self.ift_preview)

        self.ift_use = QPushButton(tr("Use reference"))
        self.ift_use.setObjectName("secondaryButton")
        self.ift_use.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ift_use.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.ift_use.clicked.connect(self._use_ift_reference)
        layout.addWidget(self.ift_use, 0, Qt.AlignmentFlag.AlignLeft)

        content.setVisible(self._state.assistant_expanded)
        return content

    # ----- state --------------------------------------------------------

    def set_oil(self, oil_id: int | None) -> None:
        """Refresh availability and IFT preview for the selected oil."""
        available = oil_id is not None

        self.toggle_button.setEnabled(available)
        self.arrow.setEnabled(available)
        self.toggle_button.setToolTip(
            tr("Open reference tools") if available else tr("Select a registered oil first")
        )
        self.hint.setText(
            tr("Estimate viscosity or use laboratory IFT references.")
            if available
            else tr("Select a registered oil to enable reference tools.")
        )

        tone = "available" if available else "locked"
        self.status.setText(tr("Available") if available else tr("Locked"))
        set_style_property(self, "assistantState", tone)
        set_style_property(self.status, "tone", tone)

        if not available:
            self._state.assistant_expanded = False
            self.content.hide()

        self._update_arrow()
        self._update_ift_reference()
        self.viscosity_note.hide()

    def _update_arrow(self) -> None:
        expanded = self._state.assistant_expanded
        color = COLORS["accent"] if self.arrow.isEnabled() else COLORS["placeholder"]
        name = "chevron_down" if expanded else "chevron_right"
        side = self._ui.px(18)
        self.arrow.setIcon(icons.icon(name, side, color, 2.0))
        self.arrow.setIconSize(QSize(side, side))
        self.toggle_button.setAccessibleName(
            tr("Collapse property assistant") if expanded else tr("Expand property assistant")
        )

    def toggle(self) -> None:
        if self._state.selected_oil_id is None:
            return

        self._state.assistant_expanded = not self._state.assistant_expanded
        self.content.setVisible(self._state.assistant_expanded)
        self._update_arrow()

        if self._state.assistant_expanded:
            QTimer.singleShot(
                0,
                lambda: self._scroller.scroll_to(self.toggle_button, self._ui.space("lg")),
            )

    def _estimate_viscosity(self) -> None:
        try:
            value, note = self._catalog.estimate_viscosity(
                self._state.selected_oil_id,
                self.temperature.editor.text(),
            )
        except ValueError as error:
            self.viscosity_note.setText(str(error))
        else:
            self.viscosity_estimated.emit(value)
            self.viscosity_note.setText(note)
        self.viscosity_note.show()

    def _update_ift_reference(self) -> None:
        reference = self._catalog.ift_reference(
            self._state.selected_oil_id, self._state.ift_treatment
        )
        self.ift_preview.setText(reference.message)
        self.ift_use.setEnabled(reference.available)

    def _select_treatment(self, treatment: str) -> None:
        if treatment != self._state.ift_treatment:
            if self._state.ift_was_applied:
                self._state.ift_was_applied = False
                self.ift_value_changed.emit("")
            self._state.ift_treatment = treatment
        self._update_ift_reference()

    def _use_ift_reference(self) -> None:
        reference = self._catalog.ift_reference(
            self._state.selected_oil_id, self._state.ift_treatment
        )
        if not reference.available:
            return
        self.ift_value_changed.emit(f"{reference.value_mnm:.6g}")
        self._state.ift_was_applied = True
