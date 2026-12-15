"""Searchable, expandable oil picker."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QWidget,
)
from shiboken6 import isValid

from upscaling_app.gui.i18n import tr
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import SmoothScroller, Ui, hbox, set_style_property, vbox

_MAX_HEIGHT = 16777215  # QWIDGETSIZE_MAX


class OilSelector(QWidget):
    oil_selected = Signal(object)  # int | None

    def __init__(
        self,
        ui: Ui,
        scroller: SmoothScroller,
        options: list[tuple[int | None, str]],
        selected_oil_id: int | None,
    ) -> None:
        super().__init__()
        self._ui = ui
        self._scroller = scroller
        self._labels = dict(options)
        self._selected = selected_oil_id
        self._height_animation: QPropertyAnimation | None = None

        layout = vbox(ui.space("sm") - 2, parent=self)
        label = ui.label(tr("Oil"), "fieldLabel")
        layout.addWidget(label)

        # Closed state: looks like an input with a chevron.
        self.button = QPushButton()
        self.button.setObjectName("selectButton")
        self.button.setMinimumHeight(ui.space("huge") - ui.space("xs"))
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(self.toggle)
        inner = hbox(ui.space("sm"), parent=self.button)
        inner.setContentsMargins(ui.space("md"), 0, ui.space("md"), 0)
        self._button_text = ui.label("", "selectText")
        self._button_text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        inner.addWidget(self._button_text, 1)
        chevron = ui.icon_label("chevron_down", 18, COLORS["text_soft"], 2.0)
        chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        inner.addWidget(chevron)
        label.setBuddy(self.button)
        layout.addWidget(self.button)

        layout.addWidget(self._build_panel(options))
        self._update_button_text()

    # ----- construction -------------------------------------------------

    def _build_panel(self, options) -> QFrame:
        ui = self._ui
        self.panel = QFrame()
        self.panel.setObjectName("pickerPanel")

        panel_layout = vbox(ui.space("sm"), parent=self.panel)
        margin = ui.space("md")
        panel_layout.setContentsMargins(margin, margin, margin, margin)

        self.search = QLineEdit()
        self.search.setObjectName("fieldInput")
        self.search.setProperty("mono", False)
        self.search.setPlaceholderText(tr("Search by oil ID or name…"))
        self.search.setAccessibleName(tr("Search oils"))
        self.search.setMinimumHeight(ui.space("huge") - ui.space("xs"))
        self.search.textChanged.connect(self._filter)
        panel_layout.addWidget(self.search)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMaximumHeight(ui.space("huge") * 6)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget "
            "{ background: transparent; }"
        )

        options_widget = QWidget()
        options_layout = vbox(2, parent=options_widget)

        self.option_buttons: dict[int | None, QPushButton] = {}
        for oil_id, text in options:
            button = QPushButton(text)
            button.setObjectName("listOption")
            button.setCheckable(True)
            button.setChecked(oil_id == self._selected)
            button.setMinimumHeight(ui.px(40))
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, value=oil_id: self.select(value))
            self.option_buttons[oil_id] = button
            options_layout.addWidget(button)

        options_layout.addStretch()
        scroll.setWidget(options_widget)
        panel_layout.addWidget(scroll)

        self.panel.hide()
        return self.panel

    # ----- behaviour ----------------------------------------------------

    def _update_button_text(self) -> None:
        text = self._labels.get(self._selected, self._labels.get(None, tr("Custom oil")))
        self._button_text.setText(text)
        self.button.setAccessibleName(tr("Select oil. Current: {name}", name=text))

    def _filter(self, search: str) -> None:
        query = search.strip().casefold()
        for button in self.option_buttons.values():
            button.setVisible(query in button.text().casefold())

    def toggle(self) -> None:
        if self.panel.isVisible():
            self.collapse()
            return

        self.panel.show()
        set_style_property(self.button, "open", True)
        QTimer.singleShot(0, self._reveal_panel)

    def _reveal_panel(self) -> None:
        # Keep the search input and roughly two choices visible.
        extra = 2 * self._ui.space("huge") + self._ui.space("md")
        self._scroller.reveal(
            self.search,
            self._ui.space("lg"),
            extra_below=extra,
            on_finish=lambda: self.search.setFocus() if self.panel.isVisible() else None,
        )

    def collapse(self) -> None:
        panel = self.panel
        self.search.clearFocus()
        set_style_property(self.button, "open", False)

        previous = self._height_animation
        if previous is not None and isValid(previous):
            previous.stop()
            previous.deleteLater()

        animation = QPropertyAnimation(panel, b"maximumHeight", self)
        animation.setDuration(300)
        animation.setStartValue(panel.height())
        animation.setEndValue(0)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def finish() -> None:
            panel.hide()
            panel.setMaximumHeight(_MAX_HEIGHT)
            QTimer.singleShot(0, self._scroll_to_button)

        animation.finished.connect(finish)
        self._height_animation = animation
        animation.start()

    def _scroll_to_button(self) -> None:
        # Show the selected oil and the properties around it.
        self._scroller.scroll_to(
            self.button,
            3 * self._ui.space("xxl"),
            on_finish=lambda: self.button.setFocus(Qt.FocusReason.OtherFocusReason),
        )

    def select(self, oil_id: int | None) -> None:
        self._selected = oil_id
        self._update_button_text()
        for current_id, button in self.option_buttons.items():
            button.setChecked(current_id == oil_id)

        self.collapse()
        self.search.clear()
        self.oil_selected.emit(oil_id)
