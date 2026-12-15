"""Reading, validating and formatting SSMD prediction inputs.

Pure Python (no Qt). Oil and release inputs are read exactly as on the SSDI
page; the water jet adds a nozzle diameter and a flow, typed either as a
percentage of the oil flow or as an absolute rate.
"""

from __future__ import annotations

from dataclasses import dataclass

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.scenario import (
    LAB_NOZZLE_RANGE_MM,
    OIL_PROPERTY_KEYS,
    RELEASE_KEYS,
    Applicability,
    _read,
    format_metric,
    oil_progress,
    parse_number,
    read_scenario as read_ssdi_scenario,
    release_progress,
)

WATER_KEYS = ("water_nozzle_diameter", "water_ratio", "water_flow")

# How the user gives the water flow.
WATER_BY_RATIO = "ratio"
WATER_BY_FLOW = "flow"
WATER_INPUTS = (
    (WATER_BY_RATIO, "Ratio to oil flow"),
    (WATER_BY_FLOW, "Water flow rate"),
)

DEFAULT_FIELD_VALUES = {
    "nozzle_diameter": "470",
    "oil_flow": "12000",
    "gor": "0.9",
    "gas_density": "",
    "oil_density": "",
    "oil_viscosity": "",
    "ift": "",
    "oil_temperature": "",
    "water_nozzle_diameter": "",
    "water_ratio": "50",
    "water_flow": "",
}

# SSMD laboratory tests (SINTEF Wave Basin): water flow 40–55 % of the oil
# flow, water-jet nozzles of 0.25 and 0.41 mm.
LAB_WATER_RATIO_RANGE = (0.40, 0.55)
LAB_WATER_NOZZLE_RANGE_MM = (0.25, 0.41)

SECONDS_PER_DAY = 86400.0


def water_progress(values: dict[str, str], water_input: str) -> tuple[int, int]:
    """(filled, required) for the water-jet inputs."""
    flow_key = "water_ratio" if water_input == WATER_BY_RATIO else "water_flow"
    filled = 0
    for key in ("water_nozzle_diameter", flow_key):
        value = parse_number(values.get(key, ""))
        filled += value is not None and value > 0
    return filled, 2


def water_flow_day(values: dict[str, str], water_input: str) -> float | None:
    """Water flow in m³/day from whichever field the user types, or None."""
    if water_input == WATER_BY_FLOW:
        flow = parse_number(values.get("water_flow", ""))
        return flow if flow is not None and flow > 0 else None
    ratio = parse_number(values.get("water_ratio", ""))
    oil = parse_number(values.get("oil_flow", ""))
    if ratio is None or ratio <= 0 or oil is None or oil <= 0:
        return None
    return ratio / 100.0 * oil


def water_ratio(values: dict[str, str], water_input: str) -> float | None:
    """Water-to-oil flow ratio (fraction), or None."""
    if water_input == WATER_BY_RATIO:
        ratio = parse_number(values.get("water_ratio", ""))
        return ratio / 100.0 if ratio is not None and ratio > 0 else None
    flow = water_flow_day(values, water_input)
    oil = parse_number(values.get("oil_flow", ""))
    if flow is None or oil is None or oil <= 0:
        return None
    return flow / oil


def ratio_outside_lab(ratio: float | None) -> bool:
    low, high = LAB_WATER_RATIO_RANGE
    # Small tolerance: 55 % typed as 0.55 must not warn.
    return ratio is not None and not (low - 1e-9 <= ratio <= high + 1e-9)


def ratio_warning(ratio: float | None) -> str | None:
    if not ratio_outside_lab(ratio):
        return None
    low, high = LAB_WATER_RATIO_RANGE
    if ratio > high:
        text = "Above the {low}–{high} % tested in the laboratory."
    else:
        text = "Below the {low}–{high} % tested in the laboratory."
    return tr(text, low=f"{low * 100:g}", high=f"{high * 100:g}")


def read_scenario(values: dict[str, str], water_input: str) -> dict[str, float]:
    """SI scenario for the SSMD field model; ValueError with a user message."""
    scenario = read_ssdi_scenario(values)
    nozzle_mm = _read(values, "water_nozzle_diameter", "water-jet nozzle diameter")
    if water_input == WATER_BY_FLOW:
        flow_day = _read(values, "water_flow", "water flow rate")
    else:
        ratio = _read(values, "water_ratio", "water-to-oil ratio")
        flow_day = ratio / 100.0 * scenario["oil_flow"] * SECONDS_PER_DAY
    scenario["water_nozzle_diameter"] = nozzle_mm * 1e-3
    scenario["water_flow"] = flow_day / SECONDS_PER_DAY
    return scenario


def convert_water_input(values: dict[str, str], target: str) -> str | None:
    """Text for the field shown after switching to ``target``, or None to keep it.

    Keeps the same water flow when the user switches between ratio and rate.
    """
    source = WATER_BY_FLOW if target == WATER_BY_RATIO else WATER_BY_RATIO
    if target == WATER_BY_FLOW:
        flow = water_flow_day(values, source)
        return None if flow is None else f"{flow:.6g}"
    ratio = water_ratio(values, source)
    return None if ratio is None else f"{ratio * 100:.4g}"


# ----- result ---------------------------------------------------------------


@dataclass(frozen=True)
class SSMDPredictionRecord:
    """A successful run, kept so it can be redrawn in any language."""

    result: object  # SSMDFieldResult
    water_input: str

    @property
    def stability(self):
        """FieldStabilityResult when the droplet-stability cap was on."""
        return self.result.stability


@dataclass(frozen=True)
class SSMDStabilityView:
    limited: bool
    chip: str
    limit: str


@dataclass(frozen=True)
class SSMDPredictionView:
    d50: str
    ratio: str
    untreated: str
    ssmd: str
    reduction: str
    model: str
    amplification: str
    response: str
    property_factor: str
    weber: str
    applicability: Applicability
    stability: SSMDStabilityView | None = None


def _mm(value_m: float) -> str:
    return f"{value_m * 1e3:.4f} mm"


def applicability(scenario: dict[str, float]) -> Applicability:
    """Laboratory-domain note for the release nozzle, water jet and ratio."""
    issues = []
    low, high = LAB_NOZZLE_RANGE_MM
    nozzle_mm = scenario["nozzle_diameter"] * 1e3
    if not low <= nozzle_mm <= high:
        issues.append(
            tr("release nozzle {value} mm (lab {low}–{high} mm)",
               value=f"{nozzle_mm:g}", low=f"{low:g}", high=f"{high:g}")
        )
    low, high = LAB_WATER_NOZZLE_RANGE_MM
    water_mm = scenario["water_nozzle_diameter"] * 1e3
    if not low <= water_mm <= high:
        issues.append(
            tr("water-jet nozzle {value} mm (lab {low}–{high} mm)",
               value=f"{water_mm:g}", low=f"{low:g}", high=f"{high:g}")
        )
    ratio = scenario["water_flow"] / scenario["oil_flow"]
    if ratio_outside_lab(ratio):
        low, high = LAB_WATER_RATIO_RANGE
        issues.append(
            tr("water-to-oil ratio {value} % (lab {low}–{high} %)",
               value=f"{ratio * 100:.3g}", low=f"{low * 100:g}", high=f"{high * 100:g}")
        )
    if issues:
        return Applicability(
            "warning",
            tr("Outside the laboratory range"),
            tr(
                "Extrapolated: {issues}. The SSMD correlation has not been validated "
                "at field scale.",
                issues="; ".join(issues),
            ),
        )
    return Applicability(
        "info",
        tr("Laboratory-domain validation"),
        tr(
            "Nozzles and water-to-oil ratio are within the laboratory range. "
            "Other operating conditions may still be outside the calibration domain."
        ),
    )


def build_prediction_view(record: SSMDPredictionRecord, names: dict[str, str]) -> SSMDPredictionView:
    """``names``: translated model names, keys "ab" and "ssmd"."""
    result = record.result
    raw = result.prediction
    scenario = result.request.scenario
    models = result.models
    final = result.final_d50_m

    stability_view = None
    if result.stability is not None:
        correction = result.stability.correction
        stability_view = SSMDStabilityView(
            limited=correction.correction_applied,
            chip=tr("Limited by droplet stability")
            if correction.correction_applied
            else tr("Within the stability limit"),
            limit=_mm(correction.d50_limit),
        )

    ssmd = models.ssmd
    if ssmd.k_coef is not None:
        coefficients = f"k = {ssmd.k_coef:.6f}"
    else:
        coefficients = f"C = {ssmd.c_coef:.6f}  ·  D = {ssmd.d_coef:.6f}"
    model = "\n".join(
        (
            tr("Water jet: {name}", name=names["ssmd"]),
            coefficients,
            tr("Untreated jet: {name}", name=names["ab"]),
            f"A = {models.ab.a_coef:.6f}  ·  B = {models.ab.b_coef:.6f}",
        )
    )
    return SSMDPredictionView(
        d50=f"{final * 1e3:.4f}",
        ratio=tr("D50 / nozzle diameter = {ratio}", ratio=f"{final / scenario['nozzle_diameter']:.5g}"),
        untreated=_mm(result.untreated_d50_m),
        ssmd=_mm(result.ssmd_d50_m),
        reduction=f"{result.dR:.4f}",
        model=model,
        amplification=f"{raw['momentum_amplification']:.4g}",
        response=f"{raw['momentum_response']:.4f}",
        property_factor=f"{raw['oil_property_factor']:.4f}",
        weber=format_metric(raw["weber"]),
        applicability=applicability(dict(scenario)),
        stability=stability_view,
    )


__all__ = [
    "DEFAULT_FIELD_VALUES",
    "LAB_WATER_NOZZLE_RANGE_MM",
    "LAB_WATER_RATIO_RANGE",
    "OIL_PROPERTY_KEYS",
    "RELEASE_KEYS",
    "SSMDPredictionRecord",
    "SSMDPredictionView",
    "WATER_BY_FLOW",
    "WATER_BY_RATIO",
    "WATER_INPUTS",
    "WATER_KEYS",
    "build_prediction_view",
    "convert_water_input",
    "oil_progress",
    "ratio_outside_lab",
    "ratio_warning",
    "read_scenario",
    "release_progress",
    "water_flow_day",
    "water_progress",
    "water_ratio",
]
