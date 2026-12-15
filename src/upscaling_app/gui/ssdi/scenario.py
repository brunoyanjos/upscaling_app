"""Reading, validating and formatting SSDI prediction inputs.

Pure Python (no Qt): every function here works on the raw text typed in the
form, so it can be unit-tested without a running application.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from upscaling_app.gui.i18n import tr

# Form keys, grouped as they appear on screen.
OIL_PROPERTY_KEYS = ("oil_density", "oil_viscosity", "ift")
RELEASE_KEYS = ("nozzle_diameter", "oil_flow", "gor", "gas_density")

DEFAULT_FIELD_VALUES = {
    "nozzle_diameter": "470",
    "oil_flow": "12000",
    "gor": "0.9",
    "gas_density": "",
    "oil_density": "",
    "oil_viscosity": "",
    "ift": "",
    "oil_temperature": "",
}

# Nozzle diameters covered by the laboratory experiments (mm).
LAB_NOZZLE_RANGE_MM = (2.0, 3.0)


def parse_number(text: str) -> float | None:
    """Return the finite float typed in a field, or None if it is not one."""
    try:
        value = float(text.strip())
    except (AttributeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def gas_density_required(values: dict[str, str]) -> bool:
    gor = parse_number(values.get("gor", ""))
    return gor is not None and gor > 0


def _is_set(values: dict[str, str], key: str, *, allow_zero: bool = False) -> bool:
    value = parse_number(values.get(key, ""))
    if value is None or value < 0:
        return False
    return allow_zero or value > 0


def oil_progress(values: dict[str, str]) -> tuple[int, int]:
    """(filled, required) for the oil-property inputs."""
    filled = sum(_is_set(values, key) for key in OIL_PROPERTY_KEYS)
    return filled, len(OIL_PROPERTY_KEYS)


def release_progress(values: dict[str, str]) -> tuple[int, int]:
    """(filled, required) for the release-condition inputs.

    Gas density only counts as required when the local GOR is above zero.
    """
    required = ["nozzle_diameter", "oil_flow", "gor"]
    filled = sum(
        _is_set(values, key, allow_zero=(key == "gor")) for key in required
    )
    if gas_density_required(values):
        required.append("gas_density")
        filled += _is_set(values, "gas_density")
    return filled, len(required)


def _read(values: dict[str, str], key: str, label: str, allow_zero: bool = False) -> float:
    """Parse one form field; raises ValueError with a message meant for the user."""
    text = values.get(key, "").strip()
    label = tr(label)

    try:
        value = float(text)
    except ValueError:
        raise ValueError(tr("Enter a valid value for {label}.", label=label)) from None

    if not math.isfinite(value):
        raise ValueError(tr("{label} must be finite.", label=label))

    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(tr("{label} must be positive.", label=label))

    return value


def read_scenario(values: dict[str, str]) -> dict[str, float]:
    """Convert the form text into the SI scenario used by the SSDI model.

    Raises ValueError with a message meant for the user.
    """
    diameter_mm = _read(values, "nozzle_diameter", "nozzle diameter")
    oil_flow_day = _read(values, "oil_flow", "oil flow rate")
    gor = _read(values, "gor", "local GOR", allow_zero=True)

    oil_density = _read(values, "oil_density", "oil density")
    oil_viscosity_mpas = _read(values, "oil_viscosity", "dynamic viscosity")
    ift_mnm = _read(values, "ift", "interfacial tension")

    gas_density = _read(values, "gas_density", "gas density") if gor > 0 else 0.0

    oil_flow = oil_flow_day / 86400.0

    return {
        "nozzle_diameter": diameter_mm * 1e-3,
        "oil_flow": oil_flow,
        "gas_flow": gor * oil_flow,
        "oil_density": oil_density,
        "gas_density": gas_density,
        "oil_viscosity": oil_viscosity_mpas * 1e-3,
        "ift": ift_mnm * 1e-3,
    }


def check_release(values: dict[str, str]) -> None:
    """Validate only the release-condition fields (used by the batch page)."""
    _read(values, "nozzle_diameter", "nozzle diameter")
    _read(values, "oil_flow", "oil flow rate")
    if _read(values, "gor", "local GOR", allow_zero=True) > 0:
        _read(values, "gas_density", "gas density")


_SUPERSCRIPTS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def format_metric(value: float) -> str:
    """Compact display for dimensionless groups (Re, We, Ca)."""
    if value == 0 or 0.01 <= abs(value) < 10000:
        return f"{value:.3g}"

    mantissa, exponent = f"{value:.2e}".split("e")
    return f"{mantissa} × 10{str(int(exponent)).translate(_SUPERSCRIPTS)}"


@dataclass(frozen=True)
class Applicability:
    severity: str  # "warning" or "info"
    title: str
    text: str


def nozzle_applicability(diameter_mm: float) -> Applicability:
    low, high = LAB_NOZZLE_RANGE_MM

    if not low <= diameter_mm <= high:
        return Applicability(
            "warning",
            tr("Outside laboratory nozzle range"),
            tr(
                "The selected nozzle diameter ({diameter} mm) is outside the {low}–{high} mm "
                "laboratory range. This prediction is an extrapolation and has not been "
                "validated for field-scale conditions.",
                diameter=f"{diameter_mm:g}",
                low=f"{low:g}",
                high=f"{high:g}",
            ),
        )

    return Applicability(
        "info",
        tr("Laboratory-domain validation"),
        tr(
            "The nozzle diameter is within the laboratory range of {low}–{high} mm. "
            "Other operating conditions may still be outside the calibration domain.",
            low=f"{low:g}",
            high=f"{high:g}",
        ),
    )


@dataclass(frozen=True)
class PredictionRecord:
    """Raw result of a successful run, kept so it can be redrawn in any language."""

    result: dict
    scenario: dict
    version: str  # concrete version used
    a: float
    b: float
    automatic: bool = False  # chosen by the Automatic mode
    # FieldStabilityResult when the droplet-stability correction was on.
    stability: object | None = None


@dataclass(frozen=True)
class StabilityView:
    """Droplet-stability lines of the result tile."""

    limited: bool
    chip: str
    jet: str
    limit: str


@dataclass(frozen=True)
class PredictionView:
    """Everything the prediction panel shows after a successful run."""

    d50: str
    d50_unit: str
    ratio: str
    model: str
    reynolds: str
    weber: str
    capillary: str
    applicability: Applicability
    stability: StabilityView | None = None


def build_prediction_view(
    result: dict[str, float],
    scenario: dict[str, float],
    model_name: str,
    a: float,
    b: float,
    stability=None,
) -> PredictionView:
    """``stability`` is the FieldStabilityResult of a corrected run, or None."""
    d50_m = result["d50_m"]
    ratio = result["d50_over_d"]
    stability_view = None
    if stability is not None:
        correction = stability.correction
        d50_m = correction.d50_corrected
        ratio = d50_m / scenario["nozzle_diameter"]
        stability_view = StabilityView(
            limited=correction.correction_applied,
            chip=tr("Limited by droplet stability")
            if correction.correction_applied
            else tr("Within the stability limit"),
            jet=f"{correction.d50_original * 1e3:.4f} mm",
            limit=f"{correction.d50_limit * 1e3:.4f} mm",
        )
    return PredictionView(
        d50=f"{d50_m * 1e3:.4f}",
        d50_unit="mm",
        ratio=tr("D50 / nozzle diameter = {ratio}", ratio=f"{ratio:.5g}"),
        model=tr("Calibration: {name}", name=model_name) + f"\nA = {a:.6f}  ·  B = {b:.6f}",
        reynolds=format_metric(result["reynolds"]),
        weber=format_metric(result["weber"]),
        capillary=format_metric(result["capillary"]),
        applicability=nozzle_applicability(scenario["nozzle_diameter"] * 1e3),
        stability=stability_view,
    )
