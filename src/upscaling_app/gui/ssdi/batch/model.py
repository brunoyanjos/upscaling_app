"""Batch prediction: several oils under shared calibration and release conditions.

Pure Python (no Qt). The page edits a ``BatchState``; ``run_batch`` turns it
into one ``RowOutcome`` per oil; ``export_frame`` builds the table to save.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Callable

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.calibration_catalog import (
    AUTO,
    OIL_WISE,
    CalibrationCatalog,
)
from upscaling_app.gui.ssdi.oil_catalog import OilCatalog
from upscaling_app.gui.ssdi import stability as stability_logic
from upscaling_app.gui.ssdi.stability import StabilitySettings
from upscaling_app.gui.ssdi.scenario import (
    LAB_NOZZLE_RANGE_MM,
    RELEASE_KEYS,
    DEFAULT_FIELD_VALUES,
    check_release,
    parse_number,
    read_scenario,
)
from upscaling_app.upscaling.ssdi.field_stability import evaluate_field_stability

ROW_FIELDS = ("density", "viscosity", "ift")
_ROW_TO_FORM = {"density": "oil_density", "viscosity": "oil_viscosity", "ift": "ift"}
_ROW_LABELS = {"density": "density", "viscosity": "viscosity", "ift": "IFT"}

_ids = itertools.count(1)


@dataclass
class BatchRow:
    """One oil in the batch. Values are the text typed in the table."""

    oil_id: int | None  # None for a custom oil
    name: str
    density: str = ""
    viscosity: str = ""
    ift: str = ""
    treatment: str = "untreated"  # droplet stability: "untreated" or "ssdi"
    key: int = field(default_factory=lambda: next(_ids))

    @property
    def registered(self) -> bool:
        return self.oil_id is not None

    def missing(self) -> list[str]:
        """Labels of the properties that are empty or not a positive number."""
        out = []
        for name in ROW_FIELDS:
            value = parse_number(getattr(self, name))
            if value is None or value <= 0:
                out.append(_ROW_LABELS[name])
        return out


@dataclass(frozen=True)
class RowOutcome:
    key: int
    status: str  # "ok", "skipped" or "error"
    message: str = ""
    result: dict | None = None
    scenario: dict | None = None
    a: float | None = None
    b: float | None = None
    version: str | None = None  # concrete calibration used
    stability: object | None = None  # FieldStabilityResult when the correction ran

    @property
    def d50_final_m(self) -> float | None:
        if self.result is None:
            return None
        if self.stability is not None:
            return self.stability.correction.d50_corrected
        return self.result["d50_m"]


@dataclass
class BatchState:
    values: dict[str, str] = field(
        default_factory=lambda: {k: DEFAULT_FIELD_VALUES[k] for k in RELEASE_KEYS}
    )
    selected_model: str = AUTO
    rows: list[BatchRow] = field(default_factory=list)
    # Outcomes of the last run, by row key; cleared whenever an input changes.
    outcomes: dict[int, RowOutcome] = field(default_factory=dict)
    custom_count: int = 0
    # Droplet-stability correction for every row (each row has its treatment).
    stability: StabilitySettings = field(default_factory=StabilitySettings)


# ----- building rows -----------------------------------------------------


def registered_row(catalog: OilCatalog, oil_id: int) -> BatchRow:
    """New row for a registered oil: density from the registry, IFT from the
    untreated laboratory reference when there is one, viscosity left to the user
    (it depends on the release temperature)."""
    reference = catalog.ift_reference(oil_id, "untreated")
    return BatchRow(
        oil_id=oil_id,
        name=catalog.label(oil_id),
        density=catalog.density_text(oil_id),
        ift=f"{reference.value_mnm:.6g}" if reference.available else "",
    )


def custom_row(state: BatchState) -> BatchRow:
    state.custom_count += 1
    return BatchRow(oil_id=None, name=tr("Custom oil {number}", number=state.custom_count))


# ----- readiness ---------------------------------------------------------


def shared_error(state: BatchState) -> str | None:
    """Message for invalid shared conditions, or None when they are fine."""
    try:
        check_release(state.values)
        if state.stability.enabled:
            stability_logic.read_water(state.stability.water)
    except ValueError as error:
        return str(error)
    return None


def row_problem(
    row: BatchRow, state: BatchState, calibrations: CalibrationCatalog, f95=None
) -> str | None:
    """Why this row cannot run (translated), or None when it is ready.

    ``f95`` is the F95 catalogue, needed when the stability correction is on.
    """
    missing = row.missing()
    if missing:
        return tr("Missing {fields}", fields=", ".join(tr(name) for name in missing))
    if state.selected_model == OIL_WISE and not calibrations.is_selectable(OIL_WISE, row.oil_id):
        return tr("No Oil-wise calibration")
    if state.stability.enabled:
        if f95 is None:
            return tr("No F95 catalogue")
        if not stability_logic.mode_available(f95, state.stability.f95_mode, row.oil_id):
            return tr("No oil-specific F95")
    return None


def ready_count(state: BatchState, calibrations: CalibrationCatalog, f95=None) -> int:
    return sum(row_problem(row, state, calibrations, f95) is None for row in state.rows)


def row_f95(state: BatchState, row: BatchRow, f95):
    """F95Choice this row would use, or None (correction off or unavailable)."""
    if not state.stability.enabled or f95 is None:
        return None
    settings = StabilitySettings(
        enabled=True, treatment=row.treatment, f95_mode=state.stability.f95_mode
    )
    try:
        return stability_logic.resolve_f95(f95, settings, row.oil_id)
    except ValueError:
        return None


def nozzle_extrapolated(state: BatchState) -> bool:
    diameter = parse_number(state.values.get("nozzle_diameter", ""))
    low, high = LAB_NOZZLE_RANGE_MM
    return diameter is not None and not low <= diameter <= high


# ----- running -----------------------------------------------------------


@dataclass(frozen=True)
class RowJob:
    key: int
    problem: str | None
    values: dict[str, str]
    a: float | None
    b: float | None
    version: str | None = None
    # (F95Choice, water density kg/m³, water viscosity Pa·s) or None.
    stability: tuple | None = None


def plan_batch(state: BatchState, calibrations: CalibrationCatalog, f95=None) -> list[RowJob]:
    """Freeze everything a run needs, so the worker never reads live state."""
    water = None
    if state.stability.enabled and f95 is not None:
        try:
            water = stability_logic.read_water(state.stability.water)
        except ValueError:
            water = None  # shared_error stops the run before this matters
    jobs = []
    for row in state.rows:
        problem = row_problem(row, state, calibrations, f95)
        a = b = None
        version = calibrations.resolve(state.selected_model, row.oil_id)
        if problem is None:
            a, b = calibrations.coefficients(state.selected_model, row.oil_id)
        values = dict(state.values)
        for name in ROW_FIELDS:
            values[_ROW_TO_FORM[name]] = getattr(row, name)
        stability = None
        if problem is None and water is not None:
            choice = row_f95(state, row, f95)
            if choice is not None:
                stability = (choice, *water)
        jobs.append(RowJob(row.key, problem, values, a, b, version, stability))
    return jobs


def run_jobs(
    jobs: list[RowJob],
    predict: Callable[..., dict],
    progress: Callable[[int, int], None] | None = None,
) -> list[RowOutcome]:
    outcomes = []
    for index, job in enumerate(jobs, start=1):
        if job.problem is not None:
            outcomes.append(RowOutcome(job.key, "skipped", job.problem))
        else:
            try:
                scenario = read_scenario(job.values)
                result = predict(scenario=scenario, a=job.a, b=job.b)
                stability = None
                if job.stability is not None:
                    choice, water_density, water_viscosity = job.stability
                    stability = evaluate_field_stability(
                        prediction=result,
                        scenario=scenario,
                        calibration=choice,
                        water_density=water_density,
                        water_viscosity=water_viscosity,
                    )
            except Exception as error:  # noqa: BLE001 - shown on the row
                outcomes.append(RowOutcome(job.key, "error", str(error)))
            else:
                outcomes.append(
                    RowOutcome(
                        job.key, "ok", "", result, scenario, job.a, job.b, job.version, stability
                    )
                )
        if progress is not None:
            progress(index, len(jobs))
    return outcomes


# ----- export ------------------------------------------------------------


def export_frame(state: BatchState, calibrations: CalibrationCatalog):
    """One row per oil: inputs, shared conditions, calibration and results."""
    import pandas as pd

    shared = state.values
    settings = state.stability
    records = []
    for row in state.rows:
        outcome = state.outcomes.get(row.key)
        result = outcome.result if outcome and outcome.result else {}
        stability = outcome.stability if outcome else None
        correction = stability.correction if stability is not None else None
        records.append(
            {
                "oil_id": row.oil_id,
                "oil_name": row.name,
                "oil_density_kg_m3": parse_number(row.density),
                "oil_viscosity_mPa_s": parse_number(row.viscosity),
                "ift_mN_m": parse_number(row.ift),
                "nozzle_diameter_mm": parse_number(shared.get("nozzle_diameter", "")),
                "oil_flow_m3_day": parse_number(shared.get("oil_flow", "")),
                "gor_m3_m3": parse_number(shared.get("gor", "")),
                "gas_density_kg_m3": parse_number(shared.get("gas_density", "")),
                "calibration_mode": state.selected_model,
                "calibration_used": outcome.version if outcome else None,
                "a_coef": outcome.a if outcome else None,
                "b_coef": outcome.b if outcome else None,
                "d50_mm": result["d50_m"] * 1e3 if result else None,
                "d50_over_d": result.get("d50_over_d"),
                "reynolds": result.get("reynolds"),
                "weber": result.get("weber"),
                "capillary": result.get("capillary"),
                "stability_correction": settings.enabled,
                "treatment": stability_logic.MECHANISMS[row.treatment] if settings.enabled else None,
                "f95_mode": settings.f95_mode if settings.enabled else None,
                "f95": correction.f95 if correction else None,
                "f95_model": stability.calibration.model if stability is not None else None,
                "water_density_kg_m3": parse_number(settings.water.get("water_density", ""))
                if settings.enabled
                else None,
                "water_viscosity_mPa_s": parse_number(settings.water.get("water_viscosity", ""))
                if settings.enabled
                else None,
                "max_stable_diameter_mm": stability.physical.maximum_stable_diameter * 1e3
                if stability is not None
                else None,
                "d50_limit_mm": correction.d50_limit * 1e3 if correction else None,
                "stability_ratio": correction.stability_ratio if correction else None,
                "stability_limited": correction.correction_applied if correction else None,
                "d50_final_mm": outcome.d50_final_m * 1e3 if outcome and outcome.result else None,
                "status": outcome.status if outcome else "not_run",
                "message": outcome.message if outcome else "",
            }
        )
    return pd.DataFrame.from_records(records)
