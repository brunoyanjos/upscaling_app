"""Build the application database from the spreadsheets.

The spreadsheets stay the working format of the analysis pipeline; this step
packs what the GUI needs into one SQLite file (``upscaling database bundle``).
The file is written to a temporary name and swapped in at the end, so a
failed build never leaves a half-written database behind.
"""

from __future__ import annotations

import hashlib
import math
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np
import pandas as pd

from upscaling_app import paths
from upscaling_app.app_data.dispersion_catalogs import (
    F95_TABLES, SSMD_TABLES, catalogs_from_frames, database_frames, spreadsheet_frames,
)
from upscaling_app.upscaling.distributions.f95_catalog import selection_results_path
from upscaling_app.app_data.schema import SCHEMA, SCHEMA_VERSION, TABLES
from upscaling_app.upscaling.ssdi.io.data import load_ift_references
from upscaling_app.upscaling.ssdi.model_catalog import (
    load_global_calibrations,
    load_model_selection,
    load_oil_wise_calibrations,
)


@dataclass(frozen=True)
class SourceFile:
    name: str
    path: Path
    required: bool


def source_files() -> tuple[SourceFile, ...]:
    """Every file the application database is built from."""
    return (
        SourceFile("oil_properties", paths.OIL_PROPERTIES_DATABASE, True),
        SourceFile("experiments", paths.EXPERIMENTS_DATABASE, True),
        SourceFile("distributions", paths.DISTRIBUTIONS_DATABASE, False),
        SourceFile("ssdi_predictions", paths.SSDI_PREDICTIONS_PATH, True),
        SourceFile("ssdi_selection", paths.SSDI_SELECTION_RESULTS_PATH, False),
        SourceFile("ssmd_calibrations", paths.SSMD_CALIBRATIONS_PATH, False),
        SourceFile("ssmd_selection", paths.SSMD_SELECTION_RESULTS_PATH, False),
        SourceFile("f95_selection", selection_results_path(), False),
    )


@dataclass(frozen=True)
class BuildReport:
    path: Path
    row_counts: dict[str, int]
    missing_optional: tuple[str, ...]

    @property
    def size_bytes(self) -> int:
        return self.path.stat().st_size


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _app_version() -> str:
    try:
        return version("upscaling-app")
    except PackageNotFoundError:
        return "0.1.0"


def _sql_value(value):
    """Python value SQLite can store: NaN -> NULL, numpy scalars -> builtins."""
    if value is None:
        return None
    if isinstance(value, (np.bool_, bool)):
        return int(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return None if math.isnan(value) else value
    if isinstance(value, float) and math.isnan(value):
        return None
    if pd.isna(value):
        return None
    return value


def _table_columns(connection: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]


def _insert_frame(
    connection: sqlite3.Connection,
    table: str,
    frame: pd.DataFrame,
    *,
    source: str,
) -> int:
    """Insert the table's columns from ``frame``; extra columns are ignored."""
    columns = _table_columns(connection, table)
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"{source} is missing columns for '{table}': {missing}")

    rows = [
        tuple(_sql_value(value) for value in row)
        for row in frame[columns].itertuples(index=False, name=None)
    ]
    placeholders = ", ".join("?" for _ in columns)
    connection.executemany(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        rows,
    )
    return len(rows)


def _calibration_frame() -> pd.DataFrame:
    global_calibrations = load_global_calibrations(paths.SSDI_PREDICTIONS_PATH)
    oil_wise = load_oil_wise_calibrations(
        paths.SSDI_PREDICTIONS_PATH,
        paths.EXPERIMENTS_DATABASE,
    )
    rows = [
        {"model_version": name, "oil_id": None, "a_coef": a, "b_coef": b}
        for name, (a, b) in global_calibrations.items()
    ]
    rows += [
        {"model_version": "jax_oil_wise", "oil_id": oil_id, "a_coef": a, "b_coef": b}
        for oil_id, (a, b) in sorted(oil_wise.items())
    ]
    return pd.DataFrame(rows)


def _ift_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"oil_id": oil_id, "treatment": treatment, "ift": ift}
            for (oil_id, treatment), ift in sorted(load_ift_references().items())
        ]
    )


def build_app_database(output: Path | None = None) -> BuildReport:
    """Write the application database and return what went into it."""
    output = Path(output) if output is not None else paths.APP_DATABASE_PATH
    files = source_files()

    missing_required = [f"{f.name}: {f.path}" for f in files if f.required and not f.path.exists()]
    if missing_required:
        raise FileNotFoundError(
            "Cannot build the application database; missing source files:\n  "
            + "\n  ".join(missing_required)
        )
    missing_optional = tuple(f.name for f in files if not f.path.exists())

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    temporary.unlink(missing_ok=True)

    connection = sqlite3.connect(temporary)
    try:
        connection.executescript(SCHEMA)

        connection.executemany(
            "INSERT INTO metadata (key, value) VALUES (?, ?)",
            [
                ("schema_version", str(SCHEMA_VERSION)),
                ("built_at", datetime.now(timezone.utc).isoformat(timespec="seconds")),
                ("app_version", _app_version()),
            ],
        )

        for source in files:
            exists = source.path.exists()
            stat = source.path.stat() if exists else None
            connection.execute(
                "INSERT INTO sources (name, path, sha256, size, modified) VALUES (?, ?, ?, ?, ?)",
                (
                    source.name,
                    _relative(source.path),
                    file_sha256(source.path) if exists else None,
                    stat.st_size if stat else None,
                    datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds")
                    if stat
                    else None,
                ),
            )

        oils = pd.read_excel(paths.OIL_PROPERTIES_DATABASE)
        if oils["oil_id"].duplicated().any():
            raise ValueError("Duplicated oil IDs in oil_properties.xlsx")
        _insert_frame(connection, "oils", oils, source="oil_properties.xlsx")

        experiments = pd.read_excel(paths.EXPERIMENTS_DATABASE)
        _insert_frame(
            connection, "experiments", experiments, source="experiments.xlsx"
        )

        if paths.DISTRIBUTIONS_DATABASE.exists():
            distributions = pd.read_excel(paths.DISTRIBUTIONS_DATABASE)
            _insert_frame(
                connection, "distributions", distributions, source="distributions.xlsx"
            )

        _insert_frame(
            connection, "ift_references", _ift_frame(), source="experiments.xlsx"
        )
        _insert_frame(
            connection, "ssdi_calibrations", _calibration_frame(), source="predictions.xlsx"
        )

        if paths.SSDI_SELECTION_RESULTS_PATH.exists():
            # Validates the decisions the same way the GUI always has.
            load_model_selection(paths.SSDI_SELECTION_RESULTS_PATH)
            sheets = pd.read_excel(paths.SSDI_SELECTION_RESULTS_PATH, sheet_name=None)
            _insert_frame(
                connection, "ssdi_model_selection", sheets["decisions"], source="selection/results.xlsx"
            )
            if "guard_by_treatment" in sheets:
                _insert_frame(
                    connection,
                    "ssdi_selection_guard",
                    sheets["guard_by_treatment"],
                    source="selection/results.xlsx",
                )
            criteria = sheets["criteria"].astype({"value": str})
            _insert_frame(
                connection, "ssdi_selection_criteria", criteria, source="selection/results.xlsx"
            )

        ssmd, f95 = spreadsheet_frames()
        catalogs_from_frames(ssmd, f95, oils)
        for frames, tables in ((ssmd, SSMD_TABLES), (f95, F95_TABLES)):
            for key, frame in frames.items():
                if key == "criteria":
                    frame = frame.astype({"value": str})
                _insert_frame(connection, tables[key], frame, source=tables[key])
        # Verify the persisted representation with the same runtime readers.
        catalogs_from_frames(*database_frames(connection), oils, database=output)

        problems = connection.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            raise ValueError(f"Inconsistent references between tables: {problems[:5]}")

        connection.commit()
        connection.execute("VACUUM")
        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in TABLES
        }
    except BaseException:
        connection.close()
        temporary.unlink(missing_ok=True)
        raise
    connection.close()

    os.replace(temporary, output)
    return BuildReport(path=output, row_counts=counts, missing_optional=missing_optional)


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(paths.ROOT_DIR.resolve()).as_posix()
    except ValueError:
        return str(path)
