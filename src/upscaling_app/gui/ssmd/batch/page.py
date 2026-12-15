"""SSMD batch page: shared conditions + run panel on top, stability, oils table."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QBoxLayout, QFileDialog, QFrame, QScrollArea, QWidget

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.batch.run_panel import RunPanel
from upscaling_app.gui.ssdi.batch.stability_card import BatchStabilityCard
from upscaling_app.gui.ssdi.oil_catalog import OilCatalog
from upscaling_app.gui.ssmd.batch.model import (
    SSMDBatchState,
    export_frame,
    plan_batch,
    ready_count,
    shared_error,
)
from upscaling_app.gui.ssmd.batch.oils_table import SSMDOilsTableCard
from upscaling_app.gui.ssmd.batch.shared_card import SSMDSharedCard
from upscaling_app.gui.widgets import Ui, vbox

PANEL_WIDTH = 380
SHARED_MIN_WIDTH = 700


class SSMDBatchPage(QWidget):
    run_requested = Signal(object)  # list[SSMDRowJob]

    def __init__(
        self,
        ui: Ui,
        oils: OilCatalog,
        state: SSMDBatchState,
        service=None,
        ssmd_catalog=None,
        f95=None,
    ) -> None:
        super().__init__()
        self.setObjectName("body")
        self._ui = ui
        self._service = service
        self._f95 = f95
        self._state = state
        self._busy = False

        outer = vbox(0, parent=self)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        outer.addWidget(area)

        content = QWidget()
        content.setObjectName("scrollContent")
        layout = vbox(ui.space("lg") + ui.space("xs"), parent=content)
        margin = ui.space("xxl") + ui.space("sm")
        layout.setContentsMargins(margin, ui.space("sm"), margin, margin)
        area.setWidget(content)

        self.top = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.top.setContentsMargins(0, 0, 0, 0)
        self.top.setSpacing(ui.space("xl"))
        self.shared = SSMDSharedCard(ui, state, ssmd_catalog)
        self.shared.changed.connect(self._on_shared_changed)
        self.panel = RunPanel(
            ui,
            note=tr(
                "Exports one row per oil: inputs, calibrations used, untreated D50, dR, "
                "SSMD D50 and status."
            ),
        )
        self.panel.run_requested.connect(self._run)
        self.panel.export_requested.connect(self._export)
        self.top.addWidget(self.shared, 1, Qt.AlignmentFlag.AlignTop)
        self.top.addWidget(self.panel, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(self.top)

        self.stability = BatchStabilityCard(
            ui,
            f95,
            state,
            on_text=tr(
                "Applied to every row with the SSMD mechanism: dmax = 3.3 × dP and the "
                "F95 selected for SSMD."
            ),
            off_text=tr("Off. The D50 shown is the SSMD prediction."),
            helper_text=tr(
                "Automatic uses the laboratory selection for each oil. "
                "Custom oils never get an oil-specific F95."
            ),
        )
        self.stability.changed.connect(self._on_shared_changed)
        layout.addWidget(self.stability)

        self.table = SSMDOilsTableCard(ui, oils, state, service, f95)
        self.table.changed.connect(self._refresh_panel)
        self.stability.toggled.connect(lambda _on: self.table.rebuild())
        layout.addWidget(self.table)
        layout.addStretch()

        if service is None:
            self.panel.show_message(tr("SSMD calibrations are not loaded."))
        self._refresh_panel()

    # ----- layout -------------------------------------------------------

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        ui = self._ui
        wide = self.width() >= ui.px(SHARED_MIN_WIDTH + PANEL_WIDTH) + 2 * ui.space("xxl")
        self.top.setDirection(QBoxLayout.Direction.LeftToRight if wide else QBoxLayout.Direction.TopToBottom)
        if wide:
            self.panel.setFixedWidth(ui.px(PANEL_WIDTH))
        else:
            self.panel.setMinimumWidth(0)
            self.panel.setMaximumWidth(16777215)

    # ----- state --------------------------------------------------------

    def _on_shared_changed(self) -> None:
        self._state.outcomes = {}
        self._refresh_panel()

    def _refresh_panel(self) -> None:
        state = self._state
        self.table.refresh()
        if self._busy:
            return
        error = shared_error(state)
        if self._service is None:
            error = tr("SSMD calibrations are not loaded.")
        self.panel.update_state(
            error,
            ready_count(state, self._f95),
            len(state.rows),
            any(outcome.status == "ok" for outcome in state.outcomes.values()),
        )

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.shared.setEnabled(not busy)
        self.stability.setEnabled(not busy)
        self.table.set_editable(not busy)
        if busy:
            self.panel.set_busy(True)
        else:
            self._refresh_panel()

    def set_progress(self, done: int, total: int) -> None:
        self.panel.set_progress(done, total)

    def show_outcomes(self) -> None:
        self.table.refresh()

    # ----- actions ------------------------------------------------------

    def _run(self) -> None:
        if self._busy or self._service is None or shared_error(self._state) is not None:
            return
        self.run_requested.emit(plan_batch(self._state, self._f95))

    def _export(self, kind: str) -> None:
        if kind == "xlsx":
            file_filter = tr("Excel workbook (*.xlsx)")
            default = "ssmd_batch.xlsx"
        else:
            file_filter = tr("CSV file (*.csv)")
            default = "ssmd_batch.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Export results"), default, file_filter)
        if not path:
            return
        if not path.lower().endswith(f".{kind}"):
            path += f".{kind}"
        self.save(path, kind)

    def save(self, path: str, kind: str) -> None:
        frame = export_frame(self._state)
        try:
            if kind == "xlsx":
                frame.to_excel(path, index=False)
            else:
                frame.to_csv(path, index=False)
        except ImportError:
            self.panel.show_message(tr("Excel export needs the openpyxl package. Use CSV instead."))
        except OSError as error:
            self.panel.show_message(tr("Could not save the file: {error}", error=error))
        else:
            self.panel.show_message("")
            self.panel.note.setText(tr("Saved to {name}.", name=Path(path).name))
