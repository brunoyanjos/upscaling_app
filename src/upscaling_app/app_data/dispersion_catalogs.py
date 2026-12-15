"""Operational SSMD/F95 bundle data. Research spreadsheets remain upstream."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from upscaling_app import paths
from upscaling_app.upscaling.distributions.f95_catalog import (
    F95Catalog, MECHANISMS, MODELS, UNKNOWN, selection_results_path,
)
from upscaling_app.upscaling.ssmd.model_catalog import SSMDModelCatalog
from upscaling_app.upscaling.ssmd.versions import GLOBAL_CD_VERSION, OIL_WISE_FACTOR_VERSION

SSMD_TABLES = {
    "calibrations": "ssmd_calibrations", "decisions": "ssmd_model_selection",
    "guard_by_intensity": "ssmd_selection_guard", "criteria": "ssmd_selection_criteria",
}
F95_TABLES = {key: f"f95_{key}" for key in ("coefficients", "decisions", "comparisons", "criteria")}


@dataclass(frozen=True)
class DispersionCatalogs:
    ssmd: SSMDModelCatalog | None = None
    f95: F95Catalog | None = None


def _ssmd_frames() -> dict[str, pd.DataFrame]:
    calibration = paths.SSMD_CALIBRATIONS_PATH
    selection = paths.SSMD_SELECTION_RESULTS_PATH
    if not calibration.exists():
        if selection.exists():
            raise ValueError("SSMD selection exists without calibrations; run 'upscaling ssmd global' and 'upscaling ssmd oil-wise'.")
        return {}
    coefficients = pd.read_excel(calibration)
    coefficients = coefficients.loc[coefficients.ssmd_model_version.isin((GLOBAL_CD_VERSION, OIL_WISE_FACTOR_VERSION))].copy()
    frames = {"calibrations": coefficients}
    if selection.exists():
        frames.update(pd.read_excel(selection, sheet_name=["decisions", "guard_by_intensity", "criteria"]))
    return frames


def _f95_frames() -> dict[str, pd.DataFrame]:
    path = selection_results_path()
    if not path.exists():
        return {}
    return pd.read_excel(path, sheet_name=list(F95_TABLES), dtype={"oil_id": str}, keep_default_na=False)


def spreadsheet_frames() -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    return _ssmd_frames(), _f95_frames()


def catalogs_from_frames(ssmd: dict[str, pd.DataFrame], f95: dict[str, pd.DataFrame],
                         oils: pd.DataFrame, *, database: Path | None = None) -> DispersionCatalogs:
    """Load and validate using existing scientific catalogue implementations."""
    ids = set(oils.oil_id.astype(int))
    mechanical = stability = None
    if ssmd:
        calibration_source = str(paths.SSMD_CALIBRATIONS_PATH) if database is None else f"{database} · ssmd_calibrations"
        selection_source = str(paths.SSMD_SELECTION_RESULTS_PATH) if database is None else f"{database} · ssmd_model_selection"
        mechanical = SSMDModelCatalog(ssmd["calibrations"], ssmd.get("decisions"), ssmd.get("criteria"),
                                      calibration_source=calibration_source, selection_source=selection_source)
        if (set(mechanical.oil_wise_factors) | set(mechanical.decisions)) - ids:
            raise ValueError("SSMD catalogue refers to oils outside the oil database.")
    if f95:
        source = str(selection_results_path()) if database is None else f"{database} · f95_coefficients"
        stability = F95Catalog.from_frames(**f95, source=source)
        allowed = {str(oil) for oil in ids} | {UNKNOWN}
        for table in (stability.decisions, stability.coefficients, stability.comparisons):
            if set(table.oil_id) - allowed:
                raise ValueError("F95 catalogue refers to oils outside the oil database.")
        # Fail early for inconsistent persisted choices, not during prediction.
        for oil in (None, *sorted(stability.known_oils)):
            for mechanism in MECHANISMS:
                for mode in ("Automatic", *(MODELS if oil is not None else MODELS[:2])):
                    stability.resolve(oil_id=oil, mechanism=mechanism, mode=mode)
    return DispersionCatalogs(mechanical, stability)


def database_frames(connection: sqlite3.Connection) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    def read(tables):
        return {key: pd.read_sql_query(f"SELECT * FROM {table}", connection) for key, table in tables.items()}

    ssmd = read(SSMD_TABLES)
    if ssmd["calibrations"].empty:
        if any(not table.empty for table in ssmd.values()):
            raise ValueError("SSMD tables are incomplete: calibrations are missing.")
        ssmd = {}
    elif ssmd["decisions"].empty and ssmd["criteria"].empty and ssmd["guard_by_intensity"].empty:
        ssmd = {"calibrations": ssmd["calibrations"]}
    elif any(ssmd[key].empty for key in ("decisions", "criteria", "guard_by_intensity")):
        raise ValueError("SSMD selection tables are incomplete.")
    f95 = read(F95_TABLES)
    if all(table.empty for table in f95.values()):
        f95 = {}
    elif any(table.empty for table in f95.values()):
        raise ValueError("F95 tables are incomplete.")
    # Preserve comparison flags as booleans just as in the workbook.
    if f95:
        for col in ("improvement_pass", "consistency_pass", "guard_pass", "passed"):
            f95["comparisons"][col] = f95["comparisons"][col].astype(bool)
    return ssmd, f95
