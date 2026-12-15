"""Right-hand panel of the batch page: readiness, Run and Export."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.sections.prediction_panel import ListRow
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import Ui, hbox, vbox


class RunPanel(QFrame):
    run_requested = Signal()
    export_requested = Signal(str)  # "csv" or "xlsx"

    def __init__(self, ui: Ui, *, note: str | None = None) -> None:
        """``note``: what the export holds (SSDI batch text by default)."""
        super().__init__()
        self.setObjectName("card")
        self._ui = ui
        self._ready = 0

        layout = vbox(ui.space("lg") + ui.space("xs"), parent=self)
        margin = ui.space("xl")
        layout.setContentsMargins(margin, margin, margin, margin)

        heading = vbox(ui.space("xs"))
        heading.addWidget(ui.label(tr("Run batch"), "cardTitle", wrap=True))
        heading.addWidget(
            ui.label(
                tr("Oils with missing inputs are skipped and marked in the table."),
                "cardSubtitle",
                wrap=True,
            )
        )
        layout.addLayout(heading)

        checklist = vbox(0)
        self.shared_row = ListRow(ui, tr("Shared conditions"), step=1)
        self.oils_row = ListRow(ui, tr("Oils ready"), step=2)
        checklist.addWidget(self.shared_row)
        checklist.addWidget(self.oils_row)
        layout.addLayout(checklist)

        self.message = ui.label("", "predictionError", wrap=True)
        self.message.hide()
        layout.addWidget(self.message)

        self.run_button = QPushButton()
        self.run_button.setObjectName("primaryButton")
        self.run_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_button.setMinimumHeight(ui.space("huge"))
        self.run_button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.run_button.setIcon(icons.icon("arrow_right", ui.px(18), "#FFFFFF", 2.0))
        self.run_button.setIconSize(QSize(ui.px(18), ui.px(18)))
        self.run_button.clicked.connect(self.run_requested.emit)
        layout.addWidget(self.run_button)

        exports = hbox(ui.space("md") - 2)
        self.export_buttons: dict[str, QPushButton] = {}
        for kind, text in (("csv", tr("Export CSV")), ("xlsx", tr("Export Excel"))):
            button = QPushButton(text)
            button.setObjectName("secondaryButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(ui.px(40))
            button.setIcon(icons.icon("download", ui.px(16), COLORS["text_secondary"], 2.0))
            button.setIconSize(QSize(ui.px(16), ui.px(16)))
            button.clicked.connect(lambda _checked=False, value=kind: self.export_requested.emit(value))
            exports.addWidget(button, 1)
            self.export_buttons[kind] = button
        layout.addLayout(exports)

        self.note = ui.label(
            note or tr("Exports one row per oil: inputs, D50, D50/D and status."), "helperText", wrap=True
        )
        layout.addWidget(self.note)

    def update_state(
        self,
        shared_error: str | None,
        ready: int,
        total: int,
        has_results: bool,
    ) -> None:
        self._ready = ready
        self.shared_row.set_status(
            shared_error is None, tr("Complete") if shared_error is None else tr("Check values")
        )
        self.oils_row.set_status(
            total > 0 and ready == total, tr("{filled} of {total}", filled=ready, total=total)
        )
        self.message.setText(shared_error or "")
        self.message.setVisible(shared_error is not None)

        if ready == 1:
            self.run_button.setText(tr("Run 1 oil"))
        else:
            self.run_button.setText(tr("Run {count} oils", count=ready))
        self.run_button.setEnabled(shared_error is None and ready > 0)
        for button in self.export_buttons.values():
            button.setEnabled(has_results)

    def set_busy(self, busy: bool) -> None:
        if busy:
            self.run_button.setEnabled(False)
            self.run_button.setText(tr("Calculating…"))
        for button in self.export_buttons.values():
            button.setEnabled(not busy and button.isEnabled())

    def set_progress(self, done: int, total: int) -> None:
        self.run_button.setText(tr("Calculating {done} of {total}…", done=done, total=total))

    def show_message(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))
