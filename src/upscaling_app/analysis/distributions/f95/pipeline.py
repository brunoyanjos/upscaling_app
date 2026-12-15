import pandas as pd

from upscaling_app import paths
from upscaling_app.analysis.distributions.f95.analysis import F95Result, analyze_f95
from upscaling_app.analysis.distributions.f95.plotting import save_f95_plots
from upscaling_app.analysis.distributions.f95.reporting import report_f95
from upscaling_app.analysis.experimental.data import load_distributions, load_experiments
from upscaling_app.upscaling.distributions.persistence import load_distribution_parameters


def run_f95_analysis() -> F95Result:
    parameters = (load_distribution_parameters()
                  if paths.DISTRIBUTION_PARAMETERS_PATH.exists() else None)
    return analyze_f95(load_experiments(), load_distributions(), parameters)


def run_f95_workflow() -> F95Result:
    result = run_f95_analysis()
    output = paths.DISTRIBUTION_F95_ANALYSIS_DIR
    output.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output / "results.xlsx") as writer:
        for name in (
            "evaluation", "summary", "agreement", "validation", "validation_summary", "coefficients",
            "oil_statistics", "oil_coefficients", "variation", "oil_calibration", "oil_calibration_summary",
            "regime_validation", "regime_validation_summary", "regime_coverage",
        ):
            getattr(result, name).to_excel(writer, sheet_name=name, index=False)
    save_f95_plots(result, output / "figures")
    report_f95(result)
    print(f"\nResults: {output}")
    return result
