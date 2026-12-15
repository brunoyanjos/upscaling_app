"""Runs a batch off the UI thread."""

from PySide6.QtCore import QThread, Signal

from upscaling_app.gui.ssdi.batch.model import RowJob, run_jobs
from upscaling_app.upscaling.ssdi.prediction import predict_field_ssdi


class BatchWorker(QThread):
    progress = Signal(int, int)  # done, total
    completed = Signal(object)  # list[RowOutcome]

    def __init__(self, jobs: list[RowJob], parent=None):
        super().__init__(parent)
        self.jobs = jobs

    def run(self):
        outcomes = run_jobs(self.jobs, predict_field_ssdi, self.progress.emit)
        self.completed.emit(outcomes)
