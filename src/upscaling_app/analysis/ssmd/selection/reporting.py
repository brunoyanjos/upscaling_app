from upscaling_app.analysis.ssmd.selection.analysis import (
    MAX_GUARD_RATIO, MIN_IMPROVEMENT, MIN_POINT_WINS, SelectionResult,
)
from upscaling_app.upscaling.ssmd.versions import OIL_WISE_FACTOR_VERSION


def print_selection_report(result: SelectionResult) -> None:
    print("\nSSMD model selection — global vs oil-wise (laboratory dR)")
    print(f"Primary: >= {MIN_IMPROVEMENT:.0%} improvement and >= {MIN_POINT_WINS}/6 point wins.")
    print(f"Guard: pooled relative-intensity log-RMSE ratio <= {MAX_GUARD_RATIO:.2f}.")
    columns = ["oil_id", "recommended_version", "primary_log_rmse_global", "primary_log_rmse_oil_wise", "primary_improvement", "primary_point_wins", "guard_ratio"]
    print(result.decisions[columns].to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    count = int(result.decisions["recommended_version"].eq(OIL_WISE_FACTOR_VERSION).sum())
    print(f"\nOil-wise recommended for {count} of {len(result.decisions)} oils.")
    print("Retrospective selection; no independent field-scale validation.")
