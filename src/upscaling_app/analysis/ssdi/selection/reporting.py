import pandas as pd

from upscaling_app.analysis.ssdi.selection.analysis import (
    MAX_GUARD_RATIO,
    MIN_IMPROVEMENT,
    MIN_POINT_WINS,
    SelectionResult,
)
from upscaling_app.upscaling.ssdi.versions import OIL_WISE_VERSION


def print_selection_report(result: SelectionResult) -> None:
    decisions = result.decisions

    print("\n" + "=" * 110)
    print("SSDI model selection — global vs oil-wise, per oil")
    print("=" * 110)

    print("\nCriteria")
    print(f"  Primary (scale + gas holdouts): oil-wise log-RMSE >= {MIN_IMPROVEMENT:.0%} lower")
    print(f"                                  and closer on >= {MIN_POINT_WINS} of 6 points")
    print(f"  Guard (treatment holdouts)    : oil-wise / global log-RMSE <= {MAX_GUARD_RATIO:.2f}")

    table = decisions[
        [
            "oil_id",
            "recommended_version",
            "primary_log_rmse_global",
            "primary_log_rmse_oil_wise",
            "primary_improvement",
            "primary_point_wins",
            "guard_ratio",
        ]
    ]
    print("\nDecisions")
    print(
        table.to_string(
            index=False,
            formatters={
                "primary_log_rmse_global": "{:.3f}".format,
                "primary_log_rmse_oil_wise": "{:.3f}".format,
                "primary_improvement": "{:+.0%}".format,
                "guard_ratio": "{:.2f}".format,
            },
        )
    )

    chosen = int((decisions["recommended_version"] == OIL_WISE_VERSION).sum())
    print(f"\nOil-wise recommended for {chosen} of {len(decisions)} oils.")

    alternative = int(
        (decisions["recommended_if_guard_dispersant_only"] == OIL_WISE_VERSION).sum()
    )
    print(
        f"If the guard used dispersant holdouts only: oil-wise for {alternative} "
        f"of {len(decisions)} oils."
    )

    print("\nGuard detail (oil-wise / global log-RMSE by held-out treatment)")
    detail = result.guard_by_treatment.pivot(
        index="oil_id",
        columns="held_out_treatment",
        values="ratio_oil_wise_to_global",
    )
    print(detail.to_string(float_format="{:.2f}".format))

    print("\nReasons")
    with pd.option_context("display.max_colwidth", None):
        for row in decisions.itertuples(index=False):
            print(f"  {row.oil_id}: {row.reason}")
