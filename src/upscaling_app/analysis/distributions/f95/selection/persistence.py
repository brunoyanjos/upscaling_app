"""Read one analysis snapshot and persist the selection workbook atomically."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from upscaling_app import paths
from upscaling_app.analysis.distributions.f95.selection.analysis import SelectionResult
from upscaling_app.upscaling.distributions.f95_catalog import selection_results_path


def load_selection_source(path: Path | None = None):
    path = paths.DISTRIBUTION_F95_ANALYSIS_DIR / "results.xlsx" if path is None else Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found. Run 'upscaling analyze distributions f95' first.")
    snapshot = path.read_bytes()
    tables = pd.read_excel(BytesIO(snapshot), sheet_name=["evaluation", "validation", "regime_validation"],
                           dtype={"oil_id": str, "experiment_id": str})
    return tables, sha256(snapshot).hexdigest()


def save_selection_result(result: SelectionResult, path: Path | None = None) -> Path:
    path = selection_results_path() if path is None else Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as temporary:
        temp = Path(temporary.name)
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            for sheet in ("decisions", "comparisons", "folds", "points", "coefficients", "criteria"):
                getattr(result, sheet).to_excel(writer, sheet_name=sheet, index=False)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path
