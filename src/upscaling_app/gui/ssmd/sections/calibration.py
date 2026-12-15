"""Step 2 — the two persisted calibrations behind an SSMD prediction.

Read-only: the untreated jet uses the automatic SSDI A/B choice, the water-jet
reduction uses the automatic SSMD choice. The laboratory selection currently
keeps the global C·D fit for every oil, so there is nothing to choose here.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QWidget

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.calibration_catalog import card_text
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import (
    MetricTile,
    SectionCard,
    Ui,
    hbox,
    set_style_property,
    short_source,
    vbox,
)
from upscaling_app.upscaling.ssmd.versions import OIL_WISE_FACTOR_VERSION


def ssmd_model_name(version: str) -> str:
    return tr("Oil-wise k") if version == OIL_WISE_FACTOR_VERSION else tr("Global C·D")


def ab_model_name(version: str) -> str:
    return f"{tr('Automatic')} · {card_text(version)[0]}"


def selection_summary(catalog) -> tuple[int, int, int]:
    """(oils tested, oils using Oil-wise, oils where Oil-wise had a higher error)."""
    decisions = list(catalog.decisions.values()) if catalog is not None else []
    chosen = sum(d.recommended_version == OIL_WISE_FACTOR_VERSION for d in decisions)
    worse = sum(d.primary_log_rmse_oil_wise > d.primary_log_rmse_global for d in decisions)
    return len(decisions), chosen, worse


def selection_note(catalog) -> str:
    total, chosen, worse = selection_summary(catalog)
    if total == 0:
        return tr("Oil-wise factors have not been tested; every oil uses the global fit.")
    if chosen == 0:
        return tr(
            "Oil-wise factors were tested and not chosen for any oil: on held-out "
            "experiments they had a higher error than the global fit for {worse} of {total} oils.",
            worse=worse,
            total=total,
        )
    return tr(
        "An oil-wise factor is used for {chosen} of {total} oils; the others use the global fit.",
        chosen=chosen,
        total=total,
    )


class _ChainRow(QWidget):
    def __init__(self, ui: Ui, title: str, subtitle: str) -> None:
        super().__init__()
        row = hbox(ui.space("md"), parent=self)
        pad = ui.space("lg")
        row.setContentsMargins(pad, ui.space("md"), pad, ui.space("md"))
        text = vbox(2)
        text.addWidget(ui.label(title, "cellTitle", wrap=True))
        self.subtitle = ui.label(subtitle, "cellSub", wrap=True)
        text.addWidget(self.subtitle)
        row.addLayout(text, 1)
        self.value = ui.label("—", "chainValue")
        self.value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.value, 0, Qt.AlignmentFlag.AlignVCenter)


class SSMDCalibrationSection(SectionCard):
    def __init__(self, ui: Ui, service, catalog) -> None:
        """``service``: SSMDFieldService (or None); ``catalog``: SSMDModelCatalog."""
        _total, chosen, _worse = selection_summary(catalog)
        subtitle = (
            tr("Chosen automatically for each oil. Nothing is fitted here.")
            if chosen
            else tr("The same calibration is used for every oil. Nothing is fitted here.")
        )
        super().__init__(ui, tr("Calibration model"), subtitle, step=2)
        self._ui = ui
        self._service = service
        self._catalog = catalog

        chain = QFrame()
        chain.setObjectName("chainBox")
        rows = vbox(0, parent=chain)
        self.ab_row = _ChainRow(
            ui,
            tr("Untreated jet · D50 before the water jet"),
            tr("SSDI calibration for untreated oil, as on the SSDI page"),
        )
        rows.addWidget(self.ab_row)
        divider = QFrame()
        divider.setObjectName("rowDivider")
        divider.setFixedHeight(1)
        rows.addWidget(divider)
        self.ssmd_row = _ChainRow(ui, tr("Water jet · reduction factor dR"), "")
        set_style_property(self.ssmd_row.value, "accent", True)
        rows.addWidget(self.ssmd_row)
        self.body.addWidget(chain)

        tiles = hbox(ui.space("md"))
        self.c_tile = MetricTile(ui, tr("Coefficient C"))
        self.d_tile = MetricTile(ui, tr("Coefficient D"))
        self.k_tile = MetricTile(ui, tr("Oil factor k"))
        for tile in (self.c_tile, self.d_tile, self.k_tile):
            tiles.addWidget(tile, 1)
        self.body.addLayout(tiles)

        note = QFrame()
        note.setObjectName("noteBox")
        note_row = hbox(ui.space("sm") + 2, parent=note)
        pad = ui.space("md")
        note_row.setContentsMargins(pad + 2, pad, pad + 2, pad)
        note_row.addWidget(ui.icon_label("info", 14, COLORS["text_muted"], 2.0), 0, Qt.AlignmentFlag.AlignTop)
        self.note = ui.label(selection_note(catalog), "noteText", wrap=True)
        note_row.addWidget(self.note, 1)
        self.body.addWidget(note)

        self.problem = ui.label("", "note", wrap=True)
        self.problem.hide()
        self.body.addWidget(self.problem)

        footer = hbox(ui.space("sm"))
        footer.addWidget(ui.icon_label("file", 14, COLORS["text_muted"]))
        self.source_label = ui.label("", "sourcePath", wrap=True)
        self.source_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(self.source_label, 1)
        self.body.addLayout(footer)

        self.summary = ""

    def refresh(self, oil_id: int | None) -> None:
        """Show the models and coefficients an SSMD prediction for this oil uses."""
        if self._service is None:
            self.summary = tr("Not loaded")
            self.problem.setText(
                tr("SSMD calibrations are not loaded.") + " " + tr(SSMD_REGENERATE_HINT)
            )
            self.problem.show()
            return
        try:
            models = self._service.resolve_models(oil_id=oil_id)
        except ValueError as error:
            self.summary = tr("Check settings")
            self.problem.setText(str(error))
            self.problem.show()
            return
        self.problem.hide()

        ab, ssmd = models.ab, models.ssmd
        self.ab_row.value.setText(ab_model_name(ab.model_version))
        oil_wise = ssmd.model_version == OIL_WISE_FACTOR_VERSION
        self.ssmd_row.value.setText(ssmd_model_name(ssmd.model_version))
        self.ssmd_row.subtitle.setText(
            tr("Oil-wise factor for this oil") if oil_wise else tr("One global fit of C and D for every oil")
        )
        self.c_tile.setVisible(not oil_wise)
        self.d_tile.setVisible(not oil_wise)
        self.k_tile.setVisible(oil_wise)
        if oil_wise:
            self.k_tile.value.setText(f"{ssmd.k_coef:.6f}")
        else:
            self.c_tile.value.setText(f"{ssmd.c_coef:.6f}")
            self.d_tile.value.setText(f"{ssmd.d_coef:.6f}")
        self.source_label.setText(short_source(ssmd.calibration_source))
        self.source_label.setToolTip(ssmd.calibration_source)
        self.summary = ssmd_model_name(ssmd.model_version)


SSMD_REGENERATE_HINT = (
    "Run 'upscaling ssmd global', 'upscaling ssmd oil-wise' and "
    "'upscaling database bundle', then restart the app."
)
