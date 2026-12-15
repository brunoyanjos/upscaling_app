"""Form state shared by the SSDI sections.

The window rebuilds every widget when the text size changes; everything the
user chose or typed lives here so it survives the rebuild.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from upscaling_app.gui.ssdi.calibration_catalog import AUTO
from upscaling_app.gui.ssdi.scenario import DEFAULT_FIELD_VALUES, PredictionRecord
from upscaling_app.gui.ssdi.stability import StabilitySettings


@dataclass
class SSDIFormState:
    values: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_FIELD_VALUES))
    selected_oil_id: int | None = None
    selected_model: str = AUTO  # AUTO or a concrete model version
    ift_treatment: str = "untreated"
    ift_was_applied: bool = False
    assistant_expanded: bool = False
    calibration_advanced: bool = False
    # Optional droplet-stability correction (off by default).
    stability: StabilitySettings = field(default_factory=StabilitySettings)
    # Last successful prediction; cleared whenever an input changes.
    prediction: PredictionRecord | None = None
