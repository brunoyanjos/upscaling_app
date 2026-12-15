from upscaling_app.analysis.distributions.f95.selection.analysis import SelectionResult, run_f95_selection
from upscaling_app.analysis.distributions.f95.selection.persistence import load_selection_source, save_selection_result
from upscaling_app.analysis.distributions.f95.selection.reporting import print_selection_report


def run_f95_selection_analysis() -> SelectionResult:
    tables, digest = load_selection_source()
    return run_f95_selection(tables["evaluation"], tables["validation"], tables["regime_validation"],
                             source_sha256=digest)


def run_f95_selection_workflow() -> SelectionResult:
    result = run_f95_selection_analysis()
    path = save_selection_result(result)
    print_selection_report(result)
    print(f"\nResults: {path}")
    return result
