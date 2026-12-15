"""Fixed page header: breadcrumb, status, text-size and language controls, title."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QPushButton, QWidget

from upscaling_app.gui.i18n import LANGUAGE_LABELS, LANGUAGE_NAMES, LANGUAGES, tr
from upscaling_app.gui.theme import COLORS, TEXT_SCALES
from upscaling_app.gui.widgets import Ui, hbox, vbox


class PageHeader(QWidget):
    scale_requested = Signal(int)
    language_requested = Signal(str)

    def __init__(
        self,
        ui: Ui,
        *,
        breadcrumb: tuple[str, ...],
        status: str,
        title: str,
        subtitle: str,
        current_scale: int,
        current_language: str,
    ) -> None:
        super().__init__()
        self.setObjectName("header")
        self.scale_buttons: dict[int, QPushButton] = {}
        self.language_buttons: dict[str, QPushButton] = {}

        layout = vbox(0, parent=self)
        margin = ui.space("xxl") + ui.space("sm")
        layout.setContentsMargins(margin, ui.space("xl"), margin, ui.space("lg"))

        top = hbox(ui.space("lg"))
        self._top = top
        top.addLayout(self._breadcrumb(ui, breadcrumb))
        top.addStretch()

        # An empty status shows no pill.
        self._pill = None
        if status:
            pill = ui.label(
                f'<span style="color:{COLORS["success_dot"]}">●</span>&nbsp; {status}',
                "statusPill",
            )
            pill.setTextFormat(Qt.TextFormat.RichText)
            self._pill = pill
            top.addWidget(pill)
            top.addSpacing(ui.space("sm"))
        top.addLayout(self._language_control(ui, current_language))
        top.addLayout(self._scale_control(ui, current_scale))
        layout.addLayout(top)

        layout.addSpacing(ui.space("xl"))
        layout.addWidget(ui.label(title, "title", wrap=True))
        layout.addSpacing(ui.space("xs"))
        layout.addWidget(ui.label(subtitle, "subtitle", wrap=True))

    @staticmethod
    def _breadcrumb(ui: Ui, parts: tuple[str, ...]):
        row = hbox(ui.space("sm"))
        for index, part in enumerate(parts):
            last = index == len(parts) - 1
            row.addWidget(ui.label(part, "breadcrumbCurrent" if last else "breadcrumb"))
            if not last:
                row.addWidget(
                    ui.icon_label("chevron_right", 14, COLORS["placeholder"], 2.0)
                )
        return row

    @staticmethod
    def _segmented(ui: Ui, accessible_name: str):
        frame = QFrame()
        frame.setObjectName("segmented")
        frame.setAccessibleName(accessible_name)
        inner = hbox(2, parent=frame)
        inner.setContentsMargins(3, 3, 3, 3)
        group = QButtonGroup(frame)
        group.setExclusive(True)
        return frame, inner, group

    @staticmethod
    def _segment(ui: Ui, text: str, checked: bool) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("segment")
        button.setCheckable(True)
        button.setChecked(checked)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(ui.px(30))
        button.ensurePolished()
        button.setMinimumWidth(button.sizeHint().width())  # never squash "150%"
        return button

    def _language_control(self, ui: Ui, current_language: str):
        row = hbox(ui.space("sm"))
        frame, inner, group = self._segmented(ui, tr("Language"))

        globe = ui.icon_label("globe", 15, COLORS["text_muted"])
        globe.setToolTip(tr("Language"))
        inner.addSpacing(ui.space("sm") - 2)
        inner.addWidget(globe)
        inner.addSpacing(2)

        for code in LANGUAGES:
            button = self._segment(ui, LANGUAGE_LABELS[code], code == current_language)
            button.setAccessibleName(LANGUAGE_NAMES[code])
            button.setToolTip(LANGUAGE_NAMES[code])
            button.clicked.connect(
                lambda _checked=False, value=code: self.language_requested.emit(value)
            )
            group.addButton(button)
            self.language_buttons[code] = button
            inner.addWidget(button)

        row.addWidget(frame)
        return row

    def _scale_control(self, ui: Ui, current_scale: int):
        row = hbox(ui.space("sm"))
        self._scale_label = ui.label(tr("Text size"), "scaleLabel")
        row.addWidget(self._scale_label)
        frame, inner, group = self._segmented(ui, tr("Text size"))

        for scale in TEXT_SCALES:
            button = self._segment(ui, f"{scale}%", scale == current_scale)
            button.setAccessibleName(tr("Text size {scale} percent", scale=scale))
            button.setToolTip(
                tr("Display text at {scale}% of the base size", scale=scale)
            )
            button.clicked.connect(
                lambda _checked=False, value=scale: self.scale_requested.emit(value)
            )
            group.addButton(button)
            self.scale_buttons[scale] = button
            inner.addWidget(button)

        row.addWidget(frame)
        return row

    def resizeEvent(self, event) -> None:
        """Drop the least important items when the top row does not fit."""
        super().resizeEvent(event)
        margins = self.layout().contentsMargins()
        available = self.width() - margins.left() - margins.right()
        # Hidden in this order.
        optional = tuple(w for w in (self._scale_label, self._pill) if w is not None)
        for widget in optional:
            widget.show()
        for widget in optional:
            if self._top.sizeHint().width() <= available:
                break
            widget.hide()

