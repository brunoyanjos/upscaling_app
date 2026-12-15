"""Calibration choices: coefficients, descriptions and Oil-wise availability.

The default mode is AUTO: for each registered oil it uses the version recommended
by ``upscaling analyze ssdi selection`` (global or oil-wise). Custom oils, oils
without a recommendation and a missing results file fall back to the global model.

No Qt here.
"""

from __future__ import annotations

from dataclasses import dataclass

from upscaling_app.gui.i18n import tr
from upscaling_app.upscaling.ssdi.model_catalog import MODEL_NAMES, ModelSelection

AUTO = "auto"
OIL_WISE = "jax_oil_wise"
DEFAULT_MODEL = "jax_baseline_all"

# Calibrations kept in the data but not offered in the interface.
# Remove a version from this set to show it again.
HIDDEN_MODELS = {
    "sintef_baseline",  # SINTEF Reference
    "jax_exclude_3016_4662_4665",  # Retained — 7 oils
}

PREDICTIONS_SOURCE = "data/results/ssdi/predictions.xlsx"
SELECTION_SOURCE = "data/results/ssdi/selection/results.xlsx"

MODEL_DESCRIPTIONS = {
    "sintef_baseline": "Original SINTEF reference parameters.",
    "jax_baseline_all": "Global calibration using the full population of 10 oils.",
    "jax_exclude_3016_4662_4665": (
        "Calibration based on the selected population of 7 oils. "
        "Its validation results do not automatically generalize to other oils."
    ),
}

# Short (title, detail) pairs for the model cards. Versions not listed here
# fall back to splitting MODEL_NAMES on " — ".
MODEL_CARD_TEXT = {
    AUTO: ("Automatic", "Best per oil"),
    "sintef_baseline": ("SINTEF", "Reference"),
    "jax_baseline_all": ("Global", "10 oils"),
    "jax_exclude_3016_4662_4665": ("Retained", "7 oils"),
    OIL_WISE: ("Oil-wise", ""),
}

# Thresholds shown in the evidence table if the results file has no criteria.
_DEFAULT_CRITERIA = {
    "min_improvement": 0.15,
    "min_point_wins": 4,
    "max_guard_ratio": 1.10,
}


def card_text(version: str) -> tuple[str, str]:
    """Translated (title, detail) for a model card."""
    if version in MODEL_CARD_TEXT:
        title, detail = MODEL_CARD_TEXT[version]
    else:
        title, _, detail = MODEL_NAMES[version].partition(" — ")
    return tr(title), tr(detail) if detail else ""


@dataclass(frozen=True)
class OilWiseStatus:
    available: bool
    detail: str  # second line of the Oil-wise card
    note: str  # sentence under the model cards


@dataclass(frozen=True)
class EvidenceRow:
    test: str
    subtitle: str
    global_value: str
    oil_wise_value: str
    needs: str
    result: str
    passed: bool


@dataclass(frozen=True)
class Explanation:
    """What the calibration card says about the version in use."""

    version: str  # concrete version actually used
    automatic: bool
    title: str
    text: str
    evidence_title: str = ""
    evidence: tuple[EvidenceRow, ...] = ()
    evidence_note: str = ""  # shown instead of the table when there is none


class CalibrationCatalog:
    def __init__(
        self,
        calibrations: dict[str, tuple[float, float]],
        oil_wise_calibrations: dict[int, tuple[float, float]],
        selection: ModelSelection | None = None,
        *,
        calibration_source: str = PREDICTIONS_SOURCE,
        selection_source: str = SELECTION_SOURCE,
    ) -> None:
        self.calibrations = calibrations
        self.oil_wise_calibrations = oil_wise_calibrations
        self.selection = selection
        # Shown under the coefficients: where the numbers were read from.
        self.calibration_source = calibration_source
        self.selection_source = selection_source

    # ----- versions -----------------------------------------------------

    @property
    def model_names(self) -> dict[str, str]:
        """Models offered in the interface (HIDDEN_MODELS left out)."""
        return {k: v for k, v in MODEL_NAMES.items() if k not in HIDDEN_MODELS}

    @property
    def modes(self) -> list[str]:
        """Choices in the calibration selector: Automatic first."""
        return [AUTO, *self.model_names]

    def name(self, version: str) -> str:
        """Model name as shown to the user (translated when known)."""
        if version == AUTO:
            return tr("Automatic")
        return tr(MODEL_NAMES[version])

    def resolve(self, version: str, oil_id: int | None) -> str:
        """Concrete version used for ``oil_id`` (AUTO picks per oil)."""
        if version != AUTO:
            return version
        decision = self._decision(oil_id)
        if (
            decision is not None
            and decision["recommended_version"] == OIL_WISE
            and oil_id in self.oil_wise_calibrations
        ):
            return OIL_WISE
        return DEFAULT_MODEL

    def _decision(self, oil_id: int | None) -> dict | None:
        if self.selection is None or oil_id is None:
            return None
        return self.selection.decisions.get(oil_id)

    def oil_wise_status(self, oil_id: int | None, oil_label: str) -> OilWiseStatus:
        if oil_id is None:
            return OilWiseStatus(
                False,
                tr("Needs an oil"),
                tr("Select a registered oil to enable the Oil-wise calibration."),
            )
        if oil_id not in self.oil_wise_calibrations:
            return OilWiseStatus(
                False,
                tr("Not for this oil"),
                tr("No persisted Oil-wise calibration is available for this oil."),
            )
        return OilWiseStatus(
            True,
            tr("Oil {oil_id}", oil_id=oil_id),
            tr(
                "Oil-wise calibration available for {oil}. "
                "Coefficients fitted to this oil only.",
                oil=oil_label,
            ),
        )

    def is_selectable(self, version: str, oil_id: int | None) -> bool:
        if version == AUTO:
            return True
        if version in HIDDEN_MODELS:
            return False
        if version == OIL_WISE:
            return oil_id in self.oil_wise_calibrations
        return version in self.calibrations

    def coefficients(self, version: str, oil_id: int | None) -> tuple[float, float]:
        version = self.resolve(version, oil_id)
        if version == OIL_WISE:
            coefficients = self.oil_wise_calibrations.get(oil_id)
            if coefficients is None:
                raise ValueError(tr("Select an oil with an Oil-wise calibration."))
            return coefficients
        if version not in self.calibrations:
            raise ValueError(tr("Calibration not loaded: {version}", version=version))
        return self.calibrations[version]

    def description(self, version: str, oil_label: str) -> str:
        if version == OIL_WISE:
            return tr(
                "Oil-wise calibration for {oil}. Fitted to laboratory data for this "
                "oil; field-scale validity is not established.",
                oil=oil_label,
            )
        description = MODEL_DESCRIPTIONS.get(version, "")
        return tr(description) if description else ""

    # ----- explanation for the calibration card -------------------------

    def explain(self, mode: str, oil_id: int | None, oil_label: str) -> Explanation:
        version = self.resolve(mode, oil_id)
        automatic = mode == AUTO
        title = (
            tr("Oil-wise calibration")
            if version == OIL_WISE
            else tr("Global calibration")
        )
        decision = self._decision(oil_id)

        if not automatic:
            text = tr("Selected manually.") + " " + self.description(version, oil_label)
        elif oil_id is None:
            text = tr(
                "Custom oils have no experiments to compare, "
                "so the global calibration is used."
            )
        elif decision is None:
            text = tr(
                "No validation results for this oil yet, "
                "so the global calibration is used."
            )
        elif version == OIL_WISE:
            text = tr(
                "Best for {oil}: {improvement} lower error than the global model when "
                "predicting the larger nozzle and gas experiments.",
                oil=oil_label,
                improvement=f"{decision['primary_improvement']:.0%}",
            )
        elif not decision["passes_improvement"] or not decision["passes_point_wins"]:
            text = tr(
                "Best for {oil}: the oil-wise fit was not clearly better than the "
                "global model when predicting the larger nozzle and gas experiments.",
                oil=oil_label,
            )
        else:
            text = tr(
                "Best for {oil}: the oil-wise fit was less reliable than the global "
                "model when the dispersant treatment changes.",
                oil=oil_label,
            )

        if decision is None:
            if oil_id is None:
                note = tr(
                    "Custom oils always use the global calibration: there are no "
                    "experiments of the oil to validate an oil-wise fit."
                )
            elif self.selection is None:
                note = tr(
                    "Run “upscaling analyze ssdi selection” to compute the automatic "
                    "choice. Until then the global calibration is used."
                )
            else:
                note = tr("This oil is not in the validation results.")
            return Explanation(version, automatic, title, text, evidence_note=note)

        recommended = decision["recommended_version"]
        evidence_title = (
            tr("Why Oil-wise for this oil")
            if recommended == OIL_WISE
            else tr("Why Global for this oil")
        )
        return Explanation(
            version,
            automatic,
            title,
            text,
            evidence_title=evidence_title,
            evidence=self._evidence(decision),
        )

    def _evidence(self, decision: dict) -> tuple[EvidenceRow, ...]:
        criteria = {**_DEFAULT_CRITERIA, **(self.selection.criteria or {})}
        points = int(decision["primary_points"])
        wins = int(decision["primary_point_wins"])
        improvement = float(decision["primary_improvement"])
        ratio = float(decision["guard_ratio"])

        if improvement >= 0:
            improvement_text = tr("{value} lower", value=f"{improvement:.0%}")
        else:
            improvement_text = tr("{value} higher", value=f"{-improvement:.0%}")

        return (
            EvidenceRow(
                tr("Larger nozzle and gas"),
                tr("{count} held-out experiments", count=points),
                f"{decision['primary_log_rmse_global']:.2f}",
                f"{decision['primary_log_rmse_oil_wise']:.2f}",
                tr("≥ {value} lower error", value=f"{criteria['min_improvement']:.0%}"),
                improvement_text,
                bool(decision["passes_improvement"]),
            ),
            EvidenceRow(
                tr("Closer predictions"),
                tr("Same {count} experiments", count=points),
                tr("{wins} of {total}", wins=points - wins, total=points),
                tr("{wins} of {total}", wins=wins, total=points),
                tr(
                    "≥ {wins} of {total}",
                    wins=int(criteria["min_point_wins"]),
                    total=points,
                ),
                tr("{wins} of {total}", wins=wins, total=points),
                bool(decision["passes_point_wins"]),
            ),
            EvidenceRow(
                tr("Treatment changes"),
                tr(
                    "{count} held-out experiments",
                    count=int(decision.get("guard_points", 9)),
                ),
                f"{decision['guard_log_rmse_global']:.2f}",
                f"{decision['guard_log_rmse_oil_wise']:.2f}",
                tr("≤ {value}× global", value=f"{criteria['max_guard_ratio']:.2f}"),
                f"{ratio:.2f}×",
                bool(decision["passes_guard"]),
            ),
        )
