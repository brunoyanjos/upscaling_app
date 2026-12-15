from upscaling_app.analysis.ssmd.selection.analysis import (
    SelectionResult, load_selection_population, run_model_selection,
)
from upscaling_app.analysis.ssmd.selection.persistence import save_selection_result
from upscaling_app.analysis.ssmd.selection.reporting import print_selection_report


def run_ssmd_selection_workflow() -> SelectionResult:
    result = run_model_selection(load_selection_population())
    output = save_selection_result(result)
    print_selection_report(result)
    print(f"Saved: {output}")
    return result
