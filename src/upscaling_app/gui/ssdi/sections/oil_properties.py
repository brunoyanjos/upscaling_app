"""Step 1 — oil selection, oil properties and the property assistant."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QPushButton

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.oil_catalog import OilCatalog
from upscaling_app.gui.ssdi.scenario import OIL_PROPERTY_KEYS
from upscaling_app.gui.ssdi.sections.oil_selector import OilSelector
from upscaling_app.gui.ssdi.sections.property_assistant import PropertyAssistant
from upscaling_app.gui.ssdi.state import SSDIFormState
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import NumericField, SectionCard, SmoothScroller, Ui, hbox, vbox

# key → (label, unit)
OIL_FIELDS = {
    "oil_density": ("Oil density", "kg/m³"),
    "oil_viscosity": ("Dynamic viscosity", "mPa·s"),
    "ift": ("Interfacial tension", "mN/m"),
}
assert tuple(OIL_FIELDS) == OIL_PROPERTY_KEYS


class OilPropertiesSection(SectionCard):
    oil_changed = Signal(object)  # int | None, emitted on every selection
    inputs_changed = Signal()

    def __init__(
        self,
        ui: Ui,
        scroller: SmoothScroller,
        catalog: OilCatalog,
        state: SSDIFormState,
        *,
        ift_label: str = "Interfacial tension",
        ift_treatments=None,
    ) -> None:
        """``ift_treatments``: IFT references offered by the assistant (all by default)."""
        register_button = QPushButton(tr("Register oil"))
        register_button.setObjectName("secondaryButton")
        register_button.setIcon(icons.icon("plus", ui.px(16), COLORS["text_secondary"], 2.0))
        register_button.setIconSize(QSize(ui.px(16), ui.px(16)))
        register_button.setCursor(Qt.CursorShape.PointingHandCursor)
        register_button.setMinimumHeight(ui.px(40))
        register_button.setToolTip(tr("Oil registration will be available in a future version."))

        super().__init__(
            ui,
            tr("Oil properties"),
            tr("Specify the oil properties at the relevant release conditions."),
            step=1,
            trailing=register_button,
        )
        self._ui = ui
        self._scroller = scroller
        self._catalog = catalog
        self._state = state

        self.register_button = register_button
        register_button.clicked.connect(self._show_register_notice)

        self.register_banner = self._build_register_banner()
        self.body.addWidget(self.register_banner)

        selection = vbox(ui.space("sm"))
        self.selector = OilSelector(ui, scroller, catalog.options, state.selected_oil_id)
        self.selector.oil_selected.connect(self._on_oil_selected)
        selection.addWidget(self.selector)

        self.reference_label = ui.label(
            catalog.reference_text(state.selected_oil_id), "hint", wrap=True
        )
        selection.addWidget(self.reference_label)
        self.body.addLayout(selection)

        grid = QGridLayout()
        grid.setHorizontalSpacing(ui.space("lg"))
        grid.setVerticalSpacing(ui.space("lg"))
        self.fields: dict[str, NumericField] = {}
        for column, (key, (label, unit)) in enumerate(OIL_FIELDS.items()):
            if key == "ift":
                label = ift_label
            field = NumericField(ui, tr(label), unit, value=state.values.get(key, ""))
            field.editor.textChanged.connect(
                lambda text, name=key: self._on_text_changed(name, text)
            )
            grid.addWidget(field, 0, column, Qt.AlignmentFlag.AlignTop)
            grid.setColumnStretch(column, 1)
            self.fields[key] = field
        self.fields["ift"].editor.textEdited.connect(self._mark_ift_manual)
        self.body.addLayout(grid)

        self.assistant = PropertyAssistant(ui, scroller, catalog, state, treatments=ift_treatments)
        self.assistant.viscosity_estimated.connect(self.fields["oil_viscosity"].editor.setText)
        self.assistant.ift_value_changed.connect(self.fields["ift"].editor.setText)
        self.body.addWidget(self.assistant)

    # ----- register notice ---------------------------------------------

    def _build_register_banner(self) -> QFrame:
        ui = self._ui
        banner = QFrame()
        banner.setObjectName("banner")
        row = hbox(ui.space("md"), parent=banner)
        row.setContentsMargins(ui.space("lg"), ui.space("md"), ui.space("sm"), ui.space("md"))

        row.addWidget(ui.icon_label("info", 18, COLORS["accent"], 2.0), 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(
            ui.label(
                tr(
                    "Oil registration is coming soon. For now, select Custom oil to enter "
                    "properties manually. Custom properties will not be saved as a registered oil."
                ),
                "bannerText",
                wrap=True,
            ),
            1,
        )

        dismiss = QPushButton()
        dismiss.setObjectName("iconButton")
        dismiss.setAccessibleName(tr("Dismiss information"))
        dismiss.setIcon(icons.icon("close", ui.px(16), COLORS["text_muted"], 2.0))
        dismiss.setIconSize(QSize(ui.px(16), ui.px(16)))
        side = ui.space("xxl")
        dismiss.setFixedSize(side, side)
        dismiss.clicked.connect(self._dismiss_register_notice)
        row.addWidget(dismiss, 0, Qt.AlignmentFlag.AlignTop)

        banner.hide()
        return banner

    def _show_register_notice(self) -> None:
        self.register_banner.show()
        QTimer.singleShot(
            0,
            lambda: self._scroller.area.ensureWidgetVisible(
                self.register_banner, 0, self._ui.space("lg")
            ),
        )

    def _dismiss_register_notice(self) -> None:
        self.register_banner.hide()
        QTimer.singleShot(
            0, lambda: self.register_button.setFocus(Qt.FocusReason.OtherFocusReason)
        )

    # ----- fields -------------------------------------------------------

    def _on_text_changed(self, key: str, text: str) -> None:
        self._state.values[key] = text
        self.inputs_changed.emit()

    def _mark_ift_manual(self, _text: str) -> None:
        self._state.ift_was_applied = False

    # ----- oil selection -----------------------------------------------

    def _on_oil_selected(self, oil_id: int | None) -> None:
        state = self._state
        changed = oil_id != state.selected_oil_id
        state.selected_oil_id = oil_id

        self.reference_label.setText(self._catalog.reference_text(oil_id))
        self.assistant.set_oil(oil_id)
        self.oil_changed.emit(oil_id)

        # Do not discard edited values if the same oil is reselected.
        if not changed:
            return

        # Prevent properties from a previous oil being reused.
        state.ift_was_applied = False
        values = {key: "" for key in OIL_FIELDS}
        if oil_id is not None:
            values["oil_density"] = self._catalog.density_text(oil_id)

        for key, value in values.items():
            self.fields[key].editor.setText(value)
            state.values[key] = value
