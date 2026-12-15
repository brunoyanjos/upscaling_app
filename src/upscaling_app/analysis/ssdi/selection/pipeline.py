from dataclasses import replace

from upscaling_app.analysis.ssdi.selection.analysis import (
    SelectionResult,
    load_selection_population,
    run_model_selection,
)
from upscaling_app.analysis.ssdi.selection.persistence import save_selection_result
from upscaling_app.analysis.ssdi.selection.reporting import print_selection_report
from upscaling_app.upscaling.ssdi.io.data import load_oil_properties


def _with_oil_names(result: SelectionResult) -> SelectionResult:
    names = load_oil_properties()[["oil_id", "oil_name"]]

    def named(table):
        table = table.merge(names, on="oil_id", how="left")
        columns = ["oil_id", "oil_name"] + [
            c for c in table.columns if c not in ("oil_id", "oil_name")
        ]
        return table[columns]

    return replace(
        result,
        decisions=named(result.decisions),
        guard_by_treatment=named(result.guard_by_treatment),
    )


def run_model_selection_workflow() -> SelectionResult:
    experiments = load_selection_population()
    result = _with_oil_names(run_model_selection(experiments))
    save_selection_result(result)
    print_selection_report(result)
    return result
