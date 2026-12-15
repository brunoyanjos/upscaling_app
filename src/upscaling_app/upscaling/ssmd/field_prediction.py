"""Single-scenario SSMD D50 prediction (SI inputs, no runtime calibration).

The untreated release and the mechanically dispersed release share the same
nozzle, oil/gas flow rates and fluid properties. This field-scale transfer of
laboratory correlations has not been validated. No stability cap is applied here.
"""
from __future__ import annotations

from math import isfinite
from typing import Mapping

import numpy as np
import pandas as pd

from upscaling_app.upscaling.ssdi.prediction import predict_field_ssdi
from upscaling_app.upscaling.ssmd.model_catalog import SSMDChoice
from upscaling_app.upscaling.ssmd.physics.derived_properties import (
    add_momentum_properties,
    add_untreated_hydrodynamics,
    add_water_jet_properties,
)
from upscaling_app.upscaling.ssmd.physics.model import (
    add_sintef_eta,
    momentum_response,
    oil_property_factor,
    predict_dR,
    predict_dR_from_factor,
)
from upscaling_app.upscaling.ssmd.versions import (
    GLOBAL_CD_VERSION,
    OIL_WISE_FACTOR_VERSION,
)


_POSITIVE_INPUTS = (
    "nozzle_diameter", "oil_flow", "oil_density", "oil_viscosity", "ift",
    "water_nozzle_diameter", "water_flow",
)


def _finite_number(value: object, name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be a finite number.") from error
    if not isfinite(number):
        raise ValueError(f"{name} must be a finite number.")
    return number


def _normalise_scenario(scenario: Mapping[str, float]) -> dict[str, float]:
    state = {}
    for key in _POSITIVE_INPUTS:
        value = _finite_number(scenario.get(key), key)
        if value <= 0:
            raise ValueError(f"{key} must be positive.")
        state[key] = value
    state["gas_flow"] = _finite_number(scenario.get("gas_flow"), "gas_flow")
    if state["gas_flow"] < 0:
        raise ValueError("gas_flow must be non-negative.")
    # No-gas releases do not require a gas-density value; avoid 0 * NaN.
    if state["gas_flow"] == 0:
        state["gas_density"] = 0.0
    else:
        state["gas_density"] = _finite_number(scenario.get("gas_density"), "gas_density")
        if state["gas_density"] <= 0:
            raise ValueError("gas_density must be positive when gas is present.")
    return state


def _hydrodynamics(scenario: dict[str, float]) -> dict[str, float]:
    # Reuse laboratory equations without measured D50 or geometry-specific c,d.
    row = {**scenario, "has_gas": scenario["gas_flow"] > 0}
    for name in ("oil_flow", "gas_flow", "oil_density", "gas_density"):
        row[f"untreated_{name}"] = scenario[name]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore", under="ignore"):
        data = add_untreated_hydrodynamics(pd.DataFrame([row]))
        data = add_water_jet_properties(data)
        data = add_momentum_properties(data)
        data = add_sintef_eta(data)
    state = data.iloc[0]
    keys = (
        "untreated_mixed_density", "untreated_volumetric_velocity",
        "untreated_modified_velocity", "untreated_reduced_gravity",
        "untreated_froude", "untreated_effective_velocity", "water_velocity",
        "water_momentum_flux", "oil_momentum_flux", "momentum_amplification",
        "water_kinetic_power", "oil_kinetic_power", "kinetic_power_ratio", "eta",
    )
    values = {key: float(state[key]) for key in keys}
    for key, value in values.items():
        if not isfinite(value) or value <= 0:
            raise ValueError(f"Invalid SSMD hydrodynamic state: {key} = {value}.")
    values["water_flow"] = scenario["water_flow"]
    values["water_to_oil_ratio"] = scenario["water_flow"] / scenario["oil_flow"]
    if not isfinite(values["water_to_oil_ratio"]) or values["water_to_oil_ratio"] <= 0:
        raise ValueError("Invalid water-to-oil flow ratio.")
    return values


def calculate_field_ssmd_hydrodynamics(scenario: Mapping[str, float]) -> dict[str, float]:
    """Compute the water-jet preview without loading coefficients or running A/B.

    Uses the same complete SI scenario and validation as the full prediction.
    """
    return _hydrodynamics(_normalise_scenario(scenario))


def _reduction(scenario: dict[str, float], hydro: dict[str, float],
               calibration: SSMDChoice) -> tuple[float, float]:
    eta, amplification = hydro["eta"], hydro["momentum_amplification"]
    if calibration.model_version == GLOBAL_CD_VERSION:
        c = _finite_number(calibration.c_coef, "c_coef")
        d = _finite_number(calibration.d_coef, "d_coef")
        kwargs = dict(c_coef=c, d_coef=d, oil_viscosity=scenario["oil_viscosity"],
                      interfacial_tension=scenario["ift"])
        factor = float(oil_property_factor(**kwargs))
        ratio = float(predict_dR(eta=eta, momentum_amplification=amplification, **kwargs))
    elif calibration.model_version == OIL_WISE_FACTOR_VERSION:
        if calibration.oil_id is None or calibration.calibration_oil_id != calibration.oil_id:
            raise ValueError("Oil-wise SSMD requires a matching oil calibration.")
        factor = _finite_number(calibration.k_coef, "k_coef")
        ratio = float(predict_dR_from_factor(eta=eta, momentum_amplification=amplification,
                                            property_factor=factor))
    else:
        raise ValueError(f"Unsupported SSMD field model: {calibration.model_version}.")
    return ratio, factor


def predict_field_ssmd(
    scenario: Mapping[str, float],
    a: float,
    b: float,
    *,
    calibration: SSMDChoice,
) -> dict[str, float]:
    """Return an uncapped SSMD prediction and hydrodynamic diagnostics.

    All inputs are SI. `ift` is the untreated oil-water IFT. `water_flow`
    is the absolute water-jet flow, strictly positive; use the untreated
    predictor for a release without a water jet. The caller supplies resolved
    untreated A/B coefficients and a resolved SSMDChoice for the same oil.
    The numeric output uses `d50_m` for the raw SSMD median (the same key as
    the SSDI predictor) and `untreated_d50_m` for its baseline. Preserve the
    inputs and choices separately for provenance. No clipping of dR to 1.
    """
    state = _normalise_scenario(scenario)
    a = _finite_number(a, "a_coef")
    b = _finite_number(b, "b_coef")
    if a <= 0:
        raise ValueError("a_coef must be positive.")
    hydro = _hydrodynamics(state)
    ratio, factor = _reduction(state, hydro, calibration)
    untreated = predict_field_ssdi(scenario=state, a=a, b=b)
    d50 = untreated["d50_m"] * ratio
    result = {
        **hydro,
        "untreated_d50_m": untreated["d50_m"],
        "untreated_d50_over_d": untreated["d50_over_d"],
        "d50_m": d50,
        "d50_over_d": d50 / state["nozzle_diameter"],
        "dR": ratio,
        "mechanical_reduction_fraction": 1.0 - ratio,
        "momentum_response": float(momentum_response(hydro["eta"], hydro["momentum_amplification"])),
        "oil_property_factor": factor,
        "reynolds": untreated["reynolds"],
        "weber": untreated["weber"],
        "capillary": untreated["capillary"],
        "froude": hydro["untreated_froude"],
        "void_fraction": untreated["void_fraction"],
        "effective_velocity": untreated["effective_velocity"],
    }
    if not all(isfinite(value) for value in result.values()) or d50 <= 0 or result["d50_over_d"] <= 0:
        raise ValueError("Invalid SSMD field prediction.")
    return result
