"""Runs the SSDI prediction off the UI thread."""

from PySide6.QtCore import QThread, Signal

from upscaling_app.upscaling.ssdi.field_stability import evaluate_field_stability
from upscaling_app.upscaling.ssdi.prediction import predict_field_ssdi


class PredictionWorker(QThread):
    """Emits (result, stability) where stability is a FieldStabilityResult or None."""

    completed = Signal(object, object)
    failed = Signal(str)

    def __init__(self, scenario, a, b, parent=None, *, stability=None):
        """``stability``: None, or (F95Choice, water_density, water_viscosity)."""
        super().__init__(parent)
        self.scenario = scenario
        self.a = a
        self.b = b
        self.stability = stability

    def run(self):
        try:
            result = predict_field_ssdi(
                scenario=self.scenario,
                a=self.a,
                b=self.b,
            )
            stability = None
            if self.stability is not None:
                choice, water_density, water_viscosity = self.stability
                stability = evaluate_field_stability(
                    prediction=result,
                    scenario=self.scenario,
                    calibration=choice,
                    water_density=water_density,
                    water_viscosity=water_viscosity,
                )
        except Exception as error:
            self.failed.emit(str(error))
        else:
            self.completed.emit(result, stability)
