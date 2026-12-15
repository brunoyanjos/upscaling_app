from upscaling_app.analysis.distributions.f95.analysis import F95Result, REFERENCE_F95


def report_f95(result: F95Result) -> None:
    data = result.evaluation
    print("\nD95 / D50 analysis — Untreated + SSDI + SSMD")
    print("=" * 72)
    print(f"Distributions: {len(data)} | Oils: {data.oil_id.nunique()}")
    print(f"Brandvik reference: {REFERENCE_F95:.2f}")
    print(f"Quantile in first measured bin (D50): {data.lower_boundary_flag.sum()}")
    print(f"D95 in last measured interval: {data.upper_boundary_flag.sum()}")
    print("Boundary flags are diagnostics; no distributions are silently excluded.")
    fmt = lambda x: f"{x:.4f}"
    cols = ["group", "n", "n_oils", "mean", "std", "median", "q1", "q3", "p05", "p95"]
    summary = result.summary.loc[result.summary.method.eq("empirical")]
    for title, dimensions in [
        ("Empirical f95 — global and by mechanism", ["Global", "dispersion_kind"]),
        ("Empirical f95 — by treatment", ["treatment"]),
        ("Empirical f95 — SSMD water-jet fraction", ["ssmd_intensity"]),
        ("Empirical f95 — mechanism and release regime", ["mechanism_regime"]),
        ("Empirical f95 — SSMD intensity within release regime", ["ssmd_intensity_regime"]),
    ]:
        subset = summary.loc[summary.dimension.isin(dimensions)]
        if not subset.empty:
            print(f"\n{title}")
            print(subset[cols].to_string(index=False, float_format=fmt))
    print("\nCandidate constants estimated from the complete laboratory data (not selected)")
    print(result.coefficients[["model", "group", "f95", "n", "n_oils"]].to_string(index=False, float_format=fmt))
    print("\nLeave-one-oil-out validation — laboratory f95, not field-scale validation")
    scores = result.validation_summary
    cols = ["model", "n", "n_oils", "bias", "mae", "rmse", "underestimate_pct"]
    for dimension, title in [("Global", "Equal weight per experiment"), ("Balanced", "Equal weight per mechanism")]:
        print(f"\n{title}")
        print(scores.loc[scores.dimension.eq(dimension), cols].to_string(index=False, float_format=fmt))
    print("\nRMSE by mechanism (held-out oils)")
    print(scores.loc[scores.dimension.eq("dispersion_kind")].pivot(index="model", columns="group", values="rmse").to_string(float_format=fmt))
    print("Underestimate %: fraction with predicted f95 below measured f95 (weighted by the stated scheme).")
    if "f95_rr" in data:
        print("\nOptional Rosin–Rammler diagnostic — fit agreement, not predictive validation")
        print(result.agreement.loc[result.agreement.dimension.isin(["Global", "dispersion_kind"]) & result.agreement.model.eq("Rosin-Rammler")].drop(columns=["dimension", "model"]).to_string(index=False, float_format=fmt))
    else:
        print("\nRosin–Rammler diagnostic skipped: no persisted fit parameters. Empirical analysis is independent.")
    print("Full group statistics and held-out predictions are saved to results.xlsx.")
    print("No coefficient is automatically selected or applied to field predictions.")
    print("\n" + "=" * 72)
    print("Known-oil analysis — empirical f95 only")
    print("=" * 72)
    print("\nMean f95 by oil and mechanism (full-data descriptive estimates)")
    print(result.oil_statistics.pivot(index="oil_id", columns="dispersion_kind", values="mean").to_string(float_format=fmt))
    print("\nStandard deviation of f95 within each oil and mechanism")
    print(result.oil_statistics.pivot(index="oil_id", columns="dispersion_kind", values="std").to_string(float_format=fmt))
    print("\nDescriptive variation decomposition — equal weight per experiment")
    print(result.variation.to_string(index=False, float_format=fmt))
    print("Conditional sums of squares; not causal effects or significance tests.")
    print("The shared main-effect component may be signed in non-proportional designs.")
    print("\nFull-data calibration errors (in-sample; NOT predictive validation)")
    calibration = result.oil_calibration_summary
    print(calibration.loc[calibration.dimension.eq("Global"), cols].to_string(index=False, float_format=fmt))
    print("\nLeave-one-release-regime-out — known oils, unseen laboratory regime")
    print("A release regime is the combination of nozzle diameter and gas presence.")
    print("All oils in the held-out regime are excluded from training together.")
    print("Intensity models are omitted here: some water-jet fractions occur in only one regime.")
    incomplete = result.regime_coverage.loc[~result.regime_coverage.complete]
    if not incomplete.empty:
        print("\nCoverage limitations (incomplete models not scored)")
        print(incomplete.to_string(index=False))
    regime_scores = result.regime_validation_summary
    if not regime_scores.empty:
        for dimension, title in [("Global", "Equal weight per experiment"), ("Balanced", "Equal weight per mechanism")]:
            print(f"\n{title}")
            print(regime_scores.loc[regime_scores.dimension.eq(dimension), cols].to_string(index=False, float_format=fmt))
        print("\nRMSE by mechanism (held-out release regimes)")
        print(regime_scores.loc[regime_scores.dimension.eq("dispersion_kind")].pivot(index="model", columns="group", values="rmse").to_string(float_format=fmt))
        print("\nRMSE by oil (held-out release regimes)")
        print(regime_scores.loc[regime_scores.dimension.eq("oil_id")].pivot(index="model", columns="group", values="rmse").to_string(float_format=fmt))
    print("\nOil-specific constants apply only to known oils; no unseen-oil or field-scale validation is implied.")
    print("Oil-specific coefficients, in-sample predictions, regime-held-out predictions and scores are saved to results.xlsx.")
