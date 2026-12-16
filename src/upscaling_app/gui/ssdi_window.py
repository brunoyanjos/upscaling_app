"""SSDI field-scale prediction — application entry point.

Run from the repository root:
    python -m upscaling_app.gui.ssdi_window

The window itself lives in ``upscaling_app.gui.ssdi.window``; this module only
loads the data and starts Qt. Data comes from the application database
(``upscaling database bundle``) or, when there is none, from the spreadsheets.
``SSDIWindow`` and ``PredictionWorker`` are re-exported here so existing
imports keep working.
"""

import ctypes
import os
import sys

# The GUI performs scalar inference and does not require CUDA.
# Must be configured before importing JAX or modules that use JAX.
os.environ["JAX_PLATFORMS"] = "cpu"

from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from upscaling_app import paths  # noqa: E402
from upscaling_app.app_data import (  # noqa: E402
    AppDataError,
    load_app_data,
    stale_sources,
)
from upscaling_app.gui.ssdi.calibration_catalog import MODEL_DESCRIPTIONS  # noqa: E402
from upscaling_app.gui.ssdi.window import SSDIWindow  # noqa: E402
from upscaling_app.gui.ssdi.worker import PredictionWorker  # noqa: E402

__all__ = ["MODEL_DESCRIPTIONS", "PredictionWorker", "SSDIWindow", "main"]


def main() -> None:
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "UpscalingApp.Desktop.0.1"
        )

    app = QApplication(sys.argv)
    if paths.APP_ICON_PATH.is_file():
        app.setWindowIcon(QIcon(str(paths.APP_ICON_PATH)))
    app.setStyle("Fusion")

    try:
        data = load_app_data()
    except (AppDataError, FileNotFoundError, ValueError) as error:
        QMessageBox.critical(None, "Upscaling App", f"Could not load the application data.\n\n{error}")
        sys.exit(1)

    if data.origin.kind == "database":
        print(f"Data: {data.origin.path}", file=sys.stderr)
        changed = stale_sources(data.origin.path)
        if changed:
            print(
                "Warning: the application database is older than "
                f"{', '.join(changed)}. Run 'upscaling database bundle' to update it.",
                file=sys.stderr,
            )
    else:
        print("Data: spreadsheets (no application database found)", file=sys.stderr)

    ssmd_service = None
    if data.ssmd_catalog is not None:
        ssmd_service = data.create_ssmd_service()
    else:
        print("Warning: SSMD calibrations not found; the SSMD page shows how to generate them.",
              file=sys.stderr)

    window = SSDIWindow(
        data.calibrations,
        data.oils,
        data.ift_references,
        data.oil_wise_calibrations,
        # Per-oil global vs oil-wise choice; None until the analysis has run.
        data.model_selection,
        sources=(data.origin.calibration_label, data.origin.selection_label),
        f95_catalog=data.f95_catalog,
        f95_source=getattr(data.f95_catalog, "source", ""),
        ssmd_service=ssmd_service,
        ssmd_catalog=data.ssmd_catalog,
    )
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
