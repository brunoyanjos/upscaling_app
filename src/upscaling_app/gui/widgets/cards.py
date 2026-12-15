"""Card containers and small display tiles."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QWidget

from upscaling_app.gui.widgets.base import Ui, hbox, vbox


class SectionCard(QFrame):
    """White card with a numbered step, title, subtitle and an indented body.

    Add content to ``card.body``.
    """

    def __init__(
        self,
        ui: Ui,
        title: str,
        subtitle: str = "",
        *,
        step: int | None = None,
        trailing: QWidget | None = None,
    ) -> None:
        super().__init__()
        self.setObjectName("card")

        outer = vbox(ui.space("lg") + ui.space("xs"), parent=self)
        margin = ui.space("xl")
        outer.setContentsMargins(margin, margin, margin, margin)

        header = hbox(ui.space("md") + 2)
        indent = 0

        if step is not None:
            badge = QLabel(str(step))
            badge.setObjectName("stepBadge")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            side = ui.px(28)
            badge.setFixedSize(side, side)
            header.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            indent = side + header.spacing()

        text = vbox(ui.space("xs"))
        self.title_label = ui.label(title, "cardTitle", wrap=True)
        text.addWidget(self.title_label)
        if subtitle:
            self.subtitle_label = ui.label(subtitle, "cardSubtitle", wrap=True)
            text.addWidget(self.subtitle_label)
        header.addLayout(text, 1)

        if trailing is not None:
            header.addWidget(trailing, 0, Qt.AlignmentFlag.AlignTop)

        outer.addLayout(header)

        self.body = vbox(ui.space("lg") + ui.space("xs"))
        self.body.setContentsMargins(indent, 0, 0, 0)
        outer.addLayout(self.body)


class MetricTile(QFrame):
    """Name over a large monospaced value (e.g. a model coefficient)."""

    def __init__(self, ui: Ui, name: str, value: str = "—") -> None:
        super().__init__()
        self.setObjectName("metricTile")
        layout = vbox(ui.space("xs") + 2, parent=self)
        margin = ui.space("lg")
        layout.setContentsMargins(margin, margin, margin, margin)

        layout.addWidget(ui.label(name, "metricName"))
        self.value = ui.label(value, "metricValue")
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.value)
