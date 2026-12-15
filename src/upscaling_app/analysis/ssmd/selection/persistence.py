from dataclasses import fields
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from upscaling_app import paths
from upscaling_app.analysis.ssmd.selection.analysis import SelectionResult


def save_selection_result(result: SelectionResult, output: Path | None = None) -> Path:
    output = Path(output) if output is not None else paths.SSMD_SELECTION_RESULTS_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".xlsx", delete=False) as file:
        temporary = Path(file.name)
    try:
        with pd.ExcelWriter(temporary, engine="openpyxl") as writer:
            for field in fields(result):
                getattr(result, field.name).to_excel(writer, sheet_name=field.name, index=False)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return output
