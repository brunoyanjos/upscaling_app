from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

GLOBAL_MODEL_NAMES = {
    "sintef_baseline": "SINTEF Reference",
    "jax_baseline_all": "Global — 10 oils",
    "jax_exclude_3016_4662_4665": "Retained — 7 oils",
}

MODEL_NAMES = {
    **GLOBAL_MODEL_NAMES,
    "jax_oil_wise": "Oil-wise",
}


def load_global_calibrations(
    predictions_path: Path,
) -> dict[str, tuple[float, float]]:
    """Load persisted SSDI coefficients without recalibration."""

    data = pd.read_excel(
        predictions_path,
        usecols=["model_version", "a_coef", "b_coef"],
    )

    calibrations = {}

    for version in GLOBAL_MODEL_NAMES:
        subset = data.loc[
            data["model_version"] == version,
            ["a_coef", "b_coef"],
        ]

        if subset.empty:
            raise ValueError(f"Missing calibration: {version}")

        coefficients = subset.to_numpy(dtype=float)

        if not np.isfinite(coefficients).all():
            raise ValueError(f"Invalid coefficients: {version}")

        if not np.allclose(
            coefficients,
            coefficients[0],
            rtol=1e-10,
            atol=1e-12,
        ):
            raise ValueError(f"Inconsistent stored coefficients: {version}")

        calibrations[version] = tuple(float(value) for value in coefficients[0])

    return calibrations


def load_oil_wise_calibrations(
    predictions_path: Path,
    experiments_path: Path,
) -> dict[int, tuple[float, float]]:
    """Load persisted oil-wise SSDI coefficients by oil_id."""

    predictions = pd.read_excel(
        predictions_path,
        usecols=[
            "experiment_id",
            "model_version",
            "a_coef",
            "b_coef",
        ],
    )

    predictions = predictions.loc[
        predictions["model_version"] == "jax_oil_wise",
        ["experiment_id", "a_coef", "b_coef"],
    ].copy()

    if predictions.empty:
        raise ValueError("No oil-wise calibrations found.")

    if predictions["experiment_id"].duplicated().any():
        raise ValueError("Duplicate oil-wise experiment IDs.")

    experiments = pd.read_excel(
        experiments_path,
        usecols=["experiment_id", "oil_id"],
    )

    if experiments["experiment_id"].duplicated().any():
        raise ValueError("Duplicate normalized experiment IDs.")

    joined = predictions.merge(
        experiments,
        on="experiment_id",
        how="left",
        validate="many_to_one",
        indicator=True,
    )

    if (joined["_merge"] != "both").any():
        raise ValueError("Oil-wise predictions contain unknown experiment IDs.")

    calibrations = {}

    for oil_id, group in joined.groupby("oil_id"):
        coefficients = group[["a_coef", "b_coef"]].to_numpy(dtype=float)

        if not np.isfinite(coefficients).all():
            raise ValueError(f"Invalid oil-wise coefficients: {oil_id}")

        if not np.allclose(
            coefficients,
            coefficients[0],
            rtol=1e-10,
            atol=1e-12,
        ):
            raise ValueError(f"Inconsistent oil-wise coefficients: {oil_id}")

        calibrations[int(oil_id)] = tuple(float(value) for value in coefficients[0])

    return calibrations


SELECTION_DECISION_COLUMNS = (
    "oil_id",
    "recommended_version",
    "primary_log_rmse_global",
    "primary_log_rmse_oil_wise",
    "primary_improvement",
    "primary_point_wins",
    "primary_points",
    "guard_log_rmse_global",
    "guard_log_rmse_oil_wise",
    "guard_ratio",
    "passes_improvement",
    "passes_point_wins",
    "passes_guard",
)


@dataclass(frozen=True)
class ModelSelection:
    """Per-oil global vs oil-wise recommendation (``analyze ssdi selection``)."""

    decisions: dict[int, dict]
    criteria: dict[str, float]


def load_model_selection(
    selection_path: Path,
) -> ModelSelection | None:
    """Load persisted model-selection results; None if not computed yet."""

    if not selection_path.exists():
        return None

    return model_selection_from_frames(
        pd.read_excel(selection_path, sheet_name="decisions"),
        pd.read_excel(selection_path, sheet_name="criteria"),
    )


BOOLEAN_DECISION_COLUMNS = (
    "passes_improvement",
    "passes_point_wins",
    "passes_guard",
)


def model_selection_from_frames(
    decisions: pd.DataFrame,
    criteria_table: pd.DataFrame,
) -> ModelSelection:
    """Validate the decision and criteria tables, wherever they were read from."""

    missing = set(SELECTION_DECISION_COLUMNS) - set(decisions.columns)
    if missing:
        raise ValueError(f"Model selection is missing columns: {sorted(missing)}")

    if decisions["oil_id"].duplicated().any():
        raise ValueError("Duplicate oil IDs in model selection.")

    unknown = set(decisions["recommended_version"]) - set(MODEL_NAMES)
    if unknown:
        raise ValueError(f"Unknown recommended versions: {sorted(unknown)}")

    decisions = decisions.copy()
    for column in BOOLEAN_DECISION_COLUMNS:
        decisions[column] = decisions[column].astype(bool)

    criteria = {}
    for row in criteria_table.itertuples(index=False):
        try:
            criteria[row.criterion] = float(row.value)
        except (TypeError, ValueError):
            continue

    return ModelSelection(
        decisions={
            int(row["oil_id"]): row for row in decisions.to_dict(orient="records")
        },
        criteria=criteria,
    )
