"""Reusable widgets for the Upscaling App interface."""

from upscaling_app.gui.widgets.base import (
    Ui,
    clear_layout,
    hbox,
    repolish,
    set_style_property,
    short_source,
    vbox,
)
from upscaling_app.gui.widgets.cards import MetricTile, SectionCard
from upscaling_app.gui.widgets.inputs import NumericField, UnitLineEdit, attach_number_validator
from upscaling_app.gui.widgets.scrolling import SmoothScroller
from upscaling_app.gui.widgets.segmented import SegmentedChoice
from upscaling_app.gui.widgets.switch import ToggleSwitch

__all__ = [
    "MetricTile",
    "NumericField",
    "SectionCard",
    "SegmentedChoice",
    "SmoothScroller",
    "ToggleSwitch",
    "Ui",
    "UnitLineEdit",
    "attach_number_validator",
    "clear_layout",
    "hbox",
    "repolish",
    "set_style_property",
    "short_source",
    "vbox",
]
