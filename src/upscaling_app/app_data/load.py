"""Load everything the GUI needs, from the application database or the spreadsheets.

Order of preference:
1. the file named by the ``UPSCALING_APP_DATABASE`` environment variable;
2. ``data/app/upscaling_app.sqlite`` (``paths.APP_DATABASE_PATH``);
3. the spreadsheets in ``data/database`` and ``data/results`` (development).

The database is opened read-only, so the app never changes it and can run from
a folder the user cannot write to.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from upscaling_app import paths
from upscaling_app.app_data.dispersion_catalogs import (
    DispersionCatalogs, catalogs_from_frames, database_frames, spreadsheet_frames,
)
from upscaling_app.app_data.schema import SCHEMA_VERSION
from upscaling_app.upscaling.ssdi.io.data import load_ift_references, load_oil_properties
from upscaling_app.upscaling.ssdi.model_catalog import (
    GLOBAL_MODEL_NAMES,
    ModelSelection,
    load_global_calibrations,
    load_model_selection,
    load_oil_wise_calibrations,
    model_selection_from_frames,
)

DATABASE_ENV_VAR = "UPSCALING_APP_DATABASE"
OIL_WISE_VERSION = "jax_oil_wise"


class AppDataError(RuntimeError):
    """The application database cannot be used (missing, outdated or damaged)."""


@dataclass(frozen=True)
class DataOrigin:
    """Where the data came from, as shown in the interface."""

    kind: str  # "database" or "spreadsheets"
    path: Path
    calibration_label: str
    selection_label: str


@dataclass(frozen=True)
class AppData:
    calibrations: dict[str, tuple[float, float]]
    oils: pd.DataFrame
    ift_references: dict[tuple[int, str], float]
    oil_wise_calibrations: dict[int, tuple[float, float]]
    model_selection: ModelSelection | None
    origin: DataOrigin
    dispersion: DispersionCatalogs = DispersionCatalogs()

    @property
    def ssmd_catalog(self):
        return self.dispersion.ssmd

    @property
    def f95_catalog(self):
        return self.dispersion.f95

    def create_ssmd_service(self):
        """Compose the existing A/B catalogue with the loaded SSMD and F95 data."""
        if self.ssmd_catalog is None:
            raise AppDataError("SSMD calibrations unavailable. Run 'upscaling ssmd global', "
                               "'upscaling ssmd oil-wise' and rebuild the application bundle.")
        from upscaling_app.gui.ssdi.calibration_catalog import CalibrationCatalog
        from upscaling_app.upscaling.ssmd.field_service import SSMDFieldService

        ab = CalibrationCatalog(self.calibrations, self.oil_wise_calibrations, self.model_selection,
                                calibration_source=self.origin.calibration_label,
                                selection_source=self.origin.selection_label)
        return SSMDFieldService(ab_catalog=ab, ssmd_catalog=self.ssmd_catalog, f95_catalog=self.f95_catalog)


def default_database_path() -> Path:
    override = os.environ.get(DATABASE_ENV_VAR)
    return Path(override).expanduser() if override else paths.APP_DATABASE_PATH


def _connect_read_only(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise AppDataError(f"Application database not found: {path}")
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        return sqlite3.connect(uri, uri=True)
    except sqlite3.Error as error:
        raise AppDataError(f"Cannot open the application database {path}: {error}") from error


def _check_schema(connection: sqlite3.Connection, path: Path) -> None:
    try:
        row = connection.execute(
            "SELECT value FROM metadata WHERE key = 'schema_version'"
        ).fetchone()
    except sqlite3.DatabaseError as error:
        raise AppDataError(f"{path} is not an application database: {error}") from error
    found = int(row[0]) if row else None
    if found != SCHEMA_VERSION:
        raise AppDataError(
            f"{path} has schema version {found}, this app expects {SCHEMA_VERSION}. "
            "Rebuild it with 'upscaling database bundle'."
        )


def load_from_database(path: Path | None = None) -> AppData:
    path = Path(path) if path is not None else default_database_path()
    with closing(_connect_read_only(path)) as connection:
        _check_schema(connection, path)

        def frame(query: str) -> pd.DataFrame:
            return pd.read_sql_query(query, connection)

        oils = frame("SELECT * FROM oils ORDER BY oil_id")
        if oils.empty:
            raise AppDataError(f"{path} has no oils.")

        ift = frame("SELECT oil_id, treatment, ift FROM ift_references")
        ift_references = {
            (int(row.oil_id), row.treatment): float(row.ift) for row in ift.itertuples(index=False)
        }

        rows = frame("SELECT model_version, oil_id, a_coef, b_coef FROM ssdi_calibrations")
        global_rows = rows[rows["oil_id"].isna()]
        calibrations = {
            row.model_version: (float(row.a_coef), float(row.b_coef))
            for row in global_rows.itertuples(index=False)
        }
        missing = [name for name in GLOBAL_MODEL_NAMES if name not in calibrations]
        if missing:
            raise AppDataError(f"{path} is missing calibrations: {missing}")

        oil_wise_rows = rows[rows["model_version"].eq(OIL_WISE_VERSION) & rows["oil_id"].notna()]
        oil_wise = {
            int(row.oil_id): (float(row.a_coef), float(row.b_coef))
            for row in oil_wise_rows.itertuples(index=False)
        }
        if not oil_wise:
            raise AppDataError(f"{path} has no oil-wise calibrations.")

        decisions = frame("SELECT * FROM ssdi_model_selection ORDER BY oil_id")
        selection = None
        if not decisions.empty:
            criteria = frame("SELECT criterion, value, meaning FROM ssdi_selection_criteria")
            try:
                selection = model_selection_from_frames(decisions, criteria)
            except ValueError as error:
                raise AppDataError(f"{path}: {error}") from error

        try:
            dispersion = catalogs_from_frames(*database_frames(connection), oils, database=path)
        except (ValueError, KeyError, sqlite3.Error, pd.errors.DatabaseError) as error:
            raise AppDataError(f"{path}: invalid SSMD/F95 data: {error}") from error

    label = path.name
    return AppData(
        calibrations=calibrations,
        oils=oils,
        ift_references=ift_references,
        oil_wise_calibrations=oil_wise,
        model_selection=selection,
        dispersion=dispersion,
        origin=DataOrigin(
            kind="database",
            path=path,
            calibration_label=f"{label} · ssdi_calibrations",
            selection_label=f"{label} · ssdi_model_selection",
        ),
    )


def load_from_spreadsheets() -> AppData:
    """Read the analysis spreadsheets directly (development checkout)."""
    oils = load_oil_properties()
    dispersion = catalogs_from_frames(*spreadsheet_frames(), oils)
    return AppData(
        dispersion=dispersion,
        calibrations=load_global_calibrations(paths.SSDI_PREDICTIONS_PATH),
        oils=oils,
        ift_references=load_ift_references(),
        oil_wise_calibrations=load_oil_wise_calibrations(
            paths.SSDI_PREDICTIONS_PATH,
            paths.EXPERIMENTS_DATABASE,
        ),
        model_selection=load_model_selection(paths.SSDI_SELECTION_RESULTS_PATH),
        origin=DataOrigin(
            kind="spreadsheets",
            path=paths.DATA_DIR,
            calibration_label=_display(paths.SSDI_PREDICTIONS_PATH),
            selection_label=_display(paths.SSDI_SELECTION_RESULTS_PATH),
        ),
    )


def load_app_data() -> AppData:
    """The database when there is one, otherwise the spreadsheets."""
    path = default_database_path()
    if path.is_file():
        return load_from_database(path)
    if os.environ.get(DATABASE_ENV_VAR):
        raise AppDataError(f"{DATABASE_ENV_VAR} points to a missing file: {path}")
    return load_from_spreadsheets()


def stale_sources(path: Path | None = None) -> list[str]:
    """Source files that changed since the database was built.

    Only files present on this computer are compared, so an installed copy
    without the spreadsheets never reports anything.
    """
    from upscaling_app.app_data.build import file_sha256, source_files

    path = Path(path) if path is not None else default_database_path()
    with closing(_connect_read_only(path)) as connection:
        recorded = dict(connection.execute("SELECT name, sha256 FROM sources").fetchall())

    changed = []
    for source in source_files():
        if not source.path.exists() or source.name not in recorded:
            continue
        if recorded[source.name] != file_sha256(source.path):
            changed.append(source.name)
    return changed


def _display(path: Path) -> str:
    try:
        return path.resolve().relative_to(paths.ROOT_DIR.resolve()).as_posix()
    except ValueError:
        return str(path)
