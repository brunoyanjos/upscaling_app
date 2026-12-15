"""SSDI prediction window: builds the page and connects the sections.

Layout: sidebar | header over [form column | prediction panel]. When the
window is too narrow for two columns, the prediction panel moves to the end
of the form column.
"""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QScrollArea, QWidget
from shiboken6 import isValid

from upscaling_app.gui.i18n import DEFAULT_LANGUAGE, LANGUAGES, set_language, tr
from upscaling_app.gui.shell import PageHeader, build_sidebar
from upscaling_app.gui.shell.sidebar import SIDEBAR_WIDTHS
from upscaling_app.gui.ssdi.calibration_catalog import (
    AUTO,
    OIL_WISE,
    CalibrationCatalog,
    card_text,
)
from upscaling_app.gui.ssdi.oil_catalog import IFT_TREATMENTS, OilCatalog
from upscaling_app.gui.ssdi import stability as stability_logic
from upscaling_app.gui.ssdi.scenario import (
    PredictionRecord,
    build_prediction_view,
    oil_progress,
    read_scenario,
    release_progress,
)
from upscaling_app.gui.ssdi.sections import (
    CalibrationSection,
    OilPropertiesSection,
    PredictionPanel,
    ReleaseConditionsSection,
    StabilitySection,
)
from upscaling_app.gui.ssdi.batch.model import BatchState
from upscaling_app.gui.ssdi.batch.page import BatchPage
from upscaling_app.gui.ssdi.batch.worker import BatchWorker
from upscaling_app.gui.ssdi.state import SSDIFormState
from upscaling_app.gui.ssdi.worker import PredictionWorker
from upscaling_app.gui.ssmd.batch.model import SSMDBatchState
from upscaling_app.gui.ssmd.batch.page import SSMDBatchPage
from upscaling_app.gui.ssmd.batch.worker import SSMDBatchWorker
from upscaling_app.gui.ssmd.page import SSMDPage
from upscaling_app.gui.ssmd.scenario import SSMDPredictionRecord
from upscaling_app.gui.ssmd.state import SSMDFormState
from upscaling_app.gui.ssmd.worker import SSMDPredictionWorker
from upscaling_app.gui.stylesheet import build_stylesheet
from upscaling_app.gui.theme import DEFAULT_TEXT_SCALE, TEXT_SCALES
from upscaling_app.gui.widgets import SmoothScroller, Ui, clear_layout, vbox

SETTINGS_SCALE_KEY = "accessibility/text_scale"
SETTINGS_LANGUAGE_KEY = "interface/language"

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


class SSDIWindow(QWidget):
    def __init__(
        self,
        calibrations: dict[str, tuple[float, float]],
        oils,
        ift_references,
        oil_wise_calibrations: dict[int, tuple[float, float]],
        model_selection=None,
        *,
        sources: tuple[str, str] | None = None,
        f95_catalog=None,
        f95_source: str = "",
        ssmd_service=None,
        ssmd_catalog=None,
    ) -> None:
        """``ssmd_service``/``ssmd_catalog``: SSMD page data; None shows how to generate it."""
        super().__init__()
        # Droplet-stability F95 catalogue; None hides the correction.
        self.f95_catalog = f95_catalog
        self.f95_source = f95_source
        source_labels = (
            {"calibration_source": sources[0], "selection_source": sources[1]}
            if sources
            else {}
        )
        self.calibration_catalog = CalibrationCatalog(
            calibrations, oil_wise_calibrations, model_selection, **source_labels
        )
        self.oil_catalog = OilCatalog(oils, ift_references)
        self.state = SSDIFormState()
        self.batch_state = BatchState()
        self.page = "prediction"
        self.batch_page: BatchPage | None = None
        self.prediction_panel: PredictionPanel | None = None
        self._batch_worker: BatchWorker | None = None
        # SSMD page
        self.ssmd_service = ssmd_service
        self.ssmd_catalog = ssmd_catalog
        self.ssmd_state = SSMDFormState()
        self.ssmd_page: SSMDPage | None = None
        self._ssmd_worker: SSMDPredictionWorker | None = None
        self._ssmd_water_input = None
        self.ssmd_batch_state = SSMDBatchState()
        self.ssmd_batch_page: SSMDBatchPage | None = None
        self._ssmd_batch_worker: SSMDBatchWorker | None = None

        self.settings = QSettings("UpscalingApp", "UpscalingApp")
        saved_scale = self.settings.value(SETTINGS_SCALE_KEY, DEFAULT_TEXT_SCALE, type=int)
        self.text_scale = saved_scale if saved_scale in TEXT_SCALES else DEFAULT_TEXT_SCALE
        saved_language = self.settings.value(SETTINGS_LANGUAGE_KEY, DEFAULT_LANGUAGE, type=str)
        self.language = saved_language if saved_language in LANGUAGES else DEFAULT_LANGUAGE
        set_language(self.language)

        self._prediction_worker: PredictionWorker | None = None
        self._prediction_context = None
        self._two_columns: bool | None = None

        self.setObjectName("window")
        self.resize(1280, 800)
        self.setMinimumSize(920, 620)

        self.root_layout = QHBoxLayout(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        self._render()

    # ----- building -----------------------------------------------------

    def _render(self) -> None:
        """(Re)build every widget at the current text scale.

        Everything the user typed or chose lives in ``self.state`` and is
        restored by the sections.
        """
        application = QApplication.instance()
        if application is not None:
            application.setStyleSheet(build_stylesheet(self.text_scale))

        set_language(self.language)
        batch = self.page == "batch"
        ssmd = self.page == "ssmd"
        ssmd_batch = self.page == "ssmd_batch"
        if ssmd_batch:
            self.setWindowTitle(tr("Upscaling App | SSMD Batch"))
        elif ssmd:
            self.setWindowTitle(tr("Upscaling App | SSMD Prediction"))
        else:
            self.setWindowTitle(
                tr("Upscaling App | SSDI Batch") if batch else tr("Upscaling App | SSDI Prediction")
            )

        clear_layout(self.root_layout)
        self._two_columns = None
        self.prediction_panel = None
        self.batch_page = None
        self.ssmd_page = None
        self.ssmd_batch_page = None

        ui = Ui(self.text_scale)
        self.ui = ui
        self.root_layout.addWidget(build_sidebar(ui, self.page, self.navigate))

        main = QWidget()
        main.setObjectName("body")
        main_layout = vbox(0, parent=main)

        status = tr("{count} calibration modes", count=len(self.calibration_catalog.model_names))
        if ssmd_batch:
            title = tr("Batch prediction")
            subtitle = tr(
                "Predict the SSMD D50 for several oils at once, with the same release and water jet."
            )
            crumb = tr("SSMD batch")
            status = ""
        elif ssmd:
            title = tr("Mechanical dispersion")
            subtitle = tr(
                "Predict the field-scale D50 when a subsea water jet breaks up the release (SSMD)."
            )
            crumb = "SSMD"
            status = ""
        elif batch:
            title = tr("Batch prediction")
            subtitle = tr(
                "Predict D50 for several oils at once, under the same calibration "
                "and release conditions."
            )
            crumb = tr("SSDI batch")
        else:
            title = tr("Field-scale prediction")
            subtitle = tr("Configure the SSDI correlation using persisted calibration parameters.")
            crumb = "SSDI"

        self.header = PageHeader(
            ui,
            breadcrumb=(tr("Modelling"), crumb),
            status=status,
            title=title,
            subtitle=subtitle,
            current_scale=self.text_scale,
            current_language=self.language,
        )
        self.header.scale_requested.connect(self.change_text_scale)
        self.header.language_requested.connect(self.change_language)
        main_layout.addWidget(self.header)

        if ssmd_batch:
            self._build_ssmd_batch_body(ui, main_layout)
        elif ssmd:
            self._build_ssmd_body(ui, main_layout)
        elif batch:
            self._build_batch_body(ui, main_layout)
        else:
            self._build_prediction_body(ui, main_layout)
        self.root_layout.addWidget(main, 1)

        QTimer.singleShot(
            0,
            lambda: self.header.scale_buttons[self.text_scale].setFocus(
                Qt.FocusReason.OtherFocusReason
            ),
        )

    def _build_prediction_body(self, ui: Ui, main_layout) -> None:
        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(0)

        outer = ui.space("xxl") + ui.space("sm")
        gap = ui.space("xl")

        # Form column
        form = QWidget()
        form.setObjectName("scrollContent")
        self.form_layout = vbox(ui.space("lg") + ui.space("xs"), parent=form)
        self.form_layout.setContentsMargins(outer, ui.space("sm"), gap // 2, outer)
        self.form_area = _scroll_area(form)
        # Safety net: never clip the form if it is wider than its column.
        self.form_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.form_scroller = SmoothScroller(self.form_area, self)
        columns.addWidget(self.form_area, 1)

        # Prediction column
        panel_content = QWidget()
        panel_content.setObjectName("scrollContent")
        self.panel_layout = vbox(0, parent=panel_content)
        self.panel_layout.setContentsMargins(gap // 2, ui.space("sm"), outer, outer)
        self.panel_area = _scroll_area(panel_content)
        self.panel_area.setFixedWidth(ui.px(PANEL_WIDTH) + gap // 2 + outer)
        self.panel_scroller = SmoothScroller(self.panel_area, self)
        columns.addWidget(self.panel_area)

        main_layout.addLayout(columns, 1)

        self._build_sections(ui)
        self._apply_responsive_layout()

    def _build_batch_body(self, ui: Ui, main_layout) -> None:
        page = BatchPage(
            ui, self.calibration_catalog, self.oil_catalog, self.batch_state, self.f95_catalog
        )
        page.run_requested.connect(self._run_batch)
        if self._batch_worker is not None:
            page.set_busy(True)
        self.batch_page = page
        main_layout.addWidget(page, 1)

    def _build_ssmd_body(self, ui: Ui, main_layout) -> None:
        page = SSMDPage(
            ui,
            self.ssmd_state,
            self.oil_catalog,
            self.ssmd_service,
            self.ssmd_catalog,
            self.f95_catalog,
            self.f95_source,
            busy=self._ssmd_worker is not None,
        )
        page.prediction_requested.connect(self._predict_ssmd)
        self.ssmd_page = page
        main_layout.addWidget(page, 1)

    def _build_ssmd_batch_body(self, ui: Ui, main_layout) -> None:
        page = SSMDBatchPage(
            ui,
            self.oil_catalog,
            self.ssmd_batch_state,
            self.ssmd_service,
            self.ssmd_catalog,
            self.f95_catalog,
        )
        page.run_requested.connect(self._run_ssmd_batch)
        if self._ssmd_batch_worker is not None:
            page.set_busy(True)
        self.ssmd_batch_page = page
        main_layout.addWidget(page, 1)

    # ----- navigation ---------------------------------------------------

    def navigate(self, page: str) -> None:
        if page not in ("prediction", "batch", "ssmd", "ssmd_batch") or page == self.page:
            return
        self.page = page
        self._render()

    def _build_sections(self, ui: Ui) -> None:
        state = self.state

        self.oil_section = OilPropertiesSection(ui, self.form_scroller, self.oil_catalog, state)
        self.oil_section.oil_changed.connect(self._on_oil_changed)
        self.oil_section.inputs_changed.connect(self._on_inputs_changed)

        self.calibration_section = CalibrationSection(ui, self.calibration_catalog, state)
        self.calibration_section.mode_selected.connect(self.select_model)

        self.release_section = ReleaseConditionsSection(ui, state)
        self.release_section.inputs_changed.connect(self._on_inputs_changed)

        self.stability_section = StabilitySection(ui, self.f95_catalog, state, self.f95_source)
        self.stability_section.changed.connect(self._on_stability_changed)

        self.prediction_panel = PredictionPanel(ui)
        self.prediction_panel.predict_requested.connect(self._predict_d50)

        for section in (
            self.oil_section,
            self.calibration_section,
            self.release_section,
            self.stability_section,
        ):
            self.form_layout.addWidget(section)
        self.form_layout.addStretch()

        self.panel_layout.addWidget(self.prediction_panel)
        self.panel_layout.addStretch()

        # Initial sync with the stored state.
        self._update_oil_wise_availability()
        self.update_coefficients()
        self._refresh_stability()
        self._update_checklist()
        if state.prediction is not None:
            self.prediction_panel.show_result(self._prediction_view(state.prediction))
        if self._prediction_worker is not None:
            self.prediction_panel.set_busy(True)

    # ----- responsive layout --------------------------------------------

    def _two_column_breakpoint(self) -> int:
        ui = self.ui
        chrome = 2 * (ui.space("xxl") + ui.space("sm")) + ui.space("xl")
        return SIDEBAR_WIDTHS[self.text_scale] + ui.px(FORM_MIN_WIDTH + PANEL_WIDTH) + chrome

    def _apply_responsive_layout(self) -> None:
        panel = self.prediction_panel
        if self.page != "prediction" or panel is None or not isValid(panel):
            return

        two_columns = self.width() >= self._two_column_breakpoint()
        if two_columns == self._two_columns:
            return
        self._two_columns = two_columns

        if two_columns:
            self.panel_layout.insertWidget(0, panel)
            self.panel_area.show()
        else:
            # Before the trailing stretch of the form column.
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
        self._invalidate_prediction()
        self._refresh_stability()
        self._update_checklist()

    def _on_oil_changed(self, _oil_id) -> None:
        self._update_oil_wise_availability()
        self.update_coefficients()
        self._refresh_stability()
        self._update_checklist()

    def _on_stability_changed(self) -> None:
        self._invalidate_prediction()
        self._refresh_stability()
        self._update_checklist()

    def _refresh_stability(self) -> None:
        section = getattr(self, "stability_section", None)
        if section is None or not isValid(section):
            return
        oil_id = self.state.selected_oil_id
        ift_name = tr(dict(IFT_TREATMENTS).get(self.state.ift_treatment, ""))
        section.refresh(oil_id, self.oil_catalog.label(oil_id), ift_name, self.state.prediction)

    def _stability_status(self) -> tuple[bool, str]:
        """(ready, text) for the checklist row."""
        settings = self.state.stability
        if not settings.enabled or self.f95_catalog is None:
            return True, tr("Off")
        try:
            choice = stability_logic.resolve_f95(
                self.f95_catalog, settings, self.state.selected_oil_id
            )
            stability_logic.read_water(settings.water)
        except ValueError:
            return False, tr("Check settings")
        return True, tr("On · F95 {value}", value=f"{choice.f95:.2f}")

    def _invalidate_prediction(self, *_args) -> None:
        had_result = self.state.prediction is not None
        self.state.prediction = None
        panel = self.prediction_panel
        if panel is not None and isValid(panel):
            panel.clear_result()
        if had_result:
            self._refresh_stability()  # drop D95 and ratio of the old result

    def _update_checklist(self) -> None:
        values = self.state.values
        self.prediction_panel.update_checklist(
            oil_progress(values),
            self._calibration_summary(),
            release_progress(values),
            self._stability_status(),
        )

    def _calibration_summary(self) -> str:
        mode = self.state.selected_model
        version = self.calibration_catalog.resolve(mode, self.state.selected_oil_id)
        title = card_text(version)[0]
        if mode == AUTO:
            return f"{tr('Automatic')} · {title}"
        detail = card_text(version)[1]
        if version == OIL_WISE:
            detail = tr("oil {oil_id}", oil_id=self.state.selected_oil_id)
        return f"{title} · {detail}" if detail else title

    # ----- calibration --------------------------------------------------

    def _update_oil_wise_availability(self) -> None:
        """A manual Oil-wise choice falls back to Automatic for oils without one."""
        oil_id = self.state.selected_oil_id
        if self.state.selected_model == OIL_WISE and not (
            self.calibration_catalog.is_selectable(OIL_WISE, oil_id)
        ):
            self.state.selected_model = AUTO

    def select_model(self, version: str) -> None:
        if version == OIL_WISE:
            if not self.calibration_catalog.is_selectable(version, self.state.selected_oil_id):
                return
        elif not self.calibration_catalog.is_selectable(version, None):
            raise ValueError(tr("Calibration not loaded: {version}", version=version))

        self.state.selected_model = version
        self.update_coefficients()
        self._update_checklist()
        self._invalidate_prediction()

    def update_coefficients(self) -> None:
        """Refresh the calibration card (mode, method in use, coefficients)."""
        oil_id = self.state.selected_oil_id
        self.calibration_section.refresh(oil_id, self.oil_catalog.label(oil_id))

    # ----- prediction ---------------------------------------------------

    def _predict_d50(self) -> None:
        if self._prediction_worker is not None:
            return

        panel = self.prediction_panel
        panel.clear_error()
        self._invalidate_prediction()

        try:
            scenario = read_scenario(self.state.values)
            mode = self.state.selected_model
            oil_id = self.state.selected_oil_id
            version = self.calibration_catalog.resolve(mode, oil_id)
            a, b = self.calibration_catalog.coefficients(mode, oil_id)
            stability = None
            settings = self.state.stability
            if settings.enabled and self.f95_catalog is not None:
                choice = stability_logic.resolve_f95(self.f95_catalog, settings, oil_id)
                water_density, water_viscosity = stability_logic.read_water(settings.water)
                stability = (choice, water_density, water_viscosity)
        except (ValueError, KeyError) as error:
            panel.show_error(str(error))
            self._scroll_to_prediction(panel.error)
            return

        self._prediction_context = (scenario, a, b, version, mode == AUTO)

        worker = PredictionWorker(scenario, a, b, self, stability=stability)
        self._prediction_worker = worker
        worker.completed.connect(self._on_prediction_completed)
        worker.failed.connect(self._on_prediction_failed)
        worker.finished.connect(self._on_prediction_finished)
        worker.finished.connect(worker.deleteLater)

        panel.set_busy(True)
        worker.start()

    def _on_prediction_completed(self, result: dict[str, float], stability=None) -> None:
        scenario, a, b, version, automatic = self._prediction_context
        record = PredictionRecord(result, scenario, version, a, b, automatic, stability)
        self.state.prediction = record
        panel = self.prediction_panel
        if panel is None or not isValid(panel):
            return  # The user left the page; the result shows when they return.
        panel.show_result(self._prediction_view(record))
        self._refresh_stability()
        QTimer.singleShot(0, lambda: self._scroll_to_prediction(panel.details))

    def _prediction_view(self, record: PredictionRecord):
        """Format a stored result in the current language."""
        return build_prediction_view(
            record.result,
            record.scenario,
            self._record_model_name(record),
            record.a,
            record.b,
            record.stability,
        )

    def _record_model_name(self, record: PredictionRecord) -> str:
        name = self.calibration_catalog.name(record.version)
        return f"{name} ({tr('automatic')})" if record.automatic else name

    def _on_prediction_failed(self, message: str) -> None:
        panel = self.prediction_panel
        if panel is None or not isValid(panel):
            return
        panel.show_error(message)
        self._scroll_to_prediction(panel.error)

    def _on_prediction_finished(self) -> None:
        self._prediction_worker = None
        panel = self.prediction_panel
        if panel is not None and isValid(panel):
            panel.set_busy(False)

    def _scroll_to_prediction(self, target: QWidget) -> None:
        if not isValid(target) or not target.isVisible():
            return
        QTimer.singleShot(
            0, lambda: self._panel_scroller.reveal(target, self.ui.space("lg"))
        )

    # ----- batch --------------------------------------------------------

    def _live_batch_page(self) -> BatchPage | None:
        page = self.batch_page
        return page if page is not None and isValid(page) else None

    def _run_batch(self, jobs) -> None:
        if self._batch_worker is not None:
            return
        worker = BatchWorker(jobs, self)
        self._batch_worker = worker
        worker.progress.connect(self._on_batch_progress)
        worker.completed.connect(self._on_batch_completed)
        worker.finished.connect(self._on_batch_finished)
        worker.finished.connect(worker.deleteLater)
        if (page := self._live_batch_page()) is not None:
            page.set_busy(True)
        worker.start()

    def _on_batch_progress(self, done: int, total: int) -> None:
        if (page := self._live_batch_page()) is not None:
            page.set_progress(done, total)

    def _on_batch_completed(self, outcomes) -> None:
        self.batch_state.outcomes = {outcome.key: outcome for outcome in outcomes}
        if (page := self._live_batch_page()) is not None:
            page.show_outcomes()

    def _on_batch_finished(self) -> None:
        self._batch_worker = None
        if (page := self._live_batch_page()) is not None:
            page.set_busy(False)

    # ----- SSMD ---------------------------------------------------------

    def _live_ssmd_page(self) -> SSMDPage | None:
        page = self.ssmd_page
        return page if page is not None and isValid(page) else None

    def _predict_ssmd(self, request) -> None:
        if self._ssmd_worker is not None or self.ssmd_service is None:
            return
        page = self._live_ssmd_page()
        if page is not None:
            page.invalidate_prediction()
            page.set_busy(True)
        self._ssmd_water_input = self.ssmd_state.water_input
        worker = SSMDPredictionWorker(self.ssmd_service, request, self)
        self._ssmd_worker = worker
        worker.completed.connect(self._on_ssmd_completed)
        worker.failed.connect(self._on_ssmd_failed)
        worker.finished.connect(self._on_ssmd_finished)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_ssmd_completed(self, result) -> None:
        record = SSMDPredictionRecord(result, self._ssmd_water_input)
        self.ssmd_state.prediction = record
        if (page := self._live_ssmd_page()) is not None:
            page.show_record(record)

    def _on_ssmd_failed(self, message: str) -> None:
        if (page := self._live_ssmd_page()) is not None:
            page.show_error(message)

    def _on_ssmd_finished(self) -> None:
        self._ssmd_worker = None
        if (page := self._live_ssmd_page()) is not None:
            page.set_busy(False)

    # ----- SSMD batch ---------------------------------------------------

    def _live_ssmd_batch_page(self) -> SSMDBatchPage | None:
        page = self.ssmd_batch_page
        return page if page is not None and isValid(page) else None

    def _run_ssmd_batch(self, jobs) -> None:
        if self._ssmd_batch_worker is not None or self.ssmd_service is None:
            return
        worker = SSMDBatchWorker(self.ssmd_service, jobs, self)
        self._ssmd_batch_worker = worker
        worker.progress.connect(self._on_ssmd_batch_progress)
        worker.completed.connect(self._on_ssmd_batch_completed)
        worker.finished.connect(self._on_ssmd_batch_finished)
        worker.finished.connect(worker.deleteLater)
        if (page := self._live_ssmd_batch_page()) is not None:
            page.set_busy(True)
        worker.start()

    def _on_ssmd_batch_progress(self, done: int, total: int) -> None:
        if (page := self._live_ssmd_batch_page()) is not None:
            page.set_progress(done, total)

    def _on_ssmd_batch_completed(self, outcomes) -> None:
        self.ssmd_batch_state.outcomes = {outcome.key: outcome for outcome in outcomes}
        if (page := self._live_ssmd_batch_page()) is not None:
            page.show_outcomes()

    def _on_ssmd_batch_finished(self) -> None:
        self._ssmd_batch_worker = None
        if (page := self._live_ssmd_batch_page()) is not None:
            page.set_busy(False)

    # ----- text scale ---------------------------------------------------

    def change_text_scale(self, scale: int) -> None:
        if scale not in TEXT_SCALES:
            raise ValueError(f"Unsupported text scale: {scale}")
        if scale == self.text_scale:
            return
        self.text_scale = scale
        self.settings.setValue(SETTINGS_SCALE_KEY, scale)
        self.settings.sync()
        self._render()

    # ----- language -----------------------------------------------------

    def change_language(self, language: str) -> None:
        if language not in LANGUAGES:
            raise ValueError(f"Unsupported language: {language}")
        if language == self.language:
            return
        self.language = language
        self.settings.setValue(SETTINGS_LANGUAGE_KEY, language)
        self.settings.sync()
        self._render()
        QTimer.singleShot(
            0,
            lambda: self.header.language_buttons[language].setFocus(
                Qt.FocusReason.OtherFocusReason
            ),
        )
