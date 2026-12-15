from __future__ import annotations

import argparse
from pathlib import Path


def _run_database_build(
    args: argparse.Namespace,
) -> None:
    from upscaling_app.database.build import build_database

    build_database()


def _run_database_bundle(
    args: argparse.Namespace,
) -> None:
    from upscaling_app.app_data import build_app_database

    report = build_app_database(args.output)

    print(f"Application database written to {report.path}")
    print(f"Size: {report.size_bytes / 1024:.0f} KB")
    for table, count in report.row_counts.items():
        print(f"  {table:<26} {count:>6} rows")
    if report.missing_optional:
        print("Optional sources not found (tables left empty): " + ", ".join(report.missing_optional))


def register_database_commands(
    subparsers: argparse._SubParsersAction,
) -> None:
    database_parser = subparsers.add_parser(
        "database",
        help="Database operations.",
    )

    commands = database_parser.add_subparsers(
        dest="database_command",
        required=True,
    )

    build_parser = commands.add_parser(
        "build",
        help="Build normalized databases from raw data.",
    )

    build_parser.set_defaults(
        handler=_run_database_build,
    )

    bundle_parser = commands.add_parser(
        "bundle",
        help="Pack everything the GUI reads into one SQLite file.",
    )

    bundle_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Destination file (default: data/app/upscaling_app.sqlite).",
    )

    bundle_parser.set_defaults(
        handler=_run_database_bundle,
    )
