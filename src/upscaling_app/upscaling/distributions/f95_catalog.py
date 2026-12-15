"""Read the persisted laboratory F95 calibration and selection decisions.

No fitting, selection heuristics or literature defaults are used at runtime.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import pandas as pd

from upscaling_app import paths

SCHEMA_VERSION = "f95-selection-v1"
GLOBAL = "Global mean"
MECHANISM = "Mechanism mean"
OIL_MECHANISM = "Oil-Mechanism-wise median"
MODELS = (GLOBAL, MECHANISM, OIL_MECHANISM)
MECHANISMS = ("Untreated", "SSDI", "SSMD")
UNKNOWN = "__unknown__"


def selection_results_path() -> Path:
    return paths.DISTRIBUTION_F95_ANALYSIS_DIR / "selection" / "results.xlsx"


@dataclass(frozen=True)
class F95Choice:
    f95: float
    model: str
    mechanism: str
    oil_id: str | None
    mode: str
    validation_scope: str
    reason: str
    comparisons: tuple[dict, ...]
    calibration_version: str


class F95Catalog:
    """Load once and resolve repeatedly, for both the CLI and GUI."""

    def __init__(self, path: Path | None = None):
        path = selection_results_path() if path is None else Path(path)
        tables = pd.read_excel(path, sheet_name=["decisions", "coefficients", "comparisons", "criteria"],
                               dtype={"oil_id": str}, keep_default_na=False)
        self._load_frames(tables, source=str(path))

    @classmethod
    def from_frames(cls, *, decisions: pd.DataFrame, coefficients: pd.DataFrame,
                    comparisons: pd.DataFrame, criteria: pd.DataFrame,
                    source: str) -> F95Catalog:
        """Use the same operational contract for a read-only SQLite bundle."""
        catalog = cls.__new__(cls)
        catalog._load_frames(dict(decisions=decisions, coefficients=coefficients,
                                  comparisons=comparisons, criteria=criteria), source=source)
        return catalog

    def _load_frames(self, tables: dict[str, pd.DataFrame], *, source: str) -> None:
        self.source = source
        self.decisions = tables["decisions"].copy()
        self.coefficients = tables["coefficients"].copy()
        self.comparisons = tables["comparisons"].copy()
        if tables["criteria"].criterion.duplicated().any():
            raise ValueError("Duplicated F95 criteria.")
        criteria = tables["criteria"].set_index("criterion")["value"]
        # Criteria are persisted as text in SQLite; expose the same type for both sources.
        self.criteria = {str(key): str(value) for key, value in criteria.items()}
        if criteria.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Incompatible F95 catalog; rerun F95 selection.")
        self.calibration_version = str(criteria["source_sha256"])
        if self.decisions.duplicated(["oil_id", "mechanism"]).any():
            raise ValueError("Duplicated F95 decisions.")
        if self.coefficients.duplicated(["model", "oil_id", "mechanism"]).any():
            raise ValueError("Duplicated F95 coefficients.")
        if not self.decisions.selected_model.isin(MODELS).all():
            raise ValueError("Unsupported model in F95 catalog.")
        if not self.coefficients.model.isin(MODELS).all():
            raise ValueError("Unsupported F95 coefficient model.")
        self.known_oils = set(self.decisions.oil_id) - {UNKNOWN}
        expected = {(o, m) for o in self.known_oils | {UNKNOWN} for m in MECHANISMS}
        if set(zip(self.decisions.oil_id, self.decisions.mechanism)) != expected:
            raise ValueError("Incomplete F95 decisions.")

    def resolve(self, *, mechanism: str, oil_id: str | int | None = None,
                mode: str = "Automatic") -> F95Choice:
        if mechanism not in MECHANISMS:
            raise ValueError(f"Unsupported mechanism: {mechanism}")
        if mode not in ("Automatic", *MODELS):
            raise ValueError(f"Unsupported F95 model: {mode}")
        oil = str(oil_id) if oil_id is not None else UNKNOWN
        if oil == UNKNOWN and oil_id is not None:
            raise ValueError("Reserved oil ID.")
        known = oil in self.known_oils
        key = oil if known else UNKNOWN
        decision = self.decisions.loc[(self.decisions.oil_id == key) &
                                      (self.decisions.mechanism == mechanism)].iloc[0]
        model = decision.selected_model if mode == "Automatic" else mode
        if model == OIL_MECHANISM and not known:
            raise ValueError("Oil-Mechanism-wise requires a calibrated oil.")
        coef_oil = oil if model == OIL_MECHANISM else UNKNOWN
        coef_mechanism = "All" if model == GLOBAL else mechanism
        table = self.coefficients
        row = table.loc[(table.model == model) & (table.oil_id == coef_oil) &
                        (table.mechanism == coef_mechanism)]
        if len(row) != 1:
            raise ValueError("Missing or duplicated F95 coefficient.")
        value = float(row.iloc[0].f95)
        if not isfinite(value) or value < 1:
            raise ValueError("Invalid F95 coefficient.")
        if mode == "Automatic" and abs(value - float(decision.f95)) > 1e-10:
            raise ValueError("F95 decision and coefficient are inconsistent.")
        comparisons = self.comparisons.loc[(self.comparisons.oil_id == key) &
                                           (self.comparisons.mechanism == mechanism)]
        return F95Choice(value, model, mechanism, None if oil_id is None else str(oil_id), mode,
                         str(decision.validation_scope),
                         str(decision.reason) if mode == "Automatic" else "Manual model override.",
                         tuple(comparisons.to_dict("records")), self.calibration_version)
