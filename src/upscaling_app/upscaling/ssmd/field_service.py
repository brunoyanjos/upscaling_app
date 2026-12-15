"""Orchestration of persisted A/B, SSMD and optional F95 field models.

No file access, calibration, Qt imports or changes to the numerical models.
The existing SSDI calibration catalogue is injected rather than replicating
its automatic A/B selection policy.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from numbers import Integral
from types import MappingProxyType
from typing import Mapping, Protocol

from upscaling_app.upscaling.distributions.f95_catalog import F95Catalog, F95Choice
from upscaling_app.upscaling.ssdi.field_stability import FieldStabilityResult, evaluate_field_stability
from upscaling_app.upscaling.ssdi.model_catalog import ModelSelection
from upscaling_app.upscaling.ssmd.field_prediction import predict_field_ssmd
from upscaling_app.upscaling.ssmd.model_catalog import AUTO, SSMDChoice, SSMDModelCatalog

AB_GLOBAL = "jax_baseline_all"
AB_OIL_WISE = "jax_oil_wise"
AB_MODES = (AUTO, AB_GLOBAL, AB_OIL_WISE)
F95_MECHANISM = "SSMD"


class ABCatalog(Protocol):
    """Structural contract implemented by the existing SSDI CalibrationCatalog."""

    calibration_source: str
    selection_source: str
    selection: ModelSelection | None

    def resolve(self, version: str, oil_id: int | None) -> str: ...

    def coefficients(self, version: str, oil_id: int | None) -> tuple[float, float]: ...


@dataclass(frozen=True)
class ABChoice:
    mode: str
    model_version: str
    oil_id: int | None
    calibration_oil_id: int | None
    a_coef: float
    b_coef: float
    calibration_source: str
    selection_source: str | None
    decision: Mapping | None
    criteria: Mapping[str, float] | None


@dataclass(frozen=True)
class StabilitySettings:
    """Ambient water properties in SI, distinct from the SSMD water jet."""

    mode: str = "Automatic"
    water_density: float = 1024.0
    water_viscosity: float = 0.0016
    gravity: float = 9.81


def _oil_id(value: int | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, Integral) or value <= 0:
        raise ValueError("oil_id must be a positive integer or None for Custom oil.")
    return int(value)


@dataclass(frozen=True)
class SSMDFieldRequest:
    """One SI input snapshot; create a new request whenever the form changes."""

    scenario: Mapping[str, float]
    oil_id: int | None = None
    ab_mode: str = AUTO
    ssmd_mode: str = AUTO
    stability: StabilitySettings | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "oil_id", _oil_id(self.oil_id))
        object.__setattr__(self, "scenario", MappingProxyType(dict(self.scenario)))
        if self.stability is not None and not isinstance(self.stability, StabilitySettings):
            raise TypeError("stability must be StabilitySettings or None.")


@dataclass(frozen=True)
class SSMDModelChoices:
    ab: ABChoice
    ssmd: SSMDChoice
    f95: F95Choice | None


@dataclass(frozen=True)
class SSMDFieldResult:
    request: SSMDFieldRequest
    models: SSMDModelChoices
    prediction: Mapping[str, float]
    stability: FieldStabilityResult | None

    @property
    def untreated_d50_m(self) -> float:
        return self.prediction["untreated_d50_m"]

    @property
    def ssmd_d50_m(self) -> float:
        return self.prediction["d50_m"]

    @property
    def final_d50_m(self) -> float:
        if self.stability is None:
            return self.ssmd_d50_m
        return self.stability.correction.d50_corrected

    @property
    def dR(self) -> float:
        """Mechanical ratio only; never recomputed from the stability cap."""
        return self.prediction["dR"]

    @property
    def correction_applied(self) -> bool:
        return self.stability is not None and self.stability.correction.correction_applied

    @property
    def final_reduction_fraction(self) -> float:
        """Overall diameter change relative to the untreated prediction."""
        return 1.0 - self.final_d50_m / self.untreated_d50_m


class SSMDFieldService:
    """Resolve all three independent selectors and evaluate a single request.

    Reuse the same loaded catalogues for repeated requests. They must not be
    modified/reloaded in place while a prediction is in progress. If F95 is
    unavailable, pass None; only a request enabling stability will fail.
    """

    def __init__(self, *, ab_catalog: ABCatalog, ssmd_catalog: SSMDModelCatalog,
                 f95_catalog: F95Catalog | None = None):
        self._ab = ab_catalog
        self._ssmd = ssmd_catalog
        self._f95 = f95_catalog

    def _resolve_ab(self, mode: str, oil_id: int | None) -> ABChoice:
        if mode not in AB_MODES:
            raise ValueError(f"Unsupported untreated A/B mode: {mode}.")
        version = self._ab.resolve(mode, oil_id)
        if version not in (AB_GLOBAL, AB_OIL_WISE) or (mode != AUTO and version != mode):
            raise ValueError(f"Invalid resolved untreated A/B model: {version}.")
        if version == AB_OIL_WISE and oil_id is None:
            raise ValueError("Oil-wise A/B requires a matching persisted oil calibration.")
        # The concrete version prevents a second automatic selection.
        a, b = map(float, self._ab.coefficients(version, oil_id))
        if not isfinite(a) or a <= 0 or not isfinite(b):
            raise ValueError("Invalid persisted untreated A/B coefficients.")
        selection = self._ab.selection
        evidence = selection.decisions.get(oil_id) if selection is not None else None
        return ABChoice(
            mode, version, oil_id, oil_id if version == AB_OIL_WISE else None, a, b,
            self._ab.calibration_source,
            self._ab.selection_source if selection is not None else None,
            MappingProxyType(dict(evidence)) if evidence is not None else None,
            MappingProxyType(dict(selection.criteria)) if selection is not None else None,
        )

    def resolve_models(self, *, oil_id: int | None = None, ab_mode: str = AUTO,
                       ssmd_mode: str = AUTO,
                       stability: StabilitySettings | None = None) -> SSMDModelChoices:
        """Resolve persisted choices for a form preview, without running physics."""
        oil_id = _oil_id(oil_id)
        ab = self._resolve_ab(ab_mode, oil_id)
        ssmd = self._ssmd.resolve(mode=ssmd_mode, oil_id=oil_id)
        if ssmd.oil_id != oil_id or ssmd.mode != ssmd_mode:
            raise ValueError("SSMD choice does not match the requested oil or mode.")
        f95 = None
        if stability is not None:
            if self._f95 is None:
                raise ValueError("F95 catalog is unavailable; load it or disable droplet stability.")
            f95 = self._f95.resolve(oil_id=oil_id, mechanism=F95_MECHANISM, mode=stability.mode)
            expected_oil = None if oil_id is None else str(oil_id)
            if (f95.mechanism != F95_MECHANISM or f95.oil_id != expected_oil
                    or f95.mode != stability.mode):
                raise ValueError("F95 choice does not match the SSMD request.")
        return SSMDModelChoices(ab, ssmd, f95)

    def predict(self, request: SSMDFieldRequest) -> SSMDFieldResult:
        models = self.resolve_models(oil_id=request.oil_id, ab_mode=request.ab_mode,
                                     ssmd_mode=request.ssmd_mode, stability=request.stability)
        raw = predict_field_ssmd(request.scenario, models.ab.a_coef, models.ab.b_coef,
                                 calibration=models.ssmd)
        stability = None
        if request.stability is not None:
            settings = request.stability
            # resolve_models has checked oil, mode and mechanism before physics.
            assert models.f95 is not None
            stability = evaluate_field_stability(
                prediction=raw, scenario=request.scenario, calibration=models.f95,
                water_density=settings.water_density, water_viscosity=settings.water_viscosity,
                gravity=settings.gravity,
            )
        return SSMDFieldResult(request, models, MappingProxyType(raw), stability)
