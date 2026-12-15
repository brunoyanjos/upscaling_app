"""Persisted SSMD field-model coefficients and laboratory selection evidence.

The catalogue never fits models or reruns selection. DataFrames are the common
boundary for research spreadsheets and a future application SQLite loader.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, isnan
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import pandas as pd

from upscaling_app import paths
from upscaling_app.upscaling.ssmd.versions import GLOBAL_CD_VERSION, OIL_WISE_FACTOR_VERSION

AUTO = "auto"
MODEL_NAMES = {AUTO: "Automatic", GLOBAL_CD_VERSION: "Global", OIL_WISE_FACTOR_VERSION: "Oil-wise"}
MODES = tuple(MODEL_NAMES)
SELECTION_SCHEMA = "ssmd-selection-v1"


def _require_columns(frame: pd.DataFrame, columns: tuple[str, ...], source: str) -> None:
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{source}: missing columns {sorted(missing)}.")


def _number(value: object, name: str, *, finite: bool = True) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"Invalid {name}: {value!r}.") from error
    if isnan(result) or (finite and not isfinite(result)):
        raise ValueError(f"Invalid {name}: {value!r}.")
    return result


def _integer(value: object, name: str, *, minimum: int = 0) -> int:
    result = _number(value, name)
    if not result.is_integer() or result < minimum:
        raise ValueError(f"Invalid {name}: {value!r}.")
    return int(result)


def _flag(value: object, name: str) -> bool:
    # Excel booleans and SQLite 0/1 are both supported; strings must not
    # accidentally become True through bool("False").
    if not pd.isna(value) and value in (True, False, 0, 1):
        return bool(value)
    raise ValueError(f"Invalid {name}: {value!r}.")


@dataclass(frozen=True)
class SSMDSelectionCriteria:
    min_improvement: float
    min_point_wins: int
    max_guard_ratio: float
    primary_folds: str
    guard_folds: str
    validation_scope: str


@dataclass(frozen=True)
class SSMDSelectionDecision:
    oil_id: int
    recommended_version: str
    primary_log_rmse_global: float
    primary_log_rmse_oil_wise: float
    primary_improvement: float
    primary_point_wins: int
    primary_points: int
    guard_log_rmse_global: float
    guard_log_rmse_oil_wise: float
    guard_ratio: float
    guard_points: int
    passes_improvement: bool
    passes_point_wins: bool
    passes_guard: bool
    reason: str


@dataclass(frozen=True)
class SSMDChoice:
    mode: str
    model_version: str
    oil_id: int | None
    calibration_oil_id: int | None
    c_coef: float | None
    d_coef: float | None
    k_coef: float | None
    reason: str
    decision: SSMDSelectionDecision | None
    criteria: SSMDSelectionCriteria | None
    calibration_source: str
    selection_source: str | None


def _load_coefficients(frame: pd.DataFrame) -> tuple[tuple[float, float], dict[int, float]]:
    _require_columns(frame, ("ssmd_model_version", "oil_id", "c_coef", "d_coef", "k_coef"), "SSMD calibrations")
    global_rows = frame.loc[frame.ssmd_model_version.eq(GLOBAL_CD_VERSION)]
    if len(global_rows) != 1 or not global_rows.oil_id.isna().all():
        raise ValueError("Expected exactly one Global SSMD calibration with no oil_id.")
    row = global_rows.iloc[0]
    global_cd = (_number(row.c_coef, "c_coef"), _number(row.d_coef, "d_coef"))
    # A linear property factor need not have two positive coefficients. Its
    # positivity at the requested viscosity/IFT is checked by the physics layer.
    oil_wise = {}
    for row in frame.loc[frame.ssmd_model_version.eq(OIL_WISE_FACTOR_VERSION)].itertuples(index=False):
        oil = _integer(row.oil_id, "oil_id", minimum=1)
        if oil in oil_wise:
            raise ValueError(f"Duplicate Oil-wise SSMD calibration: {oil}.")
        k = _number(row.k_coef, "k_coef")
        if k <= 0:
            raise ValueError(f"Non-positive k_coef for oil {oil}.")
        oil_wise[oil] = k
    return global_cd, oil_wise


def _load_selection(decisions: pd.DataFrame, criteria: pd.DataFrame) -> tuple[dict[int, SSMDSelectionDecision], SSMDSelectionCriteria]:
    _require_columns(criteria, ("criterion", "value"), "SSMD selection criteria")
    if criteria.criterion.duplicated().any():
        raise ValueError("Duplicate SSMD selection criteria.")
    values = criteria.set_index("criterion").value.to_dict()
    if values.get("schema") != SELECTION_SCHEMA or values.get("target") != "dR_measured":
        raise ValueError("Incompatible SSMD selection; rerun 'upscaling analyze ssmd selection'.")
    required = ("min_improvement", "min_point_wins", "max_guard_ratio", "primary_folds", "guard_folds", "validation_scope")
    if any(key not in values or pd.isna(values[key]) for key in required):
        raise ValueError("Incomplete SSMD selection criteria.")
    policy = SSMDSelectionCriteria(
        _number(values["min_improvement"], "min_improvement"),
        _integer(values["min_point_wins"], "min_point_wins", minimum=1),
        _number(values["max_guard_ratio"], "max_guard_ratio"),
        str(values["primary_folds"]), str(values["guard_folds"]), str(values["validation_scope"]),
    )
    if not 0 <= policy.min_improvement <= 1 or policy.max_guard_ratio <= 0:
        raise ValueError("Invalid SSMD selection thresholds.")
    _require_columns(decisions, tuple(SSMDSelectionDecision.__dataclass_fields__), "SSMD selection decisions")
    result = {}
    for row in decisions.itertuples(index=False):
        oil = _integer(row.oil_id, "oil_id", minimum=1)
        if oil in result:
            raise ValueError(f"Duplicate SSMD selection decision: {oil}.")
        if row.recommended_version not in (GLOBAL_CD_VERSION, OIL_WISE_FACTOR_VERSION):
            raise ValueError(f"Unsupported SSMD recommendation: {row.recommended_version}.")
        primary_points = _integer(row.primary_points, "primary_points", minimum=1)
        wins = _integer(row.primary_point_wins, "primary_point_wins")
        guard_points = _integer(row.guard_points, "guard_points", minimum=1)
        if wins > primary_points or policy.min_point_wins > primary_points:
            raise ValueError(f"Invalid primary point counts for oil {oil}.")
        pg, po, gg, go = (_number(getattr(row, key), key) for key in (
            "primary_log_rmse_global", "primary_log_rmse_oil_wise", "guard_log_rmse_global", "guard_log_rmse_oil_wise"))
        improvement = _number(row.primary_improvement, "primary_improvement", finite=False)
        ratio = _number(row.guard_ratio, "guard_ratio", finite=False)
        if min(pg, po, gg, go, ratio) < 0 or improvement > 1:
            raise ValueError(f"Invalid SSMD selection metrics for oil {oil}.")
        flags = tuple(_flag(getattr(row, name), name) for name in ("passes_improvement", "passes_point_wins", "passes_guard"))
        expected = OIL_WISE_FACTOR_VERSION if all(flags) else GLOBAL_CD_VERSION
        if row.recommended_version != expected:
            raise ValueError(f"Inconsistent SSMD selection recommendation for oil {oil}.")
        if pd.isna(row.reason) or not str(row.reason).strip():
            raise ValueError(f"Missing selection reason for oil {oil}.")
        result[oil] = SSMDSelectionDecision(oil, expected, pg, po, improvement, wins, primary_points,
                                            gg, go, ratio, guard_points, *flags, str(row.reason))
    return result, policy


class SSMDModelCatalog:
    """Resolve Automatic, Global and Oil-wise without fitting at runtime."""

    def __init__(self, calibrations: pd.DataFrame, decisions: pd.DataFrame | None = None,
                 criteria: pd.DataFrame | None = None, *, calibration_source: str,
                 selection_source: str | None = None):
        self.global_cd, factors = _load_coefficients(calibrations)
        self.oil_wise_factors: Mapping[int, float] = MappingProxyType(factors)
        if (decisions is None) != (criteria is None):
            raise ValueError("SSMD selection decisions and criteria must be supplied together.")
        records, self.criteria = ({}, None) if decisions is None else _load_selection(decisions, criteria)
        for oil, decision in records.items():
            if decision.recommended_version == OIL_WISE_FACTOR_VERSION and oil not in factors:
                raise ValueError(f"Oil {oil}: recommended Oil-wise calibration is missing.")
        self.decisions: Mapping[int, SSMDSelectionDecision] = MappingProxyType(records)
        self.calibration_source = calibration_source
        self.selection_source = selection_source if decisions is not None else None

    @classmethod
    def from_spreadsheets(cls, calibration_path: Path | None = None,
                          selection_path: Path | None = None) -> SSMDModelCatalog:
        calibration_path = Path(calibration_path) if calibration_path is not None else paths.SSMD_CALIBRATIONS_PATH
        selection_path = Path(selection_path) if selection_path is not None else paths.SSMD_SELECTION_RESULTS_PATH
        calibrations = pd.read_excel(calibration_path)
        if not selection_path.exists():
            return cls(calibrations, calibration_source=str(calibration_path))
        tables = pd.read_excel(selection_path, sheet_name=["decisions", "criteria"])
        return cls(calibrations, tables["decisions"], tables["criteria"],
                   calibration_source=str(calibration_path), selection_source=str(selection_path))

    def is_oil_wise_available(self, oil_id: int | None) -> bool:
        return oil_id is not None and _integer(oil_id, "oil_id", minimum=1) in self.oil_wise_factors

    def resolve(self, *, mode: str = AUTO, oil_id: int | None = None) -> SSMDChoice:
        if mode not in MODES:
            raise ValueError(f"Unsupported SSMD model: {mode}.")
        oil = None if oil_id is None else _integer(oil_id, "oil_id", minimum=1)
        decision = self.decisions.get(oil)
        if mode == AUTO:
            if decision is not None:
                version, reason = decision.recommended_version, decision.reason
            else:
                version = GLOBAL_CD_VERSION
                if oil is None:
                    reason = "Custom oil: Global calibration."
                elif self.criteria is None:
                    reason = "Global fallback: SSMD selection results are unavailable."
                else:
                    reason = "Global fallback: no persisted SSMD selection decision for this oil."
        else:
            version, reason = mode, f"Manual selection: {MODEL_NAMES[mode]}."
        if version == OIL_WISE_FACTOR_VERSION:
            if oil not in self.oil_wise_factors:
                raise ValueError("Oil-wise SSMD requires a matching persisted oil calibration.")
            c, d, k, calibration_oil = None, None, self.oil_wise_factors[oil], oil
        else:
            c, d = self.global_cd
            k, calibration_oil = None, None
        return SSMDChoice(mode, version, oil, calibration_oil, c, d, k, reason, decision,
                          self.criteria, self.calibration_source, self.selection_source)
