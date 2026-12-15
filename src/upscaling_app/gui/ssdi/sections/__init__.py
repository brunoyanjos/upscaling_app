"""The cards that make up the SSDI prediction page."""

from upscaling_app.gui.ssdi.sections.calibration import CalibrationSection
from upscaling_app.gui.ssdi.sections.oil_properties import OilPropertiesSection
from upscaling_app.gui.ssdi.sections.prediction_panel import PredictionPanel
from upscaling_app.gui.ssdi.sections.release_conditions import ReleaseConditionsSection
from upscaling_app.gui.ssdi.sections.stability import StabilitySection

__all__ = [
    "CalibrationSection",
    "OilPropertiesSection",
    "PredictionPanel",
    "ReleaseConditionsSection",
    "StabilitySection",
]
