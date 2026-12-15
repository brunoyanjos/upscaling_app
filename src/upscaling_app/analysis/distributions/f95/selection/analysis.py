"""Choose laboratory F95 constants using matched, held-out predictions.

Known oils: leave-one-release-regime-out, scored per oil and mechanism.
Unknown oils: leave-one-oil-out, scored by mechanism across the campaign.
Selection is retrospective; its own generalisation is not independently validated.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil

import numpy as np
import pandas as pd

from upscaling_app.analysis.distributions.f95.analysis import estimate_oilwise_coefficients
from upscaling_app.upscaling.distributions.f95_catalog import (
    GLOBAL, MECHANISM, OIL_MECHANISM, MODELS, MECHANISMS, UNKNOWN,
)

MIN_IMPROVEMENT = .15
MIN_WIN_FRACTION = 2 / 3
MAX_GUARD_RATIO = 1.10
MIN_REGIMES = 3


@dataclass(frozen=True)
class SelectionResult:
    decisions: pd.DataFrame
    comparisons: pd.DataFrame
    folds: pd.DataFrame
    points: pd.DataFrame
    coefficients: pd.DataFrame
    criteria: pd.DataFrame


def _prepare(evaluation, predictions, models, scope):
    keys = ["experiment_id", "oil_id", "dispersion_kind"]
    data = evaluation[[*keys, "regime", "f95_empirical"]].copy()
    if data.empty or data.isna().any().any() or data.experiment_id.duplicated().any():
        raise ValueError("Invalid empirical F95 population.")
    if not data.dispersion_kind.isin(MECHANISMS).all():
        raise ValueError("Unknown mechanism in empirical population.")
    if set(data.dispersion_kind) != set(MECHANISMS):
        raise ValueError("Expected all three mechanisms.")
    data["oil_id"] = data.oil_id.astype(str)
    data["experiment_id"] = data.experiment_id.astype(str)
    if UNKNOWN in set(data.oil_id):
        raise ValueError("Reserved oil ID.")
    if not np.isfinite(data.f95_empirical).all() or (data.f95_empirical < 1).any():
        raise ValueError("Invalid empirical F95.")
    if data.oil_id.nunique() < 2 or data.regime.nunique() < MIN_REGIMES:
        raise ValueError("Need at least two oils and three regimes.")
    if data.groupby(["oil_id", "dispersion_kind"]).ngroups != data.oil_id.nunique() * len(MECHANISMS):
        raise ValueError("Missing oil/mechanism cells.")
    for _, cell in data.groupby(["oil_id", "dispersion_kind"]):
        if cell.regime.nunique() < MIN_REGIMES:
            raise ValueError("Incomplete oil/mechanism regime coverage.")
    result = []
    for model in models:
        columns = [*keys, "observed", "predicted"]
        if scope == "known_oil":
            columns += ["fold"]
        p = predictions.loc[predictions.model.eq(model), columns].copy()
        if p.isna().any().any() or p.experiment_id.duplicated().any():
            raise ValueError(f"Invalid held-out predictions for {scope}/{model}.")
        p["oil_id"] = p.oil_id.astype(str)
        p["experiment_id"] = p.experiment_id.astype(str)
        if set(p.experiment_id) != set(data.experiment_id):
            raise ValueError(f"Incomplete held-out predictions for {scope}/{model}.")
        p = data.merge(p, on=keys, how="inner", validate="one_to_one")
        if len(p) != len(data) or not np.allclose(p.observed, p.f95_empirical, rtol=1e-12, atol=1e-12):
            raise ValueError(f"Mismatched held-out observations for {scope}/{model}.")
        if not np.isfinite(p.predicted).all() or (p.predicted < 1).any():
            raise ValueError(f"Invalid predicted F95 for {scope}/{model}.")
        if scope == "known_oil" and not p.fold.eq(p.regime).all():
            raise ValueError("Regime holdout labels do not match observations.")
        p["fold"] = p.regime if scope == "known_oil" else p.oil_id
        p["model"] = model
        p["validation_scope"] = scope
        p["error"] = p.predicted - p.observed
        p["limit_relative_error"] = p.observed / p.predicted - 1
        result.append(p.drop(columns="f95_empirical"))
    return pd.concat(result, ignore_index=True)


def _metrics(points):
    e = points.error.to_numpy()
    lim = points.limit_relative_error.to_numpy()
    return dict(rmse=float(np.sqrt(np.mean(e**2))), mae=float(np.mean(abs(e))),
                bias=float(np.mean(e)), limit_rmse=float(np.sqrt(np.mean(lim**2))),
                limit_mae=float(np.mean(abs(lim))), limit_bias=float(np.mean(lim)),
                limit_overestimate_pct=float(100*np.mean(lim > 0)))


def _compare(points, baseline, candidate, oil, mechanism, scope):
    ref = points.loc[points.model.eq(baseline)].sort_values("experiment_id")
    cand = points.loc[points.model.eq(candidate)].sort_values("experiment_id")
    if ref.empty or not np.array_equal(ref.experiment_id.to_numpy(), cand.experiment_id.to_numpy()):
        raise ValueError("Comparisons must contain the same held-out observations.")
    r, c = _metrics(ref), _metrics(cand)
    n = len(ref)
    wins = int(np.sum(abs(cand.error.to_numpy()) < abs(ref.error.to_numpy()) - 1e-12))
    required = ceil(n * MIN_WIN_FRACTION - 1e-12)
    improvement = 1 - c["rmse"] / r["rmse"] if r["rmse"] > 0 else 0.
    # Zero baseline guard: only zero candidate error can satisfy it.
    guard = c["limit_rmse"] / r["limit_rmse"] if r["limit_rmse"] > 0 else (1. if c["limit_rmse"] == 0 else np.inf)
    passed = (improvement >= MIN_IMPROVEMENT, wins >= required, guard <= MAX_GUARD_RATIO)
    return dict(oil_id=oil, mechanism=mechanism, validation_scope=scope,
                baseline=baseline, candidate=candidate, n=n,
                **{f"baseline_{k}": v for k,v in r.items()},
                **{f"candidate_{k}": v for k,v in c.items()},
                relative_improvement=improvement, point_wins=wins, required_wins=required,
                guard_ratio=guard, improvement_pass=passed[0], consistency_pass=passed[1],
                guard_pass=passed[2], passed=all(passed))


def run_f95_selection(evaluation, validation, regime_validation, *, source_sha256):
    """Consume the existing analysis outputs; do not refit in held-out folds."""
    unknown = _prepare(evaluation, validation, MODELS[:2], "unknown_oil")
    known = _prepare(evaluation, regime_validation, MODELS, "known_oil")
    points = pd.concat([unknown, known], ignore_index=True)
    source = evaluation.copy()
    source["oil_id"] = source.oil_id.astype(str)
    raw = estimate_oilwise_coefficients(source)
    coefficients = raw.loc[raw.model.isin(MODELS), ["model", "oil_id", "dispersion_kind", "f95", "n_train", "n_train_oils"]].copy()
    coefficients["oil_id"] = coefficients.oil_id.fillna(UNKNOWN)
    coefficients["dispersion_kind"] = coefficients.dispersion_kind.fillna("All")
    coefficients = coefficients.rename(columns={"dispersion_kind": "mechanism"}).reset_index(drop=True)
    decisions, comparisons, folds = [], [], []

    def select(group, oil, mechanism, scope):
        chosen = GLOBAL
        trace = []
        candidates = MODELS[1:] if scope == "known_oil" else MODELS[1:2]
        for candidate in candidates:
            check = _compare(group, chosen, candidate, oil, mechanism, scope)
            comparisons.append(check)
            trace.append(f"{candidate} vs {chosen}: {'PASS' if check['passed'] else 'FAIL'} "
                         f"(RMSE improvement {check['relative_improvement']:+.1%}; "
                         f"wins {check['point_wins']}/{check['n']}; limit RMSE ratio {check['guard_ratio']:.3f})")
            if check["passed"]:
                chosen = candidate
        key_oil = oil if chosen == OIL_MECHANISM else UNKNOWN
        key_mechanism = "All" if chosen == GLOBAL else mechanism
        c = coefficients.loc[coefficients.model.eq(chosen) & coefficients.oil_id.eq(key_oil) & coefficients.mechanism.eq(key_mechanism)]
        if len(c) != 1:
            raise ValueError("Missing final coefficient.")
        score = _metrics(group.loc[group.model.eq(chosen)])
        decisions.append(dict(oil_id=oil, mechanism=mechanism, validation_scope=scope,
                              selected_model=chosen, f95=float(c.iloc[0].f95),
                              n=int(group.model.eq(chosen).sum()), **score,
                              reason="; ".join(trace)))
        for (fold, model), subset in group.groupby(["fold", "model"]):
            folds.append(dict(oil_id=oil, mechanism=mechanism, validation_scope=scope,
                              fold=fold, model=model, n=len(subset), **_metrics(subset)))

    for mechanism, group in unknown.groupby("dispersion_kind", sort=True):
        select(group, UNKNOWN, mechanism, "unknown_oil")
    for (oil, mechanism), group in known.groupby(["oil_id", "dispersion_kind"], sort=True):
        select(group, oil, mechanism, "known_oil")
    from upscaling_app.upscaling.distributions.f95_catalog import SCHEMA_VERSION
    criteria = pd.DataFrame([
        ("schema_version", SCHEMA_VERSION), ("source_sha256", source_sha256),
        ("minimum_rmse_improvement", MIN_IMPROVEMENT), ("minimum_point_win_fraction", MIN_WIN_FRACTION),
        ("maximum_limit_rmse_ratio", MAX_GUARD_RATIO), ("minimum_release_regimes", MIN_REGIMES),
        ("global_estimator", "mean"), ("mechanism_estimator", "mean"), ("oil_mechanism_estimator", "median"),
        ("selection_scope", "Retrospective laboratory selection; not independent or field validation"),
        ("tie_policy", "Keep simpler model; equal errors are not wins"),
        ("progression", "Compare each candidate to incumbent; failed intermediate does not block next candidate"),
    ], columns=["criterion", "value"])
    return SelectionResult(pd.DataFrame(decisions), pd.DataFrame(comparisons), pd.DataFrame(folds),
                           points, coefficients, criteria)
