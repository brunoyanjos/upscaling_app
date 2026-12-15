"""Runs an SSMD batch off the UI thread."""

from PySide6.QtCore import QThread, Signal

from upscaling_app.gui.ssmd.batch.model import SSMDRowJob, run_jobs


class SSMDBatchWorker(QThread):
    progress = Signal(int, int)  # done, total
    completed = Signal(object)  # list[SSMDRowOutcome]

    def __init__(self, service, jobs: list[SSMDRowJob], parent=None):
        super().__init__(parent)
        self.service = service
        self.jobs = jobs

    def run(self):
        self.completed.emit(run_jobs(self.service, self.jobs, self.progress.emit))
