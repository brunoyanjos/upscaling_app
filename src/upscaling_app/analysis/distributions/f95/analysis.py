"""Empirical D95/D50 for all laboratory dispersion mechanisms."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from upscaling_app.analysis.distributions.analysis import empirical_quantile
from upscaling_app.upscaling.distributions.representation import empirical_cdf
from upscaling_app.upscaling.distributions.rosin_rammler import rosin_rammler_quantile

REFERENCE_F95 = 2.6
TREATMENTS = {"SSDI-C9500": "Corexit", "SSDI-IBC": "Finasol"}
GROUP_MODELS = {
    "Mechanism": "dispersion_kind",
    "Treatment": "treatment",
    "Intensity": "intensity_group",
}


@dataclass(frozen=True)
class F95Result:
    evaluation: pd.DataFrame
    summary: pd.DataFrame
    agreement: pd.DataFrame
    validation: pd.DataFrame
    validation_summary: pd.DataFrame
    coefficients: pd.DataFrame
    oil_statistics: pd.DataFrame
    oil_coefficients: pd.DataFrame
    variation: pd.DataFrame
    oil_calibration: pd.DataFrame
    oil_calibration_summary: pd.DataFrame
    regime_validation: pd.DataFrame
    regime_validation_summary: pd.DataFrame
    regime_coverage: pd.DataFrame


def evaluate_f95(experiments: pd.DataFrame, distributions: pd.DataFrame,
                 parameters: pd.DataFrame | None = None) -> pd.DataFrame:
    columns = ["experiment_id", "oil_id", "dispersion_kind", "dispersion_tag",
               "nozzle_diameter", "has_gas", "water_jet_fraction"]
    metadata = experiments[columns].copy()
    if metadata.empty or metadata.isna().any().any() or metadata.experiment_id.duplicated().any():
        raise ValueError("Missing, invalid or duplicated experiment metadata.")
    if distributions.empty or distributions.experiment_id.isna().any():
        raise ValueError("Missing distributions or experiment IDs.")
    if set(metadata.experiment_id) != set(distributions.experiment_id):
        raise ValueError("Experiment and distribution IDs do not match; check normalized databases.")
    if not metadata.dispersion_kind.isin(["Untreated", "SSDI", "SSMD"]).all():
        raise ValueError("Unsupported dispersion mechanism.")
    metadata["treatment"] = metadata.dispersion_tag.map(TREATMENTS).where(metadata.dispersion_kind.eq("SSDI"))
    for kind in ("Untreated", "SSMD"):
        metadata.loc[metadata.dispersion_kind.eq(kind), "treatment"] = kind
    if metadata.treatment.isna().any():
        raise ValueError("Unknown SSDI treatment tag.")
    fraction = metadata.water_jet_fraction.to_numpy(dtype=float)
    mechanical = metadata.dispersion_kind.eq("SSMD").to_numpy()
    if not np.isfinite(fraction).all() or (fraction[mechanical] <= 0).any():
        raise ValueError("Invalid water-jet fraction.")
    metadata["intensity_group"] = metadata.treatment
    metadata.loc[mechanical, "intensity_group"] = [f"SSMD {x:.12g}%" for x in 100 * fraction[mechanical]]
    metadata["regime"] = [f"{d * 1000:g} mm / {'gas' if gas else 'no gas'}"
                          for d, gas in zip(metadata.nozzle_diameter, metadata.has_gas)]
    selected = metadata
    if parameters is not None:
        selected = metadata.merge(parameters[["experiment_id", "shape", "scale"]],
                                  on="experiment_id", how="left", validate="one_to_one")
        values = selected[["shape", "scale"]].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError("Missing or invalid fitted distribution parameters.")
    groups = distributions.groupby("experiment_id")
    rows = []
    for row in selected.itertuples(index=False):
        data = groups.get_group(row.experiment_id).sort_values("droplet_diameter")
        d = data.droplet_diameter.to_numpy(dtype=float)
        cdf = empirical_cdf(data.volume_fraction.to_numpy(dtype=float))
        d50 = empirical_quantile(d, cdf, 0.5)
        d95 = empirical_quantile(d, cdf, 0.95)
        values = {**row._asdict(), "d50_empirical": d50, "d95_empirical": d95,
                  "f95_empirical": d95 / d50,
                  "lower_boundary_flag": bool(cdf[0] >= 0.5),
                  "upper_boundary_flag": bool(cdf[-2] < 0.95) if len(cdf) > 1 else True}
        if parameters is not None:
            rr50 = rosin_rammler_quantile(0.5, row.shape, row.scale)
            rr95 = rosin_rammler_quantile(0.95, row.shape, row.scale)
            values.update(d50_rr=rr50, d95_rr=rr95, f95_rr=rr95 / rr50)
        rows.append(values)
    result = pd.DataFrame(rows)
    ratios = result.filter(regex=r"^f95_").to_numpy()
    if not np.isfinite(ratios).all() or (ratios < 1).any():
        raise ValueError("Invalid D95/D50 ratios.")
    return result.sort_values(["oil_id", "treatment", "nozzle_diameter", "has_gas", "water_jet_fraction"]).reset_index(drop=True)


def _populations(data: pd.DataFrame):
    yield "Global", "All", data
    for column in ("dispersion_kind", "treatment", "oil_id", "has_gas", "nozzle_diameter", "regime"):
        for key, group in data.groupby(column, sort=True):
            label = f"{key * 1000:g} mm" if column == "nozzle_diameter" else str(key)
            yield column, label, group
    for (mechanism, regime), group in data.groupby(["dispersion_kind", "regime"]):
        yield "mechanism_regime", f"{mechanism} / {regime}", group
    ssmd = data.loc[data.dispersion_kind.eq("SSMD")]
    for fraction, group in ssmd.groupby("water_jet_fraction"):
        yield "ssmd_intensity", f"{100 * fraction:.12g}%", group
    for (regime, fraction), group in ssmd.groupby(["regime", "water_jet_fraction"]):
        yield "ssmd_intensity_regime", f"{regime} / {100 * fraction:.12g}%", group


def _errors(actual, prediction):
    error = np.asarray(prediction) - np.asarray(actual)
    return {"bias": float(np.mean(error)), "mae": float(np.mean(np.abs(error))),
            "rmse": float(np.sqrt(np.mean(error**2))),
            "underestimate_pct": float(100 * np.mean(error < 0))}


def summarize_f95(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary, agreement = [], []
    for dimension, group, subset in _populations(data):
        base = {"dimension": dimension, "group": group, "n": len(subset),
                "n_oils": subset.oil_id.nunique()}
        methods = ["empirical"] + (["rr"] if "f95_rr" in data else [])
        for method in methods:
            x = subset[f"f95_{method}"]
            q = x.quantile([.05, .25, .5, .75, .95])
            summary.append({**base, "method": method, "mean": x.mean(), "std": x.std(),
                            "cv_pct": 100 * x.std() / x.mean(), "p05": q.loc[.05],
                            "q1": q.loc[.25], "median": q.loc[.5], "q3": q.loc[.75],
                            "iqr": q.loc[.75] - q.loc[.25], "p95": q.loc[.95],
                            "min": x.min(), "max": x.max()})
        agreement.append({**base, "model": "Brandvik", **_errors(subset.f95_empirical, REFERENCE_F95)})
        if "f95_rr" in data:
            agreement.append({**base, "model": "Rosin-Rammler", **_errors(subset.f95_empirical, subset.f95_rr)})
    return pd.DataFrame(summary), pd.DataFrame(agreement)


def estimate_coefficients(data: pd.DataFrame) -> pd.DataFrame:
    """Fit candidate constants; the same function is used inside each held-out fold."""
    rows = []

    def add(model, dimension, group, value, subset):
        rows.append({"model": model, "dimension": dimension, "group": group,
                     "f95": value, "n": len(subset), "n_oils": subset.oil_id.nunique()})

    add("Brandvik", "Global", "All", REFERENCE_F95, data)
    add("Global mean", "Global", "All", data.f95_empirical.mean(), data)
    add("Global median", "Global", "All", data.f95_empirical.median(), data)
    add("Balanced mechanism mean", "Global", "All",
        data.groupby("dispersion_kind").f95_empirical.mean().mean(), data)
    for name, column in GROUP_MODELS.items():
        for group, subset in data.groupby(column):
            add(f"{name} mean", column, group, subset.f95_empirical.mean(), subset)
            add(f"{name} median", column, group, subset.f95_empirical.median(), subset)
    return pd.DataFrame(rows)


def validate_f95(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Leave one oil out; all candidate constants use empirical ratios only."""
    if data.oil_id.nunique() < 2:
        raise ValueError("At least two oils are required for grouped validation.")
    rows = []
    for oil, test in data.groupby("oil_id"):
        train = data.loc[data.oil_id.ne(oil)]
        coefficients = estimate_coefficients(train)
        for row in test.itertuples(index=False):
            for model, table in coefficients.groupby("model", sort=False):
                dimension = table.dimension.iloc[0]
                group = "All" if dimension == "Global" else getattr(row, dimension)
                match = table.loc[table.group.eq(group), "f95"]
                if match.empty:
                    raise ValueError(f"No training data for {model}, {group}, without oil {oil}.")
                rows.append({"experiment_id": row.experiment_id, "oil_id": oil,
                             "dispersion_kind": row.dispersion_kind, "treatment": row.treatment,
                             "intensity_group": row.intensity_group, "model": model,
                             "observed": row.f95_empirical, "predicted": float(match.iloc[0])})
    validation = pd.DataFrame(rows)
    summary = []
    for model, subset in validation.groupby("model", sort=False):
        populations = [("Global", "All", subset)]
        for dimension in ("dispersion_kind", "treatment", "intensity_group"):
            populations.extend((dimension, label, group) for label, group in subset.groupby(dimension))
        for dimension, label, group in populations:
            summary.append({"model": model, "dimension": dimension, "group": label, "n": len(group),
                            "n_oils": group.oil_id.nunique(), **_errors(group.observed, group.predicted)})
        # Equal mechanism weights in scoring, rather than equal experiment weights.
        metrics = pd.DataFrame([_errors(g.observed, g.predicted) for _, g in subset.groupby("dispersion_kind")])
        macro = metrics.mean().to_dict()
        macro["rmse"] = float(np.sqrt(np.mean(metrics.rmse**2)))
        summary.append({"model": model, "dimension": "Balanced", "group": "All mechanisms", "n": len(subset),
                        "n_oils": subset.oil_id.nunique(), **macro})
    return validation, pd.DataFrame(summary)


def analyze_f95(experiments, distributions, parameters=None) -> F95Result:
    evaluation = evaluate_f95(experiments, distributions, parameters)
    summary, agreement = summarize_f95(evaluation)
    validation, validation_summary = validate_f95(evaluation)
    oil_coefficients = estimate_oilwise_coefficients(evaluation)
    oil_calibration = predict_known_oils(evaluation, oil_coefficients, "Full calibration")
    regime_validation, regime_coverage = validate_known_oils(evaluation)
    return F95Result(
        evaluation, summary, agreement, validation, validation_summary,
        estimate_coefficients(evaluation),
        summarize_oil_mechanisms(evaluation), oil_coefficients,
        decompose_variation(evaluation), oil_calibration,
        summarize_known_oils(oil_calibration), regime_validation,
        summarize_known_oils(regime_validation), regime_coverage,
    )


# Known-oil analysis. Unlike leave-one-oil-out, the held-out release regime
# is absent from training, but the identity of every test oil is known.
OILWISE_GROUPS = {
    "Global": (),
    "Mechanism": ("dispersion_kind",),
    "Treatment": ("treatment",),
    "Oil-wise": ("oil_id",),
    "Oil-Mechanism-wise": ("oil_id", "dispersion_kind"),
    "Oil-Treatment-wise": ("oil_id", "treatment"),
}
OILWISE_MODELS = {
    "Brandvik": (),
    "Balanced mechanism mean": (),
    **{f"{name} {stat}": columns
       for name, columns in OILWISE_GROUPS.items() for stat in ("mean", "median")},
}


def estimate_oilwise_coefficients(data: pd.DataFrame) -> pd.DataFrame:
    """All constants use empirical D95/D50; keep keys explicit for future lookup."""
    rows = []

    def add(model, keys, subset, value):
        rows.append({"model": model, "group": " / ".join(map(str, keys.values())) or "All",
                     **keys, "f95": float(value), "n_train": len(subset),
                     "n_train_oils": subset.oil_id.nunique()})

    add("Brandvik", {}, data, REFERENCE_F95)
    add("Balanced mechanism mean", {}, data,
        data.groupby("dispersion_kind").f95_empirical.mean().mean())
    for name, columns in OILWISE_GROUPS.items():
        if not columns:
            groups = [((), data)]
        else:
            groups = data.groupby(list(columns), sort=True)
        for key, subset in groups:
            # Single-column groupby yields a tuple on recent pandas versions.
            keys = dict(zip(columns, key if isinstance(key, tuple) else (key,)))
            for stat in ("mean", "median"):
                add(f"{name} {stat}", keys, subset,
                    getattr(subset.f95_empirical, stat)())
    return pd.DataFrame(rows)


def predict_known_oils(test: pd.DataFrame, coefficients: pd.DataFrame,
                       fold: str) -> pd.DataFrame:
    """No fallback: unseen oil/group keys remain explicitly unpredicted."""
    columns = ["experiment_id", "oil_id", "dispersion_kind", "treatment", "regime", "f95_empirical"]
    observed = test[columns].rename(columns={"f95_empirical": "observed"})
    tables = []
    for model, keys in OILWISE_MODELS.items():
        table = coefficients.loc[coefficients.model.eq(model),
                                 [*keys, "f95", "n_train", "n_train_oils"]]
        if keys:
            prediction = observed.merge(table, on=list(keys), how="left", validate="many_to_one")
        else:
            prediction = observed.merge(table, how="cross")
        prediction = prediction.rename(columns={"f95": "predicted"})
        prediction["model"] = model
        prediction["fold"] = fold
        tables.append(prediction)
    return pd.concat(tables, ignore_index=True)


def validate_known_oils(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Leave one release regime (nozzle / gas) out across every oil.

    Each test experiment is predicted exactly once per model; no experiment
    from that regime can enter the training set. Intensity-based models are
    deliberately omitted because some jet fractions occur in only one regime.
    """
    regimes = sorted(data.regime.unique())
    if len(regimes) < 2:
        coverage = pd.DataFrame([{"model": m, "n_expected": len(data), "n_predicted": 0,
                                  "complete": False, "status": "Need at least two release regimes"}
                                 for m in OILWISE_MODELS])
        return pd.DataFrame(), coverage
    tables = []
    for regime in regimes:
        train = data.loc[data.regime.ne(regime)]
        test = data.loc[data.regime.eq(regime)]
        tables.append(predict_known_oils(test, estimate_oilwise_coefficients(train), regime))
    predictions = pd.concat(tables, ignore_index=True)
    rows = []
    for model, group in predictions.groupby("model", sort=False):
        n = int(group.predicted.notna().sum())
        complete = n == len(data) and len(group) == len(data)
        rows.append({"model": model, "n_expected": len(data), "n_predicted": n,
                     "complete": complete, "status": "OK" if complete else "Missing training groups; not scored"})
    return predictions, pd.DataFrame(rows)


def summarize_known_oils(predictions: pd.DataFrame) -> pd.DataFrame:
    """Score only complete models, ensuring a common comparison population."""
    columns = ["model", "dimension", "group", "n", "n_oils", "bias", "mae", "rmse", "underestimate_pct"]
    if predictions.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for model, subset in predictions.groupby("model", sort=False):
        if subset.predicted.isna().any():
            continue
        populations = [("Global", "All", subset)]
        for dimension in ("dispersion_kind", "oil_id", "regime"):
            populations.extend((dimension, str(label), group)
                               for label, group in subset.groupby(dimension))
        for dimension, label, group in populations:
            rows.append({"model": model, "dimension": dimension, "group": label,
                         "n": len(group), "n_oils": group.oil_id.nunique(),
                         **_errors(group.observed, group.predicted)})
        metrics = pd.DataFrame([_errors(g.observed, g.predicted)
                                for _, g in subset.groupby("dispersion_kind")])
        macro = metrics.mean().to_dict()
        macro["rmse"] = float(np.sqrt(np.mean(metrics.rmse**2)))
        rows.append({"model": model, "dimension": "Balanced", "group": "All mechanisms",
                     "n": len(subset), "n_oils": subset.oil_id.nunique(), **macro})
    return pd.DataFrame(rows, columns=columns)


def summarize_oil_mechanisms(data: pd.DataFrame) -> pd.DataFrame:
    return (data.groupby(["oil_id", "dispersion_kind"]).f95_empirical
            .agg(n="size", mean="mean", std="std", median="median", min="min", max="max")
            .reset_index())


def decompose_variation(data: pd.DataFrame) -> pd.DataFrame:
    """Descriptive sums of squares (equal weight per experiment).

    Unique oil and mechanism terms are conditional on the other main effect.
    The shared term is zero for a proportional crossed design; otherwise it
    can be signed. Interaction is the extra explained SS of cell means over
    the additive fit. This is not an inferential ANOVA or a causal partition.
    """
    y = data.f95_empirical.to_numpy(dtype=float)
    total = float(np.sum((y - y.mean()) ** 2))

    def residual_ss(columns):
        fit = data.groupby(columns).f95_empirical.transform("mean").to_numpy()
        return float(np.sum((y - fit) ** 2))

    oil_ss = residual_ss(["oil_id"])
    mechanism_ss = residual_ss(["dispersion_kind"])
    cell_ss = residual_ss(["oil_id", "dispersion_kind"])
    design = np.column_stack([np.ones(len(data)),
                              pd.get_dummies(data.oil_id, dtype=float).to_numpy(),
                              pd.get_dummies(data.dispersion_kind, dtype=float).to_numpy()])
    beta = np.linalg.lstsq(design, y, rcond=None)[0]
    additive_ss = float(np.sum((y - design @ beta) ** 2))
    pieces = {
        "Oil (unique, conditional on mechanism)": mechanism_ss - additive_ss,
        "Mechanism (unique, conditional on oil)": oil_ss - additive_ss,
        "Shared main effects (non-orthogonality)": total - oil_ss - mechanism_ss + additive_ss,
        "Oil x mechanism interaction": additive_ss - cell_ss,
        "Within oil-mechanism cells": cell_ss,
    }
    # Remove numerical cancellation noise only (not genuine signed overlap).
    tolerance = np.finfo(float).eps * max(1., total) * 100
    return pd.DataFrame([{"component": key, "sum_squares": 0. if abs(value) < tolerance else value,
                          "pct_total": (0. if abs(value) < tolerance else 100 * value / total) if total > 0 else np.nan}
                         for key, value in pieces.items()])
