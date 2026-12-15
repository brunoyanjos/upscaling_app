from pathlib import Path

import matplotlib.pyplot as plt

from upscaling_app.analysis.distributions.f95.analysis import F95Result, REFERENCE_F95
from upscaling_app.plotting.colors import get_base_color, get_gray
from upscaling_app.plotting.style import apply_plot_style


def _boxplot(groups, output, xlabel=None):
    fig, ax = plt.subplots(figsize=(max(7, 1.25 * len(groups)), 4.5))
    boxes = ax.boxplot([g.f95_empirical for _, _, g in groups], patch_artist=True)
    for box, (_, color, _) in zip(boxes["boxes"], groups):
        box.set_facecolor(get_base_color(color))
        box.set_alpha(.65)
    ax.set_xticks(range(1, len(groups)+1), [f"{label}\n(n={len(g)})" for label, _, g in groups])
    ax.axhline(REFERENCE_F95, color=get_gray("regression"), linestyle="--", label="Brandvik (2.6)")
    ax.set_ylabel(r"Experimental $D_{95}/D_{50}$")
    if xlabel:
        ax.set_xlabel(xlabel)
    ax.legend()
    ax.grid(axis="y")
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)


def save_f95_plots(result: F95Result, output: Path) -> None:
    apply_plot_style()
    output.mkdir(parents=True, exist_ok=True)
    data = result.evaluation
    order = [("Untreated", "untreated"), ("Corexit", "ssdi_corexit"), ("Finasol", "ssdi_finasol"), ("SSMD", "ssmd")]
    groups = [(label, color, data.loc[data.treatment.eq(label)]) for label, color in order if data.treatment.eq(label).any()]
    _boxplot(groups, output / "f95_by_treatment.png")
    ssmd = data.loc[data.dispersion_kind.eq("SSMD")]
    if not ssmd.empty:
        intensity = [(f"{100 * f:.12g}%", "ssmd", group) for f, group in ssmd.groupby("water_jet_fraction")]
        _boxplot(intensity, output / "f95_ssmd_intensity.png", "Water-jet fraction")

    if "f95_rr" in data:
        fig, ax = plt.subplots(figsize=(5.5, 5.0))
        for label, color, group in groups:
            ax.scatter(group.f95_empirical, group.f95_rr, color=get_base_color(color), label=label, alpha=.8)
        lo = min(data.f95_empirical.min(), data.f95_rr.min(), REFERENCE_F95)
        hi = max(data.f95_empirical.max(), data.f95_rr.max(), REFERENCE_F95)
        ax.plot([lo, hi], [lo, hi], linestyle="--", color=get_gray("identity"), label="Identity")
        ax.set(xlabel=r"Experimental $D_{95}/D_{50}$", ylabel=r"Rosin–Rammler $D_{95}/D_{50}$")
        ax.set_aspect("equal", adjustable="box")
        ax.legend()
        fig.savefig(output / "f95_rr_parity.png", bbox_inches="tight")
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 6))
    scores = result.validation_summary
    pooled = scores.loc[scores.dimension.eq("Global")].set_index("model")
    balanced = scores.loc[scores.dimension.eq("Balanced")].set_index("model").reindex(pooled.index)
    y = list(range(len(pooled)))
    ax.barh([i-.18 for i in y], pooled.rmse, height=.34, color=get_gray("regression"), label="Equal experiment weights")
    ax.barh([i+.18 for i in y], balanced.rmse, height=.34, color=get_gray("medium"), label="Equal mechanism weights")
    ax.set_yticks(y, pooled.index)
    ax.invert_yaxis()
    ax.set_xlabel("Leave-one-oil-out RMSE (dimensionless)")
    ax.grid(axis="x")
    ax.legend()
    fig.savefig(output / "f95_validation.png", bbox_inches="tight")
    plt.close(fig)

    _plot_oil_mechanisms(result, output)
    _plot_known_oil_scores(result, output)


def _plot_oil_mechanisms(result, output):
    data = result.oil_statistics
    oils = sorted(data.oil_id.unique())
    positions = {oil: i for i, oil in enumerate(oils)}
    fig, ax = plt.subplots(figsize=(max(8, len(oils) * .95), 5))
    for label, color, offset in [("Untreated", "untreated", -.23), ("SSDI", "ssdi_corexit", 0.), ("SSMD", "ssmd", .23)]:
        subset = data.loc[data.dispersion_kind.eq(label)]
        if not subset.empty:
            x = [positions[oil] + offset for oil in subset.oil_id]
            ax.errorbar(x, subset["mean"], yerr=subset["std"], fmt="o", capsize=3,
                        color=get_base_color(color), label=label, linestyle="none")
    ax.axhline(REFERENCE_F95, color=get_gray("regression"), linestyle="--", label="Brandvik (2.6)")
    ax.set_xticks(range(len(oils)), [str(oil) for oil in oils])
    ax.set(xlabel="Oil ID", ylabel=r"Experimental $f_{95}$ (mean ± SD)")
    ax.grid(axis="y")
    ax.legend(ncol=2)
    fig.savefig(output / "f95_oil_mechanism.png", bbox_inches="tight")
    plt.close(fig)


def _plot_known_oil_scores(result, output):
    scores = result.regime_validation_summary
    scores = scores.loc[scores.dimension.eq("Global")]
    if scores.empty:
        # Avoid retaining an obsolete validation image after a run with no coverage.
        (output / "f95_known_oil_validation.png").unlink(missing_ok=True)
        return
    scores = scores.set_index("model")
    fitted = result.oil_calibration_summary
    fitted = fitted.loc[fitted.dimension.eq("Global")].set_index("model").reindex(scores.index)
    y = list(range(len(scores)))
    fig, ax = plt.subplots(figsize=(9, max(6, .45 * len(scores))))
    ax.barh([i - .24 for i in y], fitted.rmse, height=.22,
            color=get_gray("light"), label="Calibration RMSE (in-sample)")
    ax.barh(y, scores.rmse, height=.22,
            color=get_gray("dark"), label="Held-out regime RMSE")
    ax.barh([i + .24 for i in y], scores.mae, height=.22,
            color=get_gray("medium"), label="Held-out regime MAE")
    ax.set_yticks(y, scores.index)
    ax.invert_yaxis()
    ax.set_xlabel("Error in experimental f95 (dimensionless)")
    ax.grid(axis="x")
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.12), ncol=1)
    fig.savefig(output / "f95_known_oil_validation.png", bbox_inches="tight")
    plt.close(fig)
