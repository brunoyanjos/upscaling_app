import pandas as pd

from upscaling_app import paths
from upscaling_app.analysis.ssdi.selection.analysis import SelectionResult


def save_selection_result(result: SelectionResult) -> None:
    """Write the selection workbook read by the GUI (sheet ``decisions``)."""
    output = paths.SSDI_SELECTION_RESULTS_PATH
    output.parent.mkdir(parents=True, exist_ok=True)

    tables = {
        "decisions": result.decisions,
        "guard_by_treatment": result.guard_by_treatment,
        "folds": result.folds,
        "points": result.points,
        "criteria": result.criteria,
    }

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, table in tables.items():
            table.to_excel(writer, sheet_name=sheet_name, index=False)
