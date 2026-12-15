"""Secondary breakup limit for freely rising oil droplets (Brandvik et al., 2021).

Section 3.3, equations (1)–(4), DOI: 10.1016/j.marpolbul.2020.111934.
All dimensional quantities are in SI. This is an optional post-processing
model, not part of the SSDI jet-breakup correlation or its calibration.
"""

from dataclasses import dataclass
from math import isfinite
from typing import Literal

Treatment = Literal["untreated", "treated"]

PEAK_WEBER = 3.0
UNTREATED_STABILITY_FACTOR = 3.3
TREATED_STABILITY_FACTOR = 1.8


@dataclass(frozen=True)
class DropletStability:
    """Physical stability quantities; velocity in m/s and diameters in m."""

    reduced_gravity: float
    morton_number: float
    peak_velocity: float
    peak_diameter: float
    maximum_stable_diameter: float
    stability_factor: float
    treatment: Treatment


@dataclass(frozen=True)
class DropletStabilityCorrection:
    """Original and limited volume-based diameters in metres."""

    d50_original: float
    d50_corrected: float
    d50_limit: float
    d95_predicted: float
    d95_corrected: float
    stability_ratio: float
    correction_applied: bool
    f95: float


def _positive(value: float, name: str) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and positive.") from None
    if not isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be finite and positive.")
    return value


def calculate_droplet_stability(
    *,
    oil_density: float,
    water_density: float,
    water_viscosity: float,
    ift: float,
    gravity: float,
    treatment: Treatment,
) -> DropletStability:
    """Calculate the maximum stable diameter of a freely rising oil droplet.

    Densities: kg/m³; dynamic water viscosity: Pa·s; IFT: N/m;
    gravity: m/s². Treatment must be explicitly specified. The oil density
    (not the jet mixture density) determines droplet buoyancy.

    Raises ValueError for invalid inputs, non-buoyant droplets or numerical
    states that cannot be represented by finite positive scalars.
    """
    oil_density = _positive(oil_density, "Oil density")
    water_density = _positive(water_density, "Water density")
    water_viscosity = _positive(water_viscosity, "Water viscosity")
    ift = _positive(ift, "Interfacial tension")
    gravity = _positive(gravity, "Gravity")

    if oil_density >= water_density:
        raise ValueError("Free-rise stability requires oil density below water density.")

    if treatment == "untreated":
        factor = UNTREATED_STABILITY_FACTOR
    elif treatment == "treated":
        factor = TREATED_STABILITY_FACTOR
    else:
        raise ValueError("Treatment must be 'untreated' or 'treated'.")

    try:
        reduced_gravity = _positive(
            gravity * ((water_density - oil_density) / water_density),
            "Droplet reduced gravity",
        )
        morton = _positive(
            reduced_gravity * water_viscosity**4 / (water_density * ift**3),
            "Morton number",
        )
        peak_velocity = _positive(
            1.23 * (ift / water_viscosity) * morton**0.238,
            "Peak velocity",
        )
        # Derived from We_d = rho_w * U_d**2 * d / sigma. The printed
        # Eq. (2) appears to omit sigma; it is required for dimensions of length.
        peak_diameter = _positive(
            PEAK_WEBER * ift / (water_density * peak_velocity**2),
            "Peak diameter",
        )
        maximum_diameter = _positive(factor * peak_diameter, "Stable diameter")
    except (OverflowError, ZeroDivisionError) as error:
        raise ValueError("Droplet stability calculation exceeds numerical range.") from error

    return DropletStability(
        reduced_gravity=reduced_gravity,
        morton_number=morton,
        peak_velocity=peak_velocity,
        peak_diameter=peak_diameter,
        maximum_stable_diameter=maximum_diameter,
        stability_factor=factor,
        treatment=treatment,
    )


def apply_droplet_stability(
    *,
    d50_pred: float,
    maximum_stable_diameter: float,
    f95: float,
) -> DropletStabilityCorrection:
    """Limit D50 using an explicitly supplied experimental D95/D50 ratio.

    Both inputs are in metres. The original prediction is retained. The
    empirical percentile relation does not reconstruct a full distribution.
    """
    original = _positive(d50_pred, "Original D50")
    maximum = _positive(maximum_stable_diameter, "Stable diameter")
    f95 = _positive(f95, "F95")
    if f95 < 1.0:
        raise ValueError("F95 must be at least one.")
    limit = _positive(maximum / f95, "D50 stability limit")
    d95 = _positive(f95 * original, "Predicted D95")
    ratio = _positive(d95 / maximum, "Stability ratio")

    return DropletStabilityCorrection(
        d50_original=original,
        d50_corrected=min(original, limit),
        d50_limit=limit,
        d95_predicted=d95,
        d95_corrected=min(d95, maximum),
        stability_ratio=ratio,
        correction_applied=original > limit,
        f95=f95,
    )
