"""Retrospective per-oil SSMD selection on measured dR, not predicted D50.

Each holdout removes three points of the target oil from both fits. The
primary folds hold out the large nozzle and gas regimes separately; the
robustness folds hold out relative water-jet intensity within each regime.
These are engineering selection criteria, not independent field validation.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from upscaling_app.analysis.ssmd.metrics import calculate_metrics
from upscaling_app.upscaling.ssmd.calibration.regression import (
    fit_cd_global, fit_oil_wise_factor,
)
from upscaling_app.upscaling.ssmd.io.data import load_ssmd_calibration_dataset
from upscaling_app.upscaling.ssmd.physics.derived_properties import add_derived_properties
from upscaling_app.upscaling.ssmd.physics.model import (
    add_sintef_eta, momentum_response, predict_dR, predict_dR_from_factor,
)
from upscaling_app.upscaling.ssmd.versions import GLOBAL_CD_VERSION, OIL_WISE_FACTOR_VERSION

MIN_IMPROVEMENT = 0.15
MIN_POINT_WINS = 4
MAX_GUARD_RATIO = 1.10
PRIMARY_FOLDS = ("scale", "gas")
GUARD_FOLDS = ("intensity:low", "intensity:medium", "intensity:high")
REGIMES = ((0.003, False), (0.002, False), (0.002, True))


@dataclass(frozen=True)
class SelectionResult:
    decisions: pd.DataFrame
    guard_by_intensity: pd.DataFrame
    folds: pd.DataFrame
    points: pd.DataFrame
    criteria: pd.DataFrame
    factor_by_regime: pd.DataFrame


def load_selection_population() -> pd.DataFrame:
    return add_derived_properties(load_ssmd_calibration_dataset())


def _prepare(experiments: pd.DataFrame) -> pd.DataFrame:
    data = experiments.copy().reset_index(drop=True)
    if data.empty or data["oil_id"].isna().any():
        raise ValueError("SSMD selection requires identified oils.")
    if data["experiment_id"].isna().any() or data["experiment_id"].duplicated().any():
        raise ValueError("SSMD selection requires unique experiment IDs.")
    if data["has_gas"].isna().any() or not data["has_gas"].isin([True, False]).all():
        raise ValueError("Invalid gas flag in SSMD design.")
    for column in ("dR_measured", "water_jet_fraction", "momentum_amplification", "untreated_ift"):
        values = data[column].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError(f"Invalid SSMD selection values: {column}.")
    data["regime"] = ""
    for diameter, gas in REGIMES:
        mask = np.isclose(data["nozzle_diameter"], diameter, rtol=0, atol=1e-9) & (data["has_gas"] == gas)
        data.loc[mask, "regime"] = f"{diameter * 1000:g}mm_{'gas' if gas else 'no_gas'}"
    if (data["regime"] == "").any():
        raise ValueError("Unsupported regime in SSMD selection design.")
    data["intensity"] = ""
    for oil_id, group in data.groupby("oil_id", sort=True):
        if len(group) != 9 or group["regime"].nunique() != 3:
            raise ValueError(f"Oil {oil_id}: expected three regimes with three intensities each.")
        for _, cell in group.groupby("regime"):
            if len(cell) != 3 or cell["water_jet_fraction"].nunique() != 3:
                raise ValueError(f"Oil {oil_id}: expected three distinct water-jet intensities per regime.")
            ordered = cell.sort_values("water_jet_fraction")
            data.loc[ordered.index, "intensity"] = ["low", "medium", "high"]
    return add_sintef_eta(data)


def _rmse(values: pd.Series) -> float:
    return float(np.sqrt(np.mean(np.square(values.to_numpy(dtype=float)))))


def _ratio(candidate: float, baseline: float) -> float:
    if baseline == 0:
        return 1.0 if candidate == 0 else np.inf
    return candidate / baseline


def _decisions(points: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for oil_id, group in points.groupby("oil_id", sort=True):
        paired = group.pivot(index=["fold", "experiment_id"], columns="model_version", values="log_residual")
        primary = paired.loc[paired.index.get_level_values("fold").isin(PRIMARY_FOLDS)]
        guard = paired.loc[paired.index.get_level_values("fold").isin(GUARD_FOLDS)]
        pg, po = _rmse(primary[GLOBAL_CD_VERSION]), _rmse(primary[OIL_WISE_FACTOR_VERSION])
        gg, go = _rmse(guard[GLOBAL_CD_VERSION]), _rmse(guard[OIL_WISE_FACTOR_VERSION])
        improvement = 1 - _ratio(po, pg)
        wins = int((primary[OIL_WISE_FACTOR_VERSION].abs() < primary[GLOBAL_CD_VERSION].abs()).sum())
        guard_ratio = _ratio(go, gg)
        passes = (improvement >= MIN_IMPROVEMENT, wins >= MIN_POINT_WINS, guard_ratio <= MAX_GUARD_RATIO)
        failed = [label for label, passed in zip(("primary improvement", "primary point wins", "intensity guard"), passes) if not passed]
        rows.append(dict(oil_id=int(oil_id), recommended_version=OIL_WISE_FACTOR_VERSION if all(passes) else GLOBAL_CD_VERSION,
                         primary_log_rmse_global=pg, primary_log_rmse_oil_wise=po,
                         primary_improvement=improvement, primary_point_wins=wins, primary_points=len(primary),
                         guard_log_rmse_global=gg, guard_log_rmse_oil_wise=go, guard_ratio=guard_ratio,
                         guard_points=len(guard), passes_improvement=passes[0], passes_point_wins=passes[1], passes_guard=passes[2],
                         reason="Oil-wise: all criteria passed." if all(passes) else "Global: failed " + ", ".join(failed) + "."))
    return pd.DataFrame(rows)


def run_model_selection(experiments: pd.DataFrame) -> SelectionResult:
    data = _prepare(experiments)
    fold_rows, point_frames = [], []
    for oil_id, group in data.groupby("oil_id", sort=True):
        masks = {"scale": group["regime"] == "3mm_no_gas", "gas": group["has_gas"].astype(bool)}
        masks.update({fold: group["intensity"] == fold.split(":")[1] for fold in GUARD_FOLDS})
        for fold, mask in masks.items():
            test, oil_train = group.loc[mask], group.loc[~mask]
            global_train = data.drop(index=test.index)
            c, d = fit_cd_global(global_train).iloc[0][["c_coef", "d_coef"]].astype(float)
            k = float(fit_oil_wise_factor(oil_train).iloc[0]["k_coef"])
            common = dict(eta=test["eta"], momentum_amplification=test["momentum_amplification"])
            predictions = {
                GLOBAL_CD_VERSION: (predict_dR(**common, c_coef=c, d_coef=d, oil_viscosity=test["oil_viscosity"], interfacial_tension=test["untreated_ift"]), len(global_train), c, d, np.nan),
                OIL_WISE_FACTOR_VERSION: (predict_dR_from_factor(**common, property_factor=k), len(oil_train), np.nan, np.nan, k),
            }
            observed = test["dR_measured"].to_numpy(dtype=float)
            for version, (pred, n_train, c_fit, d_fit, k_fit) in predictions.items():
                metrics = calculate_metrics(observed, pred)
                fold_rows.append(dict(oil_id=int(oil_id), fold=fold, model_version=version, n_train=n_train,
                                      c_coef=c_fit, d_coef=d_fit, k_coef=k_fit,
                                      log_rmse=np.sqrt(metrics["log_mse"]), **metrics))
                point_frames.append(test[["experiment_id", "untreated_experiment_id", "oil_id", "regime", "intensity", "water_jet_fraction", "dR_measured"]].assign(
                    fold=fold, model_version=version, dR_pred=pred, log_residual=np.log(observed) - np.log(pred)))
    points = pd.concat(point_frames, ignore_index=True)
    folds = pd.DataFrame(fold_rows)
    guard = folds.loc[folds["fold"].isin(GUARD_FOLDS)].pivot(index=["oil_id", "fold"], columns="model_version", values="log_rmse").reset_index()
    guard = guard.rename(columns={GLOBAL_CD_VERSION: "log_rmse_global", OIL_WISE_FACTOR_VERSION: "log_rmse_oil_wise"})
    guard["ratio_oil_wise_to_global"] = [_ratio(o, g) for o, g in zip(guard["log_rmse_oil_wise"], guard["log_rmse_global"])]
    local = data.assign(k_local=data["dR_measured"] / momentum_response(data["eta"], data["momentum_amplification"]))
    factor = local.groupby(["oil_id", "regime"])["k_local"].agg(n="size", k_mean="mean", k_std="std", k_min="min", k_max="max").reset_index()
    factor["k_cv"] = factor["k_std"] / factor["k_mean"]
    criteria = pd.DataFrame([
        ("schema", "ssmd-selection-v1"), ("target", "dR_measured"),
        ("min_improvement", MIN_IMPROVEMENT), ("min_point_wins", MIN_POINT_WINS),
        ("max_guard_ratio", MAX_GUARD_RATIO), ("primary_folds", ", ".join(PRIMARY_FOLDS)),
        ("guard_folds", ", ".join(GUARD_FOLDS)), ("validation_scope", "retrospective laboratory holdouts; no field validation"),
    ], columns=["criterion", "value"])
    return SelectionResult(_decisions(points), guard, folds, points, criteria, factor)
