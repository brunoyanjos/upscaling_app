"""Design tokens for the Upscaling App PySide6 desktop interface.

Sizes use logical Qt pixels. The operating system remains responsible for DPI
scaling; the user-selected text scale is applied on top of that baseline.
The QSS that consumes these tokens lives in ``stylesheet.py``.
"""

SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "xxl": 32,
    "huge": 48,
    "massive": 64,
}

# Font size, target line height (Qt Style Sheets have no CSS line-height).
TYPOGRAPHY = {
    "display": (40, 48),
    "h1": (30, 38),
    "h2": (24, 32),
    "h3": (18, 26),
    "body_lg": (16, 24),
    "body_md": (15, 22),
    "body_sm": (13, 20),
    "caption": (12, 16),
}

TEXT_SCALES = (100, 125, 150)
DEFAULT_TEXT_SCALE = 100

FONT_SANS = '"Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif'
FONT_MONO = '"IBM Plex Mono", "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace'

COLORS = {
    # Surfaces
    "background": "#F5F6F8",
    "surface": "#FFFFFF",
    "surface_subtle": "#F9FAFB",
    "surface_sunken": "#F2F4F7",
    # Sidebar and the dark D50 tile
    "sidebar": "#0B1220",
    "sidebar_active": "#1E293B",
    "sidebar_border": "#334155",
    "sidebar_text": "#94A3B8",
    "sidebar_value": "#CBD5E1",
    # Text
    "text": "#101828",
    "text_secondary": "#344054",
    "text_muted": "#475467",
    "text_soft": "#667085",
    "placeholder": "#98A2B3",
    # Lines
    "border": "#E4E7EC",
    "border_strong": "#D0D5DD",
    "divider": "#F2F4F7",
    # Accent (blue)
    "accent": "#1D4ED8",
    "accent_hover": "#1E40AF",
    "accent_pressed": "#1E3A8A",
    "accent_light": "#EFF4FF",
    "accent_ring": "#C7D7FE",
    # Status
    "success": "#067647",
    "success_light": "#ECFDF3",
    "success_dot": "#17B26A",
    "warning": "#B54708",
    "warning_border": "#F79009",
    "warning_light": "#FFFAEB",
    "warning_ring": "#FEF0C7",
    "error": "#B42318",
    "error_light": "#FEF3F2",
    "error_border": "#FDA29B",
}

RADIUS = {"sm": 8, "md": 10, "lg": 12, "xl": 16, "pill": 999}


def _check_scale(scale: int) -> None:
    if scale not in TEXT_SCALES:
        raise ValueError(f"Unsupported text scale: {scale}")


def scaled_space(token: str, scale: int) -> int:
    """Keep spaces/paddings aligned to a 4-logical-pixel grid."""
    _check_scale(scale)
    return max(4, 4 * round(SPACING[token] * scale / 400))


def scaled_type(token: str, scale: int) -> tuple[int, int]:
    _check_scale(scale)
    size, height = TYPOGRAPHY[token]
    return round(size * scale / 100), round(height * scale / 100)


def scaled_px(value: float, scale: int) -> int:
    """Scale an arbitrary logical size (widths, icon sizes)."""
    _check_scale(scale)
    return round(value * scale / 100)
