"""Droplet-stability correction for the GUI: settings, F95 choice and texts.

Pure Python (no Qt). The science lives in
``upscaling.ssdi.physics.droplet_stability`` (Brandvik et al., 2021) and the
persisted F95 catalogue (``upscaling.distributions.f95_catalog``); this module
only turns the user's choices into those calls and explains the result.
The correction is optional and never changes the jet-breakup prediction.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.ssdi.scenario import _read, parse_number
from upscaling_app.upscaling.distributions.f95_catalog import (
    GLOBAL,
    MECHANISM,
    OIL_MECHANISM,
    F95Catalog,
    F95Choice,
)
from upscaling_app.upscaling.ssdi.physics.droplet_stability import (
    DropletStability,
    calculate_droplet_stability,
)

F95_AUTO = "Automatic"
F95_MODES = (F95_AUTO, GLOBAL, MECHANISM, OIL_MECHANISM)

# Treatment as the user picks it -> mechanism in the F95 catalogue.
TREATMENTS = (("untreated", "Untreated"), ("ssdi", "Dispersant (SSDI)"))
MECHANISMS = {"untreated": "Untreated", "ssdi": "SSDI", "ssmd": "SSMD"}
# IFT reference treatment (property assistant) -> stability treatment.
IFT_TREATMENT_MECHANISM = {"untreated": "untreated", "corexit": "ssdi", "finasol": "ssdi"}

DEFAULT_WATER = {"water_density": "1024", "water_viscosity": "1.6"}
GRAVITY = 9.81

REGENERATE_HINT = (
    "Run 'upscaling analyze distributions f95 selection' and "
    "'upscaling database bundle', then restart the app."
)


def mode_name(mode: str) -> str:
    return tr(
        {
            F95_AUTO: "Automatic (recommended)",
            GLOBAL: "Global",
            MECHANISM: "Mechanism-wise",
            OIL_MECHANISM: "Oil-Mechanism-wise",
        }[mode]
    )


def model_short(model: str) -> str:
    """Short model name for table headers and cells."""
    return tr({GLOBAL: "Global", MECHANISM: "Mechanism", OIL_MECHANISM: "Oil-Mechanism"}[model])


def treatment_phrase(treatment: str) -> str:
    if treatment == "ssmd":
        return tr("with the water jet")
    return tr("untreated") if treatment == "untreated" else tr("with dispersant")


@dataclass
class StabilitySettings:
    """What the user chose; survives page rebuilds (text kept as typed)."""

    enabled: bool = False
    treatment: str = "untreated"  # "untreated" or "ssdi"; "ssmd" on the SSMD page
    f95_mode: str = F95_AUTO
    water: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_WATER))
    advanced: bool = False


def read_water(water: dict[str, str]) -> tuple[float, float]:
    """(density kg/m³, dynamic viscosity Pa·s); ValueError with a user message."""
    density = _read(water, "water_density", "water density")
    viscosity = _read(water, "water_viscosity", "water viscosity") * 1e-3
    return density, viscosity


def mode_available(catalog: F95Catalog | None, mode: str, oil_id: int | None) -> bool:
    """Oil-Mechanism-wise needs an oil with its own laboratory F95."""
    if catalog is None:
        return False
    if mode == OIL_MECHANISM:
        return oil_id is not None and str(oil_id) in catalog.known_oils
    return True


def resolve_f95(
    catalog: F95Catalog | None, settings: StabilitySettings, oil_id: int | None
) -> F95Choice:
    """F95 for this oil and treatment; ValueError with a user message."""
    if catalog is None:
        raise ValueError(tr("The F95 catalogue is not loaded.") + " " + tr(REGENERATE_HINT))
    if not mode_available(catalog, settings.f95_mode, oil_id):
        raise ValueError(tr("Oil-Mechanism-wise F95 needs a registered oil."))
    mechanism = MECHANISMS[settings.treatment]
    # An oil missing from the catalogue resolves as unknown (custom) there.
    return catalog.resolve(mechanism=mechanism, oil_id=oil_id, mode=settings.f95_mode)


def physical_limit(
    settings: StabilitySettings, oil_density: float, ift: float
) -> DropletStability:
    """Maximum stable diameter for SI oil density and IFT; ValueError if invalid."""
    water_density, water_viscosity = read_water(settings.water)
    return calculate_droplet_stability(
        oil_density=oil_density,
        water_density=water_density,
        water_viscosity=water_viscosity,
        ift=ift,
        gravity=GRAVITY,
        treatment="treated" if settings.treatment == "ssdi" else "untreated",
    )


@dataclass(frozen=True)
class StabilityPreview:
    """Numbers the card can show before (or without) a prediction."""

    choice: F95Choice | None
    physical: DropletStability | None
    problem: str  # why something is missing, "" when complete

    @property
    def d50_limit_m(self) -> float | None:
        if self.choice is None or self.physical is None:
            return None
        return self.physical.maximum_stable_diameter / self.choice.f95


def preview(
    catalog: F95Catalog | None,
    settings: StabilitySettings,
    oil_id: int | None,
    values: dict[str, str],
) -> StabilityPreview:
    try:
        choice = resolve_f95(catalog, settings, oil_id)
    except ValueError as error:
        return StabilityPreview(None, None, str(error))

    density = parse_number(values.get("oil_density", ""))
    ift = parse_number(values.get("ift", ""))
    if not density or density <= 0 or not ift or ift <= 0:
        return StabilityPreview(choice, None, tr("Enter oil density and IFT to see the limit."))
    try:
        physical = physical_limit(settings, density, ift * 1e-3)
    except ValueError as error:
        return StabilityPreview(choice, None, str(error))
    return StabilityPreview(choice, physical, "")


# ----- explanation --------------------------------------------------------


@dataclass(frozen=True)
class F95EvidenceRow:
    test: str
    subtitle: str
    baseline_value: str
    candidate_value: str
    needs: str
    result: str
    passed: bool


@dataclass(frozen=True)
class F95Explanation:
    title: str
    text: str
    evidence_title: str = ""
    evidence_subtitle: str = ""
    baseline: str = ""  # column headers
    candidate: str = ""
    rows: tuple[F95EvidenceRow, ...] = ()
    note: str = ""


def _criterion(catalog: F95Catalog, key: str, default: float) -> float:
    try:
        return float(catalog.criteria.get(key, default))
    except (TypeError, ValueError):
        return default


def _percent(value: float) -> str:
    return f"{abs(value):.0%}"


def _improvement_text(value: float) -> str:
    if value >= 0:
        return tr("{value} lower", value=_percent(value))
    return tr("{value} higher", value=_percent(value))


def _evidence_rows(catalog: F95Catalog, comparison: dict) -> tuple[F95EvidenceRow, ...]:
    n = int(comparison["n"])
    wins = int(comparison["point_wins"])
    required = int(comparison["required_wins"])
    minimum = _criterion(catalog, "minimum_rmse_improvement", 0.15)
    maximum = _criterion(catalog, "maximum_limit_rmse_ratio", 1.10)
    baseline = model_short(comparison["baseline"])
    return (
        F95EvidenceRow(
            tr("F95 error"),
            tr("{count} held-out experiments", count=n),
            f"{comparison['baseline_rmse']:.3f}",
            f"{comparison['candidate_rmse']:.3f}",
            tr("≥ {value} lower", value=f"{minimum:.0%}"),
            _improvement_text(float(comparison["relative_improvement"])),
            bool(comparison["improvement_pass"]),
        ),
        F95EvidenceRow(
            tr("Closer predictions"),
            tr("Same {count} experiments", count=n),
            "—",
            tr("{wins} of {count}", wins=wins, count=n),
            tr("≥ {wins} of {count}", wins=required, count=n),
            tr("{wins} of {count}", wins=wins, count=n),
            bool(comparison["consistency_pass"]),
        ),
        F95EvidenceRow(
            tr("D50 limit error"),
            tr("Relative, same experiments"),
            f"{comparison['baseline_limit_rmse']:.3f}",
            f"{comparison['candidate_limit_rmse']:.3f}",
            tr("≤ {value}× {model}", value=f"{maximum:.2f}", model=baseline),
            f"{float(comparison['guard_ratio']):.2f}×",
            bool(comparison["guard_pass"]),
        ),
    )


def _comparison_note(catalog: F95Catalog, comparison: dict, chosen: str) -> str:
    candidate = mode_name(comparison["candidate"])
    if comparison["passed"]:
        return tr(
            "{candidate} also passed, but {chosen} is more specific and passed too.",
            candidate=candidate,
            chosen=mode_name(chosen),
        )
    minimum = _criterion(catalog, "minimum_rmse_improvement", 0.15)
    maximum = _criterion(catalog, "maximum_limit_rmse_ratio", 1.10)
    n = int(comparison["n"])
    reasons = []
    if not comparison["improvement_pass"]:
        reasons.append(
            tr(
                "{error} error, {minimum} lower needed",
                error=_improvement_text(float(comparison["relative_improvement"])),
                minimum=f"{minimum:.0%}",
            )
        )
    if not comparison["consistency_pass"]:
        reasons.append(
            tr(
                "closer on {wins} of {count}, {required} needed",
                wins=int(comparison["point_wins"]),
                count=n,
                required=int(comparison["required_wins"]),
            )
        )
    if not comparison["guard_pass"]:
        reasons.append(
            tr(
                "D50 limit error {ratio}×, at most {maximum}× allowed",
                ratio=f"{float(comparison['guard_ratio']):.2f}",
                maximum=f"{maximum:.2f}",
            )
        )
    return tr(
        "{candidate} was also tested against {baseline} and not chosen: {reasons}.",
        candidate=candidate,
        baseline=mode_name(comparison["baseline"]),
        reasons="; ".join(reasons),
    )


def explain(
    catalog: F95Catalog,
    choice: F95Choice,
    settings: StabilitySettings,
    oil_id: int | None,
    oil_label: str,
) -> F95Explanation:
    """What the card says about the F95 in use, and the evidence behind it."""
    known = oil_id is not None and str(oil_id) in catalog.known_oils
    subject = oil_label if known else tr("custom oils")
    short_subject = str(oil_id) if known else tr("custom oils")
    phrase = treatment_phrase(settings.treatment)
    comparisons = list(choice.comparisons)
    title = tr("{model} F95", model=mode_name(choice.model))

    if known:
        held_out = tr("held-out release conditions")
        subtitle = tr(
            "Each F95 was refitted without one release condition (3 mm, 2 mm, 2 mm with gas) "
            "and asked to predict it. Lower error is better."
        )
    else:
        held_out = tr("held-out oils")
        subtitle = tr(
            "Each F95 was refitted without one oil and asked to predict it. Lower error is better."
        )

    automatic_model = choice.model
    if settings.f95_mode != F95_AUTO:
        automatic_model = catalog.resolve(
            mechanism=MECHANISMS[settings.treatment], oil_id=oil_id
        ).model

    # The comparison that decided the automatic choice.
    decisive = None
    if automatic_model != GLOBAL:
        decisive = next(
            (c for c in comparisons if c["passed"] and c["candidate"] == automatic_model), None
        )
    if decisive is None and comparisons:
        decisive = comparisons[-1]

    if settings.f95_mode != F95_AUTO:
        text = tr(
            "Chosen manually. The automatic choice for {subject} {treatment} is {model}.",
            subject=short_subject,
            treatment=phrase,
            model=mode_name(automatic_model),
        )
    elif automatic_model == GLOBAL:
        text = tr(
            "No more specific F95 passed the tests for {subject} {treatment}, so the "
            "global value from all measured distributions is used.",
            subject=subject,
            treatment=phrase,
        )
    elif decisive is not None:
        text = tr(
            "Best for {subject} {treatment}: {value} lower F95 error than the {baseline} "
            "value when predicting {held_out}.",
            subject=subject,
            treatment=phrase,
            value=_percent(float(decisive["relative_improvement"])),
            baseline=model_short(decisive["baseline"]).lower(),
            held_out=held_out,
        )
    else:
        text = ""

    if decisive is None:
        return F95Explanation(title, text)

    if decisive["passed"] and decisive["candidate"] == automatic_model:
        evidence_title = tr(
            "Why {model} for {subject} {treatment}",
            model=mode_name(automatic_model),
            subject=short_subject,
            treatment=phrase,
        )
    else:
        evidence_title = tr(
            "Why not {model} for {subject} {treatment}",
            model=mode_name(decisive["candidate"]),
            subject=short_subject,
            treatment=phrase,
        )
    others = [c for c in comparisons if c is not decisive]
    note = " ".join(_comparison_note(catalog, c, automatic_model) for c in others)
    return F95Explanation(
        title,
        text,
        evidence_title,
        subtitle,
        model_short(decisive["baseline"]),
        model_short(decisive["candidate"]),
        _evidence_rows(catalog, decisive),
        note,
    )


def ift_reference_hint(
    settings: StabilitySettings, ift_applied: bool, ift_treatment: str, ift_name: str
) -> tuple[str, bool] | None:
    """(text, matches) about the IFT reference the user applied, or None."""
    if not ift_applied:
        return None
    expected = IFT_TREATMENT_MECHANISM.get(ift_treatment)
    if expected == settings.treatment:
        return tr("Matches your IFT reference: {name}", name=ift_name), True
    return tr("Your IFT reference is for {name}; check the treatment.", name=ift_name), False
