"""SSMD prediction page: form column and prediction panel.

Layout as on the SSDI page: [form column | prediction panel]; when the page
is too narrow for two columns the panel moves to the end of the form. The
window owns the state and the worker, so a result survives a rebuild
(language or text size) and a page left while it is calculating.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QWidget
from shiboken6 import isValid

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi import stability as stability_logic
from upscaling_app.gui.ssdi.oil_catalog import IFT_TREATMENTS, OilCatalog
from upscaling_app.gui.ssdi.sections import OilPropertiesSection, ReleaseConditionsSection, StabilitySection
from upscaling_app.gui.ssmd import scenario as logic
from upscaling_app.gui.ssmd.sections import SSMDCalibrationSection, SSMDPredictionPanel, WaterJetSection
from upscaling_app.gui.ssmd.sections.calibration import ab_model_name, ssmd_model_name
from upscaling_app.gui.ssmd.state import SSMDFormState
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import SmoothScroller, Ui, hbox, vbox
from upscaling_app.upscaling.ssmd.field_service import SSMDFieldRequest
from upscaling_app.upscaling.ssmd.field_service import StabilitySettings as ServiceStability

# Logical widths (at 100 % text) used to decide between one and two columns.
FORM_MIN_WIDTH = 600
PANEL_WIDTH = 380


def _scroll_area(content: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(content)
    return area


class SSMDPage(QWidget):
    prediction_requested = Signal(object)  # SSMDFieldRequest

    def __init__(
        self,
        ui: Ui,
        state: SSMDFormState,
        oil_catalog: OilCatalog,
        service,
        ssmd_catalog,
        f95_catalog=None,
        f95_source: str = "",
        *,
        busy: bool = False,
    ) -> None:
        super().__init__()
        self.setObjectName("body")
        self.ui = ui
        self.state = state
        self.oil_catalog = oil_catalog
        self.service = service
        self.f95_catalog = f95_catalog
        self._two_columns: bool | None = None

        columns = QHBoxLayout(self)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(0)
        outer = ui.space("xxl") + ui.space("sm")
        gap = ui.space("xl")

        form = QWidget()
        form.setObjectName("scrollContent")
        self.form_layout = vbox(ui.space("lg") + ui.space("xs"), parent=form)
        self.form_layout.setContentsMargins(outer, ui.space("sm"), gap // 2, outer)
        self.form_area = _scroll_area(form)
        self.form_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.form_scroller = SmoothScroller(self.form_area, self)
        columns.addWidget(self.form_area, 1)

        panel_content = QWidget()
        panel_content.setObjectName("scrollContent")
        self.panel_layout = vbox(0, parent=panel_content)
        self.panel_layout.setContentsMargins(gap // 2, ui.space("sm"), outer, outer)
        self.panel_area = _scroll_area(panel_content)
        self.panel_area.setFixedWidth(ui.px(PANEL_WIDTH) + gap // 2 + outer)
        self.panel_scroller = SmoothScroller(self.panel_area, self)
        columns.addWidget(self.panel_area)

        self._build_sections(ssmd_catalog, f95_source)
        if busy:
            self.prediction_panel.set_busy(True)

    # ----- building -----------------------------------------------------

    def _build_sections(self, ssmd_catalog, f95_source: str) -> None:
        ui, state = self.ui, self.state

        self.oil_section = OilPropertiesSection(
            ui,
            self.form_scroller,
            self.oil_catalog,
            state,
            ift_treatments=IFT_TREATMENTS[:1],
        )
        self.oil_section.body.addWidget(self._untreated_note())
        self.oil_section.oil_changed.connect(self._on_oil_changed)
        self.oil_section.inputs_changed.connect(self._on_inputs_changed)

        self.calibration_section = SSMDCalibrationSection(ui, self.service, ssmd_catalog)

        self.release_section = ReleaseConditionsSection(ui, state)
        self.release_section.inputs_changed.connect(self._on_inputs_changed)

        self.water_section = WaterJetSection(ui, state)
        self.water_section.inputs_changed.connect(self._on_inputs_changed)

        self.stability_section = StabilitySection(
            ui,
            self.f95_catalog,
            state,
            f95_source,
            step=5,
            fixed_treatment=tr("Mechanical dispersion (SSMD): dmax = 3.3 × dP and the F95 selected for SSMD."),
            off_text=tr("Off. The D50 shown is the SSMD prediction."),
        )
        self.stability_section.changed.connect(self._on_stability_changed)

        self.prediction_panel = SSMDPredictionPanel(ui)
        self.prediction_panel.predict_requested.connect(self._request_prediction)

        for section in (
            self.oil_section,
            self.calibration_section,
            self.release_section,
            self.water_section,
            self.stability_section,
        ):
            self.form_layout.addWidget(section)
        self.form_layout.addStretch()
        self.panel_layout.addWidget(self.prediction_panel)
        self.panel_layout.addStretch()

        self.calibration_section.refresh(state.selected_oil_id)
        self.water_section.refresh()
        self._refresh_stability()
        self._update_checklist()
        if state.prediction is not None:
            self.prediction_panel.show_result(self._view(state.prediction))

    def _untreated_note(self) -> QFrame:
        ui = self.ui
        note = QFrame()
        note.setObjectName("noteBox")
        row = hbox(ui.space("sm") + 2, parent=note)
        pad = ui.space("md")
        row.setContentsMargins(pad + 2, pad, pad + 2, pad)
        row.addWidget(ui.icon_label("info", 14, COLORS["text_muted"], 2.0), 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(
            ui.label(
                tr(
                    "No dispersant is applied in SSMD, so the untreated IFT is used both "
                    "for the jet and for the reduction factor."
                ),
                "noteText",
                wrap=True,
            ),
            1,
        )
        return note

    # ----- responsive layout --------------------------------------------

    def _breakpoint(self) -> int:
        ui = self.ui
        chrome = 2 * (ui.space("xxl") + ui.space("sm")) + ui.space("xl")
        return ui.px(FORM_MIN_WIDTH + PANEL_WIDTH) + chrome

    def _apply_responsive_layout(self) -> None:
        panel = self.prediction_panel
        if not isValid(panel):
            return
        two_columns = self.width() >= self._breakpoint()
        if two_columns == self._two_columns:
            return
        self._two_columns = two_columns
        if two_columns:
            self.panel_layout.insertWidget(0, panel)
            self.panel_area.show()
        else:
            self.form_layout.insertWidget(self.form_layout.count() - 1, panel)
            self.panel_area.hide()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_responsive_layout()

    @property
    def _panel_scroller(self) -> SmoothScroller:
        return self.panel_scroller if self._two_columns else self.form_scroller

    # ----- reactions ----------------------------------------------------

    def _on_inputs_changed(self) -> None:
        self.invalidate_prediction()
        self.water_section.refresh()
        self._refresh_stability()
        self._update_checklist()

    def _on_oil_changed(self, oil_id) -> None:
        self.calibration_section.refresh(oil_id)
        self._on_inputs_changed()

    def _on_stability_changed(self) -> None:
        self.invalidate_prediction()
        self._refresh_stability()
        self._update_checklist()

    def _refresh_stability(self) -> None:
        oil_id = self.state.selected_oil_id
        self.stability_section.refresh(oil_id, self.oil_catalog.label(oil_id), "", self.state.prediction)

    def _stability_status(self) -> tuple[bool, str]:
        settings = self.state.stability
        if not settings.enabled or self.f95_catalog is None:
            return True, tr("Off")
        try:
            choice = stability_logic.resolve_f95(self.f95_catalog, settings, self.state.selected_oil_id)
            stability_logic.read_water(settings.water)
        except ValueError:
            return False, tr("Check settings")
        return True, tr("On · F95 {value}", value=f"{choice.f95:.2f}")

    def _update_checklist(self) -> None:
        values = self.state.values
        calibration = self.calibration_section
        ready = self.service is not None and not calibration.problem.isVisibleTo(calibration)
        self.prediction_panel.update_checklist(
            logic.oil_progress(values),
            (ready, calibration.summary),
            logic.release_progress(values),
            self.water_section.progress(),
            self._stability_status(),
        )

    def invalidate_prediction(self) -> None:
        had_result = self.state.prediction is not None
        self.state.prediction = None
        self.prediction_panel.clear_result()
        if had_result:
            self._refresh_stability()

    # ----- prediction ---------------------------------------------------

    def build_request(self) -> SSMDFieldRequest:
        """The request for the current form; ValueError with a user message."""
        if self.service is None:
            raise ValueError(tr("SSMD calibrations are not loaded."))
        state = self.state
        scenario = logic.read_scenario(state.values, state.water_input)
        stability = None
        settings = state.stability
        if settings.enabled and self.f95_catalog is not None:
            stability_logic.resolve_f95(self.f95_catalog, settings, state.selected_oil_id)
            density, viscosity = stability_logic.read_water(settings.water)
            stability = ServiceStability(
                mode=settings.f95_mode,
                water_density=density,
                water_viscosity=viscosity,
                gravity=stability_logic.GRAVITY,
            )
        return SSMDFieldRequest(scenario, oil_id=state.selected_oil_id, stability=stability)

    def _request_prediction(self) -> None:
        panel = self.prediction_panel
        panel.clear_error()
        try:
            request = self.build_request()
        except (ValueError, KeyError) as error:
            self.invalidate_prediction()
            self.show_error(str(error))
            return
        self.prediction_requested.emit(request)

    def set_busy(self, busy: bool) -> None:
        self.prediction_panel.set_busy(busy)

    def show_error(self, message: str) -> None:
        panel = self.prediction_panel
        panel.show_error(message)
        self._reveal(panel.error)

    def show_record(self, record: logic.SSMDPredictionRecord) -> None:
        panel = self.prediction_panel
        panel.show_result(self._view(record))
        self._refresh_stability()
        self._reveal(panel.details)

    def _view(self, record: logic.SSMDPredictionRecord) -> logic.SSMDPredictionView:
        models = record.result.models
        names = {
            "ab": ab_model_name(models.ab.model_version),
            "ssmd": ssmd_model_name(models.ssmd.model_version),
        }
        return logic.build_prediction_view(record, names)

    def _reveal(self, target: QWidget) -> None:
        def scroll():
            if isValid(target) and target.isVisible():
                self._panel_scroller.reveal(target, self.ui.space("lg"))

        QTimer.singleShot(0, scroll)
