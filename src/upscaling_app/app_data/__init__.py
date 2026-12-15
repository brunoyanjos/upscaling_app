"""Application database: one SQLite file with everything the GUI reads.

Build it with ``upscaling database bundle``; the GUI loads it with
``load_app_data()`` and falls back to the spreadsheets when it is absent.
"""

from upscaling_app.app_data.build import BuildReport, build_app_database
from upscaling_app.app_data.load import (
    DATABASE_ENV_VAR,
    AppData,
    AppDataError,
    DataOrigin,
    default_database_path,
    load_app_data,
    load_from_database,
    load_from_spreadsheets,
    stale_sources,
)

__all__ = [
    "DATABASE_ENV_VAR",
    "AppData",
    "AppDataError",
    "BuildReport",
    "DataOrigin",
    "build_app_database",
    "default_database_path",
    "load_app_data",
    "load_from_database",
    "load_from_spreadsheets",
    "stale_sources",
]
