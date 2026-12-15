"""Inline SVG icons and the application logo.

Icons are 24×24 stroke drawings tinted at render time, so no image files need
to ship with the package.
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from upscaling_app.gui.theme import COLORS

_STROKE = (
    'fill="none" stroke="{color}" stroke-width="{width}" '
    'stroke-linecap="round" stroke-linejoin="round"'
)

_PATHS = {
    "droplets": '<circle cx="7" cy="15" r="3"/><circle cx="15" cy="8" r="4"/>'
    '<circle cx="18" cy="17" r="2"/>',
    "curve": '<path d="M4 18c3-8 5-12 8-12s5 4 8 12"/>',
    # SSMD: a water jet hitting the release.
    "jet": '<path d="M3 12h7"/><path d="M14 8l7-3"/><path d="M14 12h7"/><path d="M14 16l7 3"/>'
           '<circle cx="12" cy="12" r="2"/>',
    "bars": '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/>'
    '<path d="M22 20H2"/>',
    "chevron_right": '<path d="M9 6l6 6-6 6"/>',
    "chevron_down": '<path d="M6 9l6 6 6-6"/>',
    "plus": '<path d="M12 5v14"/><path d="M5 12h14"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/>'
    '<path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/>'
    '<path d="M14 3v5h5"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 8v5"/>'
    '<path d="M12 16.5v.01"/>',
    "list": '<path d="M4 6h16"/><path d="M4 12h10"/><path d="M4 18h6"/>',
    "close": '<path d="M6 6l12 12"/><path d="M18 6L6 18"/>',
    "arrow_right": '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/>'
    '<path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18z"/>',
    "layers": '<rect x="4" y="4" width="16" height="5" rx="1.5"/>'
    '<rect x="4" y="11" width="16" height="5" rx="1.5"/><path d="M4 20h16"/>',
    "trash": '<path d="M4 7h16"/><path d="M10 11v6"/><path d="M14 11v6"/>'
    '<path d="M6 7l1 13h10l1-13"/><path d="M9 7V4h6v3"/>',
    "download": '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/>'
    '<path d="M12 7.5v.01"/>',
}

# Droplet mark drawn on a 32×32 grid (see the Logo artboard in the design).
_LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" rx="8.7" fill="{accent}"/>
<g transform="translate(5.33 5.33) scale(0.6667)">
<path d="M13 6c-4 5.2-7 9.2-7 13a7 7 0 0 0 14 0c0-3.8-3-7.8-7-13z" fill="#FFFFFF"/>
<path d="M9.5 19.5a3.5 3.5 0 0 0 3.5 3.5" fill="none" stroke="{accent}"
 stroke-width="1.8" stroke-linecap="round"/>
<circle cx="24" cy="9" r="3" fill="#FFFFFF" fill-opacity="0.85"/>
<circle cx="26" cy="17" r="1.8" fill="#FFFFFF" fill-opacity="0.6"/>
</g></svg>"""


def _device_pixel_ratio() -> float:
    app = QGuiApplication.instance()
    screen = app.primaryScreen() if app is not None else None
    return screen.devicePixelRatio() if screen is not None else 1.0


def _render(svg: str, size: int) -> QPixmap:
    ratio = _device_pixel_ratio()
    pixmap = QPixmap(round(size * ratio), round(size * ratio))
    pixmap.fill(Qt.GlobalColor.transparent)

    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, pixmap.width(), pixmap.height()))
    painter.end()

    pixmap.setDevicePixelRatio(ratio)
    return pixmap


@lru_cache(maxsize=256)
def pixmap(name: str, size: int, color: str = COLORS["text_muted"], width: float = 1.8) -> QPixmap:
    body = _PATHS[name]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        + _STROKE.format(color=color, width=width)
        + f">{body}</svg>"
    )
    return _render(svg, size)


def icon(name: str, size: int, color: str = COLORS["text_muted"], width: float = 1.8) -> QIcon:
    return QIcon(pixmap(name, size, color, width))


@lru_cache(maxsize=16)
def logo_pixmap(size: int, accent: str = COLORS["accent"]) -> QPixmap:
    return _render(_LOGO.format(accent=accent), size)
