"""Form state of the SSMD page.

Kept by the window so it survives rebuilds (language and text size). The oil,
release and stability sections are shared with the SSDI page and read the
same attribute names as ``SSDIFormState``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from upscaling_app.gui.ssdi.stability import StabilitySettings
from upscaling_app.gui.ssmd.scenario import DEFAULT_FIELD_VALUES, WATER_BY_RATIO, SSMDPredictionRecord

SSMD_TREATMENT = "ssmd"


@dataclass
class SSMDFormState:
    values: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_FIELD_VALUES))
    selected_oil_id: int | None = None
    # No dispersant in SSMD: only the untreated IFT reference applies.
    ift_treatment: str = "untreated"
    ift_was_applied: bool = False
    assistant_expanded: bool = False
    water_input: str = WATER_BY_RATIO
    # Optional droplet-stability cap, with the SSMD mechanism fixed.
    stability: StabilitySettings = field(
        default_factory=lambda: StabilitySettings(treatment=SSMD_TREATMENT)
    )
    # Last successful prediction; cleared whenever an input changes.
    prediction: SSMDPredictionRecord | None = None
