"""Per-oil choice between the global and the oil-wise SSDI calibration.

Every oil has 9 experiments: 3 treatments (untreated, Corexit 9500A, Finasol
IBC) x 3 configurations (3 mm, 2 mm, 2 mm with gas). Instead of comparing the
in-sample fit (which always favours the oil-wise model, fitted on the same
points), each method is refitted without a group of experiments and asked to
predict that group:

    scale       fit 2 mm (with and without gas)   -> predict 3 mm
    gas         fit 3 mm and 2 mm without gas     -> predict 2 mm with gas
    treatment   fit two treatments                -> predict the third (x3)

In every fold the global model is refitted on all other oils plus the same
training points of the oil under test, so both methods see the same data.

Decision (per oil):
    * primary  - scale + gas folds (6 held-out points): oil-wise log-RMSE must be
                 at least MIN_IMPROVEMENT lower AND beat global on at least
                 MIN_POINT_WINS of the 6 points;
    * guard    - treatment folds (9 points): oil-wise log-RMSE may not exceed
                 global by more than MAX_GUARD_RATIO;
    * otherwise the global calibration is kept.
"""

from __future__ import annotations

from dataclasses import dataclass

import jax.numpy as jnp
import numpy as np
import pandas as pd

from upscaling_app.analysis.ssdi.metrics import add_point_metrics
from upscaling_app.upscaling.ssdi.calibration.pipeline import (
    calibrate_ssdi,
    calibrate_ssdi_oil_wise,
)
from upscaling_app.upscaling.ssdi.datasets import (
    SSDI_DISPERSION_KINDS,
    SSDI_NOZZLE_DIAMETERS,
    SSDI_OIL_IDS,
)
from upscaling_app.upscaling.ssdi.io.data import load_ssdi_experiments
from upscaling_app.upscaling.ssdi.physics.derived_properties import add_ssdi_physics
from upscaling_app.upscaling.ssdi.prediction import predict_ssdi
from upscaling_app.upscaling.ssdi.versions import BASELINE_VERSION, OIL_WISE_VERSION

MIN_IMPROVEMENT = 0.15
MIN_POINT_WINS = 4
MAX_GUARD_RATIO = 1.10

PRIMARY_FOLDS = ("scale", "gas")
GUARD_FOLD_PREFIX = "treatment:"

# Treatment holdouts left out of the guard. Holding out "Untreated" asks the
# oil-wise fit (trained on dispersant data only, IFT ~1e-5 N/m) to predict an
# IFT ~1000x higher, a situation that never occurs in use because the final
# oil-wise model is trained on all three treatments. Set to ("Untreated",) to
# judge robustness on the dispersant holdouts only.
GUARD_EXCLUDED_TREATMENTS: tuple[str, ...] = ()

_LARGE_NOZZLE = 3e-3
_EXPECTED_PER_OIL = 9


@dataclass(frozen=True)
class SelectionResult:
    decisions: pd.DataFrame  # one row per oil
    guard_by_treatment: pd.DataFrame  # one row per oil x held-out treatment
    folds: pd.DataFrame  # one row per oil x fold x method
    points: pd.DataFrame  # one row per held-out prediction x method
    criteria: pd.DataFrame  # thresholds used


def load_selection_population(
    oil_ids: tuple[int, ...] = SSDI_OIL_IDS,
) -> pd.DataFrame:
    experiments = load_ssdi_experiments(
        oil_ids=oil_ids,
        nozzle_diameters=SSDI_NOZZLE_DIAMETERS,
        dispersion_kinds=SSDI_DISPERSION_KINDS,
    )
    experiments = add_ssdi_physics(experiments)
    experiments["treatment"] = np.where(
        experiments["dispersion_kind"] == "Untreated",
        "Untreated",
        experiments["dispersion_tag"],
    )
    return experiments.reset_index(drop=True)


def _check_design(oil_experiments: pd.DataFrame, oil_id: int) -> None:
    if len(oil_experiments) != _EXPECTED_PER_OIL:
        raise ValueError(
            f"Oil {oil_id}: expected {_EXPECTED_PER_OIL} experiments, "
            f"found {len(oil_experiments)}."
        )
    cells = oil_experiments.groupby(["treatment", "nozzle_diameter", "has_gas"]).size()
    if len(cells) != _EXPECTED_PER_OIL or (cells != 1).any():
        raise ValueError(
            f"Oil {oil_id}: expected one experiment per treatment x configuration."
        )


def _fold_masks(oil_experiments: pd.DataFrame) -> dict[str, pd.Series]:
    """Held-out mask for each fold, aligned with ``oil_experiments``."""
    large = np.isclose(oil_experiments["nozzle_diameter"], _LARGE_NOZZLE)
    gas = oil_experiments["has_gas"].astype(bool)

    masks = {
        "scale": pd.Series(large, index=oil_experiments.index),
        "gas": gas,
    }
    for treatment in sorted(oil_experiments["treatment"].unique()):
        masks[GUARD_FOLD_PREFIX + treatment] = oil_experiments["treatment"] == treatment
    return masks


def _predict(test: pd.DataFrame, a: float, b: float, version: str) -> pd.DataFrame:
    predictions = predict_ssdi(
        experiments=test,
        we=jnp.asarray(test["weber"].to_numpy()),
        ca=jnp.asarray(test["capillary"].to_numpy()),
        a=a,
        b=b,
        model_version=version,
    )
    return add_point_metrics(predictions)


def _log_rmse(residuals: pd.Series) -> float:
    return float(np.sqrt(np.mean(np.square(residuals.to_numpy()))))


def run_model_selection(experiments: pd.DataFrame) -> SelectionResult:
    fold_rows = []
    point_frames = []

    for oil_id, oil_experiments in experiments.groupby("oil_id", sort=True):
        _check_design(oil_experiments, int(oil_id))

        for fold, held_out in _fold_masks(oil_experiments).items():
            test = oil_experiments.loc[held_out]
            oil_train = oil_experiments.loc[~held_out]
            global_train = experiments.drop(index=test.index)

            fits = {
                BASELINE_VERSION: calibrate_ssdi(global_train),
                OIL_WISE_VERSION: calibrate_ssdi_oil_wise(oil_train),
            }

            for version, calibration in fits.items():
                predicted = _predict(
                    test, calibration.a_optimized, calibration.b_optimized, version
                )
                predicted["oil_id"] = int(oil_id)
                predicted["fold"] = fold
                predicted["treatment"] = test["treatment"].to_numpy()
                predicted["nozzle_diameter"] = test["nozzle_diameter"].to_numpy()
                predicted["has_gas"] = test["has_gas"].to_numpy()
                point_frames.append(predicted)

                fold_rows.append(
                    {
                        "oil_id": int(oil_id),
                        "fold": fold,
                        "model_version": version,
                        "train_count": len(global_train)
                        if version == BASELINE_VERSION
                        else len(oil_train),
                        "test_count": len(test),
                        "a_optimized": calibration.a_optimized,
                        "b_optimized": calibration.b_optimized,
                        "train_log_mse": calibration.loss,
                        "test_log_rmse": _log_rmse(predicted["log_residual"]),
                    }
                )

    points = pd.concat(point_frames, ignore_index=True)
    folds = pd.DataFrame(fold_rows)
    decisions = _decide(points, folds)
    guard_table = _guard_by_treatment(points)
    criteria = pd.DataFrame(
        [
            {"criterion": "min_improvement", "value": MIN_IMPROVEMENT,
             "meaning": "Oil-wise log-RMSE at least this fraction lower on scale+gas folds"},
            {"criterion": "min_point_wins", "value": MIN_POINT_WINS,
             "meaning": "Oil-wise closer than global on at least this many of the 6 points"},
            {"criterion": "max_guard_ratio", "value": MAX_GUARD_RATIO,
             "meaning": "Oil-wise / global log-RMSE on treatment folds must not exceed this"},
            {"criterion": "guard_excluded_treatments",
             "value": ", ".join(GUARD_EXCLUDED_TREATMENTS) or "none",
             "meaning": "Treatment holdouts not used in the guard"},
        ]
    )
    return SelectionResult(decisions, guard_table, folds, points, criteria)


def _guard_by_treatment(points: pd.DataFrame) -> pd.DataFrame:
    """Guard detail: oil-wise vs global error for each held-out treatment."""
    guard = points.loc[points["fold"].str.startswith(GUARD_FOLD_PREFIX)]
    errors = (
        guard.groupby(["oil_id", "fold", "model_version"])["log_residual"]
        .apply(_log_rmse)
        .unstack("model_version")
        .reset_index()
    )
    errors["held_out_treatment"] = errors["fold"].str.removeprefix(GUARD_FOLD_PREFIX)
    errors = errors.rename(
        columns={
            BASELINE_VERSION: "log_rmse_global",
            OIL_WISE_VERSION: "log_rmse_oil_wise",
        }
    )
    errors["ratio_oil_wise_to_global"] = (
        errors["log_rmse_oil_wise"] / errors["log_rmse_global"]
    )
    return errors[
        [
            "oil_id",
            "held_out_treatment",
            "log_rmse_global",
            "log_rmse_oil_wise",
            "ratio_oil_wise_to_global",
        ]
    ]


def _decide(points: pd.DataFrame, folds: pd.DataFrame) -> pd.DataFrame:
    rows = []
    primary_mask = points["fold"].isin(PRIMARY_FOLDS)
    guard_mask = points["fold"].str.startswith(GUARD_FOLD_PREFIX) & ~points["fold"].isin(
        [GUARD_FOLD_PREFIX + treatment for treatment in GUARD_EXCLUDED_TREATMENTS]
    )

    for oil_id, oil_points in points.groupby("oil_id", sort=True):
        def residuals(mask, version):
            subset = oil_points.loc[mask.loc[oil_points.index] & (oil_points["model_version"] == version)]
            return subset.set_index(["fold", "experiment_id"])["log_residual"].sort_index()

        g_primary = residuals(primary_mask, BASELINE_VERSION)
        o_primary = residuals(primary_mask, OIL_WISE_VERSION)
        g_guard = residuals(guard_mask, BASELINE_VERSION)
        o_guard = residuals(guard_mask, OIL_WISE_VERSION)
        dispersant_mask = points["fold"].str.startswith(GUARD_FOLD_PREFIX) & (
            points["fold"] != GUARD_FOLD_PREFIX + "Untreated"
        )
        g_dispersant = residuals(dispersant_mask, BASELINE_VERSION)
        o_dispersant = residuals(dispersant_mask, OIL_WISE_VERSION)

        primary_global = _log_rmse(g_primary)
        primary_oil_wise = _log_rmse(o_primary)
        improvement = 1.0 - primary_oil_wise / primary_global if primary_global > 0 else 0.0
        wins = int((o_primary.abs() < g_primary.abs()).sum())
        guard_global = _log_rmse(g_guard)
        guard_oil_wise = _log_rmse(o_guard)
        guard_ratio = guard_oil_wise / guard_global if guard_global > 0 else np.inf

        passes_improvement = improvement >= MIN_IMPROVEMENT
        passes_wins = wins >= MIN_POINT_WINS
        passes_guard = guard_ratio <= MAX_GUARD_RATIO
        oil_wise = passes_improvement and passes_wins and passes_guard

        # Alternative scenario for the report: guard on dispersant holdouts only.
        dispersant_ratio = _log_rmse(o_dispersant) / _log_rmse(g_dispersant)
        oil_wise_alternative = (
            passes_improvement and passes_wins and dispersant_ratio <= MAX_GUARD_RATIO
        )

        if oil_wise:
            reason = (
                f"Oil-wise: {improvement:.0%} lower error on scale/gas holdouts, "
                f"closer on {wins} of {len(o_primary)} points, "
                f"treatment holdouts within {guard_ratio:.2f}x of global."
            )
        else:
            failed = []
            if not passes_improvement:
                failed.append(f"improvement {improvement:.0%} < {MIN_IMPROVEMENT:.0%}")
            if not passes_wins:
                failed.append(f"closer on only {wins} of {len(o_primary)} points")
            if not passes_guard:
                failed.append(f"treatment holdouts {guard_ratio:.2f}x worse than global")
            reason = "Global: " + "; ".join(failed) + "."

        oil_folds = folds.loc[
            (folds["oil_id"] == oil_id) & (folds["model_version"] == OIL_WISE_VERSION)
        ]
        rows.append(
            {
                "oil_id": int(oil_id),
                "recommended_version": OIL_WISE_VERSION if oil_wise else BASELINE_VERSION,
                "primary_log_rmse_global": primary_global,
                "primary_log_rmse_oil_wise": primary_oil_wise,
                "primary_improvement": improvement,
                "primary_point_wins": wins,
                "primary_points": len(o_primary),
                "guard_log_rmse_global": guard_global,
                "guard_log_rmse_oil_wise": guard_oil_wise,
                "guard_ratio": guard_ratio,
                "guard_points": len(o_guard),
                "passes_improvement": passes_improvement,
                "passes_point_wins": passes_wins,
                "passes_guard": passes_guard,
                "guard_ratio_dispersant_only": dispersant_ratio,
                "recommended_if_guard_dispersant_only": (
                    OIL_WISE_VERSION if oil_wise_alternative else BASELINE_VERSION
                ),
                # Diagnostic only: spread of the oil-wise coefficients across folds.
                "oil_wise_a_cv": float(oil_folds["a_optimized"].std() / oil_folds["a_optimized"].abs().mean()),
                "oil_wise_b_range": float(oil_folds["b_optimized"].max() - oil_folds["b_optimized"].min()),
                "reason": reason,
            }
        )
    return pd.DataFrame(rows)
