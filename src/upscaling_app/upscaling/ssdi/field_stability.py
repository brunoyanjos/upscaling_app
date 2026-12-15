"""Optional field-prediction post-processing, independent of the A/B selector."""
from dataclasses import dataclass
from typing import Mapping

from upscaling_app.upscaling.distributions.f95_catalog import F95Choice
from upscaling_app.upscaling.ssdi.physics.droplet_stability import (
    DropletStability, DropletStabilityCorrection, apply_droplet_stability, calculate_droplet_stability,
)


@dataclass(frozen=True)
class FieldStabilityResult:
    calibration: F95Choice
    physical: DropletStability
    correction: DropletStabilityCorrection


def evaluate_field_stability(*, prediction: Mapping[str, float], scenario: Mapping[str, float],
                             calibration: F95Choice, water_density: float, water_viscosity: float,
                             gravity: float = 9.81) -> FieldStabilityResult:
    """Use SI inputs and preserve the original field prediction unchanged.

    SSMD is assumed mechanically treated only (no chemical dispersant).
    The application to SSMD and to field scale remains unvalidated.
    """
    if calibration.mechanism not in ("Untreated", "SSDI", "SSMD"):
        raise ValueError("Unknown mechanism.")
    treatment = "treated" if calibration.mechanism == "SSDI" else "untreated"
    physical = calculate_droplet_stability(oil_density=scenario["oil_density"], ift=scenario["ift"],
                                          water_density=water_density, water_viscosity=water_viscosity,
                                          gravity=gravity, treatment=treatment)
    correction = apply_droplet_stability(d50_pred=prediction["d50_m"],
                                        maximum_stable_diameter=physical.maximum_stable_diameter,
                                        f95=calibration.f95)
    return FieldStabilityResult(calibration, physical, correction)
