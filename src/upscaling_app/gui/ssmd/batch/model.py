"""SSMD batch: several oils under the same release and water jet.

Pure Python (no Qt). Rows are the SSDI batch rows (oil, density, viscosity,
untreated IFT); ``plan_batch`` freezes one ``SSMDFieldRequest`` per ready row,
``run_jobs`` calls the SSMD field service and ``export_frame`` builds the table
to save.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi import stability as stability_logic
from upscaling_app.gui.ssdi.batch.model import ROW_FIELDS, BatchRow, custom_row, registered_row
from upscaling_app.gui.ssdi.scenario import RELEASE_KEYS, check_release, parse_number
from upscaling_app.gui.ssdi.stability import StabilitySettings
from upscaling_app.gui.ssmd import scenario as logic
from upscaling_app.gui.ssmd.state import SSMD_TREATMENT
from upscaling_app.upscaling.ssmd.field_service import SSMDFieldRequest
from upscaling_app.upscaling.ssmd.field_service import StabilitySettings as ServiceStability

__all__ = [
    "SSMDBatchState",
    "SSMDRowJob",
    "SSMDRowOutcome",
    "custom_row",
    "export_frame",
    "plan_batch",
    "ready_count",
    "registered_row",
    "row_problem",
    "run_jobs",
    "shared_applicability",
    "shared_error",
]

_ROW_TO_FORM = {"density": "oil_density", "viscosity": "oil_viscosity", "ift": "ift"}
SHARED_KEYS = (*RELEASE_KEYS, *logic.WATER_KEYS)


@dataclass(frozen=True)
class SSMDRowOutcome:
    key: int
    status: str  # "ok", "skipped" or "error"
    message: str = ""
    result: object | None = None  # SSMDFieldResult

    @property
    def d50_final_m(self) -> float | None:
        return None if self.result is None else self.result.final_d50_m


@dataclass
class SSMDBatchState:
    values: dict[str, str] = field(
        default_factory=lambda: {key: logic.DEFAULT_FIELD_VALUES[key] for key in SHARED_KEYS}
    )
    water_input: str = logic.WATER_BY_RATIO
    rows: list[BatchRow] = field(default_factory=list)
    # Outcomes of the last run, by row key; cleared whenever an input changes.
    outcomes: dict[int, SSMDRowOutcome] = field(default_factory=dict)
    custom_count: int = 0
    # Droplet-stability cap for every row, always with the SSMD mechanism.
    stability: StabilitySettings = field(
        default_factory=lambda: StabilitySettings(treatment=SSMD_TREATMENT)
    )


# ----- readiness ---------------------------------------------------------


def _check_water(state: SSMDBatchState) -> None:
    values = state.values
    for key, label in (
        ("water_nozzle_diameter", "water-jet nozzle diameter"),
        ("water_ratio" if state.water_input == logic.WATER_BY_RATIO else "water_flow",
         "water-to-oil ratio" if state.water_input == logic.WATER_BY_RATIO else "water flow rate"),
    ):
        value = parse_number(values.get(key, ""))
        if value is None or value <= 0:
            raise ValueError(tr("Enter a valid value for {label}.", label=tr(label)))


def shared_error(state: SSMDBatchState) -> str | None:
    """Message for invalid shared conditions, or None when they are fine."""
    try:
        check_release(state.values)
        _check_water(state)
        if state.stability.enabled:
            stability_logic.read_water(state.stability.water)
    except ValueError as error:
        return str(error)
    return None


def row_problem(row: BatchRow, state: SSMDBatchState, f95=None) -> str | None:
    """Why this row cannot run (translated), or None when it is ready."""
    missing = row.missing()
    if missing:
        return tr("Missing {fields}", fields=", ".join(tr(name) for name in missing))
    if state.stability.enabled:
        if f95 is None:
            return tr("No F95 catalogue")
        if not stability_logic.mode_available(f95, state.stability.f95_mode, row.oil_id):
            return tr("No oil-specific F95")
    return None


def ready_count(state: SSMDBatchState, f95=None) -> int:
    return sum(row_problem(row, state, f95) is None for row in state.rows)


def row_f95(state: SSMDBatchState, row: BatchRow, f95):
    """F95Choice this row would use, or None (cap off or unavailable)."""
    if not state.stability.enabled or f95 is None:
        return None
    try:
        return stability_logic.resolve_f95(f95, state.stability, row.oil_id)
    except ValueError:
        return None


def shared_applicability(state: SSMDBatchState):
    """Laboratory-range note for the shared nozzles and ratio, or None if incomplete."""
    values = dict(state.values)
    # Placeholder oil properties: the note only depends on the shared inputs.
    values.update(oil_density="900", oil_viscosity="10", ift="20")
    try:
        return logic.applicability(logic.read_scenario(values, state.water_input))
    except ValueError:
        return None


# ----- running -----------------------------------------------------------


@dataclass(frozen=True)
class SSMDRowJob:
    key: int
    problem: str | None
    request: SSMDFieldRequest | None


def plan_batch(state: SSMDBatchState, f95=None) -> list[SSMDRowJob]:
    """Freeze everything a run needs, so the worker never reads live state."""
    stability = None
    if state.stability.enabled and f95 is not None:
        try:
            density, viscosity = stability_logic.read_water(state.stability.water)
        except ValueError:
            density = None  # shared_error stops the run before this matters
        if density is not None:
            stability = ServiceStability(
                mode=state.stability.f95_mode,
                water_density=density,
                water_viscosity=viscosity,
                gravity=stability_logic.GRAVITY,
            )
    jobs = []
    for row in state.rows:
        problem = row_problem(row, state, f95)
        request = None
        if problem is None:
            values = dict(state.values)
            for name in ROW_FIELDS:
                values[_ROW_TO_FORM[name]] = getattr(row, name)
            try:
                scenario = logic.read_scenario(values, state.water_input)
            except ValueError as error:
                problem = str(error)
            else:
                request = SSMDFieldRequest(scenario, oil_id=row.oil_id, stability=stability)
        jobs.append(SSMDRowJob(row.key, problem, request))
    return jobs


def run_jobs(
    service,
    jobs: list[SSMDRowJob],
    progress: Callable[[int, int], None] | None = None,
) -> list[SSMDRowOutcome]:
    outcomes = []
    for index, job in enumerate(jobs, start=1):
        if job.request is None:
            outcomes.append(SSMDRowOutcome(job.key, "skipped", job.problem or ""))
        else:
            try:
                result = service.predict(job.request)
            except Exception as error:  # noqa: BLE001 - shown on the row
                outcomes.append(SSMDRowOutcome(job.key, "error", str(error)))
            else:
                outcomes.append(SSMDRowOutcome(job.key, "ok", "", result))
        if progress is not None:
            progress(index, len(jobs))
    return outcomes


# ----- export ------------------------------------------------------------


def export_frame(state: SSMDBatchState):
    """One row per oil: inputs, shared conditions, calibrations and results."""
    import pandas as pd

    shared = state.values
    settings = state.stability
    flow_day = logic.water_flow_day(shared, state.water_input)
    ratio = logic.water_ratio(shared, state.water_input)
    records = []
    for row in state.rows:
        outcome = state.outcomes.get(row.key)
        result = outcome.result if outcome is not None else None
        raw = result.prediction if result is not None else {}
        models = result.models if result is not None else None
        stability = result.stability if result is not None else None
        correction = stability.correction if stability is not None else None
        records.append(
            {
                "oil_id": row.oil_id,
                "oil_name": row.name,
                "oil_density_kg_m3": parse_number(row.density),
                "oil_viscosity_mPa_s": parse_number(row.viscosity),
                "ift_untreated_mN_m": parse_number(row.ift),
                "nozzle_diameter_mm": parse_number(shared.get("nozzle_diameter", "")),
                "oil_flow_m3_day": parse_number(shared.get("oil_flow", "")),
                "gor_m3_m3": parse_number(shared.get("gor", "")),
                "gas_density_kg_m3": parse_number(shared.get("gas_density", "")),
                "water_nozzle_diameter_mm": parse_number(shared.get("water_nozzle_diameter", "")),
                "water_input": state.water_input,
                "water_flow_m3_day": flow_day,
                "water_to_oil_ratio": ratio,
                "ab_model": models.ab.model_version if models else None,
                "a_coef": models.ab.a_coef if models else None,
                "b_coef": models.ab.b_coef if models else None,
                "ssmd_model": models.ssmd.model_version if models else None,
                "c_coef": models.ssmd.c_coef if models else None,
                "d_coef": models.ssmd.d_coef if models else None,
                "k_coef": models.ssmd.k_coef if models else None,
                "water_velocity_m_s": raw.get("water_velocity"),
                "momentum_amplification": raw.get("momentum_amplification"),
                "eta": raw.get("eta"),
                "momentum_response": raw.get("momentum_response"),
                "oil_property_factor": raw.get("oil_property_factor"),
                "weber_untreated": raw.get("weber"),
                "d50_untreated_mm": result.untreated_d50_m * 1e3 if result else None,
                "dR": result.dR if result else None,
                "d50_ssmd_mm": result.ssmd_d50_m * 1e3 if result else None,
                "stability_correction": settings.enabled,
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
                "d50_final_mm": result.final_d50_m * 1e3 if result else None,
                "status": outcome.status if outcome else "not_run",
                "message": outcome.message if outcome else "",
            }
        )
    return pd.DataFrame.from_records(records)
