"""Runs an SSMD field prediction off the UI thread."""

from PySide6.QtCore import QThread, Signal


class SSMDPredictionWorker(QThread):
    """Emits the SSMDFieldResult, or the error message."""

    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, service, request, parent=None):
        super().__init__(parent)
        self.service = service
        self.request = request

    def run(self):
        try:
            result = self.service.predict(self.request)
        except Exception as error:  # shown to the user, never raised in Qt
            self.failed.emit(str(error))
        else:
            self.completed.emit(result)
