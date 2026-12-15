"""Dark navigation sidebar with the app logo."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QWidget

from upscaling_app.gui import icons
from upscaling_app.gui.i18n import tr
from upscaling_app.gui.theme import COLORS
from upscaling_app.gui.widgets import Ui, hbox, vbox

SIDEBAR_WIDTHS = {100: 264, 125: 320, 150: 380}

# (page, icon, label); page None = not available yet
NAV_ITEMS = (
    ("prediction", "droplets", "SSDI · Prediction"),
    ("batch", "layers", "SSDI · Batch"),
    ("ssmd", "jet", "SSMD · Prediction"),
    ("ssmd_batch", "layers", "SSMD · Batch"),
    (None, "bars", "Distributions"),
)


def _nav_item(
    ui: Ui,
    icon_name: str,
    text: str,
    *,
    active: bool,
    available: bool,
    on_click: Callable[[], None] | None,
) -> QWidget:
    if available and not active:
        item = QPushButton()
        item.setCursor(Qt.CursorShape.PointingHandCursor)
        if on_click is not None:
            item.clicked.connect(on_click)
    else:
        item = QFrame()
    item.setObjectName("navItem")
    item.setProperty("active", active)
    item.setMinimumHeight(ui.px(44))

    row = hbox(ui.space("md") - 2, parent=item)
    row.setContentsMargins(ui.space("md"), 0, ui.space("md"), 0)

    color = "#FFFFFF" if active else COLORS["sidebar_text"]
    icon = ui.icon_label(icon_name, 18, color)
    row.addWidget(icon)

    label = ui.label(tr(text), "navText")
    label.setProperty("active", active)
    row.addWidget(label, 1)

    for child in (icon, label):
        child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    if active:
        dot = QLabel()
        dot.setObjectName("navDot")
        dot.setFixedSize(6, 6)
        row.addWidget(dot)
        item.setAccessibleName(tr("{name}, current page", name=tr(text)))
    elif available:
        item.setAccessibleName(tr(text))
    else:
        row.addWidget(ui.label(tr("Soon"), "soonBadge"), 0, Qt.AlignmentFlag.AlignVCenter)
        item.setToolTip(tr("Coming later"))
        item.setAccessibleName(tr("{name}, coming later", name=tr(text)))

    return item


def build_sidebar(
    ui: Ui,
    current_page: str = "prediction",
    on_navigate: Callable[[str], None] | None = None,
) -> QFrame:
    side = QFrame()
    side.setObjectName("sidebar")
    side.setFixedWidth(SIDEBAR_WIDTHS[ui.scale])

    layout = vbox(0, parent=side)
    layout.setContentsMargins(ui.space("lg"), ui.space("xl"), ui.space("lg"), ui.space("xl"))

    brand = hbox(ui.space("md"))
    brand.setContentsMargins(ui.space("sm"), 0, 0, 0)
    logo = QLabel()
    side_px = ui.px(36)
    logo.setPixmap(icons.logo_pixmap(side_px))
    logo.setFixedSize(side_px, side_px)
    logo.setAccessibleName(tr("Upscaling logo"))
    brand.addWidget(logo)

    names = vbox(2)
    names.addWidget(ui.label("Upscaling", "brand"))
    names.addWidget(ui.label(tr("Scientific toolkit"), "brandSubtitle"))
    brand.addLayout(names, 1)
    layout.addLayout(brand)

    layout.addSpacing(ui.space("xxl"))

    heading = ui.label(tr("MODELLING"), "navHeading")
    heading.setContentsMargins(ui.space("md"), 0, 0, ui.space("sm"))
    layout.addWidget(heading)

    for index, (page, icon_name, text) in enumerate(NAV_ITEMS):
        if index:
            layout.addSpacing(ui.space("xs"))
        on_click = None
        if page is not None and on_navigate is not None:
            on_click = lambda _checked=False, target=page: on_navigate(target)  # noqa: E731
        layout.addWidget(
            _nav_item(
                ui,
                icon_name,
                text,
                active=page == current_page,
                available=page is not None,
                on_click=on_click,
            )
        )

    layout.addStretch()

    footer = ui.label(tr("Research application · v0.1"), "sideFooter", wrap=True)
    footer.setContentsMargins(ui.space("md"), 0, 0, 0)
    footer.setAlignment(Qt.AlignmentFlag.AlignLeft)
    layout.addWidget(footer)

    return side
