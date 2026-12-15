"""Terminal report for ordinary F95 selection runs."""
from upscaling_app.analysis.distributions.f95.selection.analysis import (
    MIN_IMPROVEMENT, MIN_WIN_FRACTION, MAX_GUARD_RATIO, SelectionResult,
)
from upscaling_app.upscaling.distributions.f95_catalog import UNKNOWN


def print_selection_report(result: SelectionResult) -> None:
    print("\n" + "=" * 86)
    print("F95 automatic selection — experimental calibrations only")
    print("=" * 86)
    print(f"Criteria: RMSE reduction >= {MIN_IMPROVEMENT:.0%}; "
          f"point wins >= {MIN_WIN_FRACTION:.2%}; relative limit RMSE ratio <= {MAX_GUARD_RATIO:.2f}.")
    print("Limit relative error = measured F95 / predicted F95 - 1 (positive = limit overestimate).")
    print("Global and mechanism: mean; oil-mechanism: median. Equal errors are not wins.")
    for key, label in [(False, "Unknown oils — leave-one-oil-out"), (True, "Known oils — leave-one-release-regime-out")]:
        data = result.decisions.loc[result.decisions.oil_id.ne(UNKNOWN).eq(key)].copy()
        cols = ["oil_id", "mechanism", "selected_model", "f95", "n", "rmse", "mae", "limit_rmse", "limit_bias"]
        data.loc[data.oil_id.eq(UNKNOWN), "oil_id"] = "Unknown"
        print(f"\n{label}")
        print(data[cols].to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print("\nSelection checks (relative improvement; wins; physical guard)")
    checks = result.comparisons.copy()
    checks.loc[checks.oil_id.eq(UNKNOWN), "oil_id"] = "Unknown"
    cols = ["oil_id", "mechanism", "baseline", "candidate", "relative_improvement", "point_wins",
            "required_wins", "guard_ratio", "improvement_pass", "consistency_pass", "guard_pass", "passed"]
    print(checks[cols].to_string(index=False, formatters={"relative_improvement": "{:+.1%}".format,
                                                        "guard_ratio": "{:.3f}".format}))
    print("\nRetrospective laboratory selection. The selection policy itself has not been independently validated.")
    print("No field-scale validation is implied by the relative limit diagnostic.")
