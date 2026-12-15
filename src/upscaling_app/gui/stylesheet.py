"""Qt Style Sheet for the application, rendered from the tokens in theme.py.

Widgets are styled by objectName; states that Qt has no pseudo-class for
(selected, warning, locked…) use dynamic properties, e.g.
``QLabel#hint[tone="warning"]``. After changing such a property call
``widgets.base.repolish(widget)``.
"""

from string import Template

from upscaling_app.gui.theme import (
    COLORS,
    DEFAULT_TEXT_SCALE,
    FONT_MONO,
    FONT_SANS,
    RADIUS,
    SPACING,
    TEXT_SCALES,
    TYPOGRAPHY,
    scaled_px,
    scaled_space,
    scaled_type,
)

_QSS = Template("""
/* ---------- Base ---------- */
QWidget#window, QWidget#body, QWidget#scrollContent, QWidget#header {
    background-color: $background;
    color: $text;
    font-family: $font_sans;
    font-size: ${body_md}px;
}
QScrollArea {
    background-color: $background;
    border: none;
}
QLabel {
    background: transparent;
    color: $text;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background-color: $border_strong;
    border-radius: 3px;
    min-height: 40px;
}
QScrollBar::handle:vertical:hover {
    background-color: $placeholder;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QToolTip {
    background-color: $sidebar;
    color: white;
    border: none;
    padding: ${space_xs}px ${space_sm}px;
    font-size: ${body_sm}px;
}

/* ---------- Sidebar ---------- */
QFrame#sidebar {
    background-color: $sidebar;
    border: none;
}
QLabel#brand {
    color: white;
    font-size: ${body_lg}px;
    font-weight: 600;
}
QLabel#brandSubtitle, QLabel#navHeading, QLabel#sideFooter {
    color: $sidebar_text;
    font-size: ${caption}px;
}
QLabel#navHeading {
    font-weight: 600;
    letter-spacing: 1px;
}
QFrame#navItem, QPushButton#navItem {
    background: transparent;
    border: 1px solid transparent;
    border-radius: ${radius_md}px;
    text-align: left;
}
QFrame#navItem[active="true"] {
    background-color: $sidebar_active;
}
QPushButton#navItem:hover {
    background-color: #131C2E;
}
QPushButton#navItem:focus {
    border: 1px solid $accent_ring;
}
QLabel#navText {
    color: $sidebar_text;
    font-size: ${body_sm}px;
}
QLabel#navText[active="true"] {
    color: white;
    font-weight: 600;
}
QLabel#navDot {
    background-color: $accent;
    border-radius: 3px;
}
QLabel#soonBadge {
    color: $sidebar_text;
    border: 1px solid $sidebar_border;
    border-radius: ${radius_sm}px;
    padding: 2px ${space_sm}px;
    font-size: ${caption}px;
}

/* ---------- Header ---------- */
QLabel#breadcrumb {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QLabel#breadcrumbCurrent {
    color: $text;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#statusPill {
    color: $success;
    background-color: $success_light;
    border-radius: ${badge_radius}px;
    padding: ${space_xs}px ${space_md}px;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#scaleLabel {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QFrame#segmented {
    background-color: $surface_sunken;
    border: 1px solid $border;
    border-radius: ${radius_md}px;
}
QPushButton#segment {
    background: transparent;
    color: $text_muted;
    border: 1px solid transparent;
    border-radius: ${radius_sm}px;
    padding: ${space_xs}px ${space_md}px;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QPushButton#segment:hover {
    color: $text;
}
QPushButton#segment:checked {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
}
QPushButton#segment:focus {
    border: 1px solid $accent;
}
QLabel#title {
    color: $text;
    font-size: ${h1}px;
    font-weight: 600;
}
QLabel#subtitle {
    color: $text_muted;
    font-size: ${body_md}px;
}

/* ---------- Cards ---------- */
QFrame#card {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: ${radius_xl}px;
}
QLabel#stepBadge {
    background-color: $surface_sunken;
    color: $text_secondary;
    border-radius: ${step_radius}px;
    font-family: $font_mono;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#cardTitle {
    color: $text;
    font-size: ${h3}px;
    font-weight: 600;
}
QLabel#cardSubtitle, QLabel#description {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QLabel#description {
    color: $text_secondary;
}
QLabel#fieldLabel, QLabel#subheading {
    color: $text_secondary;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#hint, QLabel#note {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QLabel#hint[tone="warning"] {
    color: $warning;
    font-weight: 500;
}

/* ---------- Inputs ---------- */
QLineEdit#fieldInput {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: ${radius_md}px;
    padding: 0px ${space_md}px;
    font-size: ${body_md}px;
    selection-background-color: $accent_ring;
    selection-color: $text;
}
QLineEdit#fieldInput[mono="true"] {
    font-family: $font_mono;
}
QLineEdit#fieldInput:hover {
    border-color: $text_soft;
}
QLineEdit#fieldInput:focus {
    border: 2px solid $accent;
    padding: 0px ${space_md_focus}px;
}
QLineEdit#fieldInput[state="warning"] {
    border: 2px solid $warning_border;
    background-color: $warning_light;
    padding: 0px ${space_md_focus}px;
}
QLineEdit#fieldInput[state="warning"]:focus {
    border: 2px solid $accent;
    background-color: $surface;
}
/* Compact inputs inside table cells */
QLineEdit#fieldInput[compact="true"] {
    padding: 0px ${space_sm}px;
}
QLineEdit#fieldInput[compact="true"]:focus,
QLineEdit#fieldInput[compact="true"][state="warning"] {
    padding: 0px ${space_sm_focus}px;
}
QLabel#unitSuffix {
    color: $text_soft;
    font-family: $font_mono;
    font-size: ${body_sm}px;
}

QPushButton#selectButton {
    background-color: $surface;
    border: 1px solid $border_strong;
    border-radius: ${radius_md}px;
}
QPushButton#selectButton:hover {
    border-color: $text_soft;
}
QPushButton#selectButton:focus, QPushButton#selectButton[open="true"] {
    border: 2px solid $accent;
}
QLabel#selectText {
    color: $text;
    font-size: ${body_md}px;
}
QFrame#pickerPanel {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: ${radius_lg}px;
}
QPushButton#listOption {
    background: transparent;
    color: $text;
    border: 1px solid transparent;
    border-radius: ${radius_sm}px;
    padding: ${space_sm}px ${space_md}px;
    text-align: left;
    font-size: ${body_md}px;
}
QPushButton#listOption:hover {
    background-color: $surface_subtle;
}
QPushButton#listOption:checked {
    background-color: $accent_light;
    color: $accent;
    font-weight: 600;
}
QPushButton#listOption:focus {
    border: 1px solid $accent;
}

/* ---------- Buttons ---------- */
QPushButton#secondaryButton {
    background-color: $surface;
    color: $text_secondary;
    border: 1px solid $border_strong;
    border-radius: ${radius_md}px;
    padding: ${space_sm}px ${space_lg}px;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QPushButton#secondaryButton:hover {
    background-color: $surface_subtle;
    border-color: $text_soft;
}
QPushButton#secondaryButton:pressed {
    background-color: $surface_sunken;
}
QPushButton#secondaryButton:focus {
    border: 2px solid $accent;
}
QPushButton#secondaryButton:disabled {
    color: $placeholder;
    border-color: $border;
    background-color: $surface_subtle;
}
QPushButton#primaryButton {
    background-color: $accent;
    color: white;
    border: none;
    border-radius: ${radius_lg}px;
    padding: ${space_md}px ${space_xl}px;
    font-size: ${body_md}px;
    font-weight: 600;
}
QPushButton#primaryButton:hover {
    background-color: $accent_hover;
}
QPushButton#primaryButton:pressed {
    background-color: $accent_pressed;
}
QPushButton#primaryButton:focus {
    border: 2px solid $accent_pressed;
}
QPushButton#primaryButton:disabled {
    background-color: $accent_ring;
    color: $accent_pressed;
}
QPushButton#iconButton {
    background: transparent;
    border: none;
    border-radius: ${radius_sm}px;
}
QPushButton#iconButton:hover {
    background-color: $surface_sunken;
}
QPushButton#iconButton:focus {
    border: 1px solid $accent;
}

QFrame#banner {
    background-color: $accent_light;
    border: 1px solid $accent_ring;
    border-radius: ${radius_lg}px;
}
QLabel#bannerText {
    color: $text_secondary;
    font-size: ${body_sm}px;
}

/* ---------- Calibration ---------- */
QPushButton#modelOption {
    background-color: $surface;
    border: 1px solid $border_strong;
    border-radius: ${radius_lg}px;
}
QPushButton#modelOption:hover {
    border-color: $text_soft;
}
QPushButton#modelOption:checked {
    background-color: $accent_light;
    border: 2px solid $accent;
}
QPushButton#modelOption:focus {
    border: 2px solid $accent;
}
QPushButton#modelOption:disabled {
    background-color: $surface_subtle;
    border: 1px dashed $border_strong;
}
QLabel#modelTitle {
    color: $text;
    font-size: ${body_md}px;
    font-weight: 600;
}
QLabel#modelTitle[selected="true"] {
    color: $accent;
}
QLabel#modelTitle[locked="true"] {
    color: $text_muted;
}
QLabel#modelDetail {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QLabel#modelDetail[selected="true"] {
    color: $text_secondary;
}
QFrame#metricTile {
    background-color: $surface_subtle;
    border: 1px solid $border;
    border-radius: ${radius_lg}px;
}
QLabel#metricName {
    color: $text_muted;
    font-size: ${caption}px;
    font-weight: 600;
}
QLabel#metricValue {
    color: $text;
    font-family: $font_mono;
    font-size: ${h2}px;
    font-weight: 500;
}
QFrame#metricTile[tone="warning"] {
    background-color: $warning_light;
    border: 1px solid $warning_border;
}
QLabel#metricName[tone="warning"] {
    color: $warning;
}
QLabel#derivedValue {
    color: $text;
    font-family: $font_mono;
    font-size: ${h3}px;
    font-weight: 500;
}
QLabel#derivedUnit {
    color: $text_soft;
    font-family: $font_mono;
    font-size: ${caption}px;
}
QLabel#tileNote {
    color: $text_muted;
    font-size: ${caption}px;
}
QLabel#tileNote[tone="warning"] {
    color: $warning;
    font-weight: 500;
}
QFrame#chainBox {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: ${radius_lg}px;
}
QLabel#chainValue {
    color: $text_secondary;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#chainValue[accent="true"] {
    color: $accent;
}
QFrame#noteBox {
    background-color: $surface_subtle;
    border: 1px solid $border;
    border-radius: ${radius_lg}px;
}
QLabel#noteText {
    color: $text_secondary;
    font-size: ${body_sm}px;
}
QLabel#newBadge {
    background-color: $success_light;
    color: $success;
    border-radius: ${chip_radius}px;
    padding: ${space_xs}px ${space_md}px;
    font-size: ${caption}px;
    font-weight: 600;
}
QLabel#sourcePath {
    color: $text_secondary;
    font-family: $font_mono;
    font-size: ${caption}px;
}

/* ---------- Property assistant ---------- */
QFrame#propertyAssistant {
    border-radius: ${radius_lg}px;
}
QFrame#propertyAssistant[assistantState="locked"] {
    background-color: $surface_subtle;
    border: 1px dashed $border_strong;
}
QFrame#propertyAssistant[assistantState="available"] {
    background-color: $surface;
    border: 1px solid $accent_ring;
}
QLabel#assistantIconBox {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: ${radius_md}px;
}
QPushButton#assistantToggle {
    background: transparent;
    color: $text_secondary;
    border: 1px solid transparent;
    padding: 0px;
    text-align: left;
    font-size: ${body_md}px;
    font-weight: 600;
}
QPushButton#assistantToggle:hover:enabled {
    color: $accent;
}
QPushButton#assistantToggle:focus {
    border-bottom: 1px solid $accent;
}
QPushButton#assistantToggle:disabled {
    color: $text_muted;
}
QLabel#assistantSubtitle {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QLabel#statusBadge {
    border-radius: ${badge_radius}px;
    padding: ${space_xs}px ${space_md}px;
    font-size: ${caption}px;
    font-weight: 600;
}
QLabel#statusBadge[tone="locked"] {
    background-color: $surface_sunken;
    color: $text_muted;
}
QLabel#statusBadge[tone="available"] {
    background-color: $accent_light;
    color: $accent;
}
QPushButton#chipOption {
    background-color: $surface;
    color: $text_secondary;
    border: 1px solid $border_strong;
    border-radius: ${radius_md}px;
    padding: ${space_sm}px ${space_md}px;
    font-size: ${body_sm}px;
    font-weight: 500;
}
QPushButton#chipOption:hover {
    border-color: $text_soft;
}
QPushButton#chipOption:checked {
    background-color: $accent_light;
    color: $accent;
    border: 2px solid $accent;
    font-weight: 600;
}
QFrame#divider {
    background-color: $border;
    border: none;
}

/* ---------- Prediction panel ---------- */
QFrame#resultTile {
    background-color: $sidebar;
    border-radius: ${radius_lg}px;
}
QLabel#resultEyebrow {
    color: $sidebar_text;
    font-size: ${caption}px;
    font-weight: 600;
    letter-spacing: 1px;
}
QLabel#resultValue {
    color: $sidebar_value;
    font-family: $font_mono;
    font-size: ${display}px;
    font-weight: 500;
}
QLabel#resultValue[ready="true"] {
    color: white;
}
QLabel#resultUnit {
    color: $sidebar_text;
    font-family: $font_mono;
    font-size: ${body_md}px;
}
QLabel#resultMeta {
    color: $sidebar_text;
    font-size: ${body_sm}px;
}
QLabel#resultChip {
    border-radius: ${chip_radius}px;
    padding: 3px ${space_sm}px;
    font-size: ${caption}px;
    font-weight: 500;
}
QLabel#resultChip[tone="limited"] {
    background-color: #3A2A12;
    color: #FDB022;
}
QLabel#resultChip[tone="ok"] {
    background-color: #0E2E22;
    color: #47CD89;
}
QFrame#resultDivider {
    border: none;
    border-top: 1px solid $sidebar_border;
    background: transparent;
}
QLabel#resultRowName {
    color: $sidebar_text;
    font-size: ${body_sm}px;
}
QLabel#resultRowValue {
    color: $sidebar_value;
    font-family: $font_mono;
    font-size: ${body_sm}px;
}
QLabel#sectionEyebrow {
    color: $text_muted;
    font-size: ${caption}px;
    font-weight: 600;
    letter-spacing: 1px;
}
QFrame#listRow {
    background: transparent;
    border: none;
    border-top: 1px solid $divider;
}
QLabel#checkIcon {
    border-radius: ${check_radius}px;
    font-family: $font_mono;
    font-size: ${caption}px;
    font-weight: 600;
}
QLabel#checkIcon[state="todo"] {
    background-color: $surface;
    color: $text_muted;
    border: 1px solid $border_strong;
}
QLabel#checkIcon[state="done"] {
    background-color: $success_dot;
    border: none;
}
QLabel#rowName {
    color: $text_secondary;
    font-size: ${body_sm}px;
}
QLabel#rowValue {
    color: $text;
    font-family: $font_mono;
    font-size: ${body_sm}px;
    font-weight: 500;
}
QLabel#rowValue[tone="ok"] {
    color: $success;
    font-family: $font_sans;
}
QLabel#rowValue[tone="warning"] {
    color: $warning;
    font-family: $font_sans;
}
QLabel#helperText {
    color: $text_muted;
    font-size: ${body_sm}px;
}
QLabel#predictionError {
    background-color: $error_light;
    color: $error;
    border: 1px solid $error_border;
    border-radius: ${radius_md}px;
    padding: ${space_md}px;
    font-size: ${body_sm}px;
}
QFrame#callout {
    border-radius: ${radius_lg}px;
}
QFrame#callout[tone="warning"] {
    background-color: $warning_light;
    border: 1px solid $warning_ring;
}
QFrame#callout[tone="info"] {
    background-color: $surface_subtle;
    border: 1px solid $border;
}
QLabel#calloutTitle {
    color: $text;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#calloutTitle[tone="warning"] {
    color: $warning;
}
QLabel#calloutText {
    color: $text_secondary;
    font-size: ${body_sm}px;
}

/* ---------- Calibration (automatic) ---------- */
QLabel#modePill {
    border-radius: ${badge_radius}px;
    padding: ${space_xs}px ${space_md}px;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#modePill[mode="auto"] {
    background-color: $accent_light;
    color: $accent;
}
QLabel#modePill[mode="manual"] {
    background-color: $surface_sunken;
    color: $text_muted;
}
QFrame#summaryBox {
    background-color: $accent_light;
    border: 1px solid $accent_ring;
    border-radius: ${radius_lg}px;
}
QLabel#summaryCheck {
    background-color: $accent;
    border-radius: ${check_radius}px;
}
QLabel#summaryTitle {
    color: $text;
    font-size: ${body_md}px;
    font-weight: 600;
}
QLabel#summaryText {
    color: $text_secondary;
    font-size: ${body_sm}px;
}
QPushButton#advancedToggle {
    background-color: $surface;
    border: 1px solid $border_strong;
    border-radius: ${radius_md}px;
}
QPushButton#advancedToggle:hover {
    border-color: $text_soft;
}
QPushButton#advancedToggle:focus {
    border: 2px solid $accent;
}
QPushButton#advancedToggle[open="true"] {
    background-color: $accent_light;
    border: 1px solid $accent;
}
QLabel#advancedText {
    color: $text_secondary;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#advancedText[open="true"] {
    color: $accent;
}
QLabel#evidenceTitle {
    color: $text;
    font-size: ${body_md}px;
    font-weight: 600;
}
QLabel#resultIcon {
    border-radius: ${result_radius}px;
}
QLabel#resultIcon[passed="true"] {
    background-color: $success_dot;
}
QLabel#resultIcon[passed="false"] {
    background-color: $placeholder;
}
QLabel#resultText {
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#resultText[passed="true"] {
    color: $success;
}
QLabel#resultText[passed="false"] {
    color: $text_muted;
}

/* ---------- Batch table ---------- */
QFrame#dataTable {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: ${radius_lg}px;
}
QFrame#tableHeader {
    background-color: $surface_subtle;
    border: none;
    border-bottom: 1px solid $border;
    border-top-left-radius: ${radius_lg}px;
    border-top-right-radius: ${radius_lg}px;
}
QLabel#tableHeaderText {
    color: $text_muted;
    font-size: ${caption}px;
    font-weight: 600;
}
QFrame#rowDivider {
    background-color: $divider;
    border: none;
}
QLabel#cellTitle {
    color: $text;
    font-size: ${body_sm}px;
    font-weight: 600;
}
QLabel#cellSub {
    color: $text_muted;
    font-size: ${caption}px;
}
QLabel#cellValue {
    color: $text;
    font-family: $font_mono;
    font-size: ${body_sm}px;
    font-weight: 500;
}
QLabel#cellValue[muted="true"] {
    color: $placeholder;
}
QLabel#cellValue[tone="warning"] {
    color: $warning;
    font-weight: 600;
}
QComboBox#fieldSelect {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: ${radius_md}px;
    padding: 0px ${space_sm}px;
    font-size: ${body_sm}px;
}
QComboBox#fieldSelect:hover {
    border-color: $text_soft;
}
QComboBox#fieldSelect:focus {
    border: 2px solid $accent;
}
QComboBox#fieldSelect::drop-down {
    border: none;
    width: ${space_lg}px;
}
QComboBox#fieldSelect QAbstractItemView {
    background-color: $surface;
    color: $text;
    border: 1px solid $border;
    selection-background-color: $accent_light;
    selection-color: $text;
}
QLabel#statusChip {
    border-radius: ${radius_sm}px;
    padding: 2px ${space_sm}px;
    font-size: ${caption}px;
    font-weight: 500;
}
QLabel#statusChip[tone="neutral"] {
    background-color: $surface_sunken;
    color: $text_muted;
}
QLabel#statusChip[tone="ok"] {
    background-color: $success_light;
    color: $success;
}
QLabel#statusChip[tone="warning"] {
    background-color: $warning_light;
    color: $warning;
}
QLabel#statusChip[tone="error"] {
    background-color: $error_light;
    color: $error;
}
QMenu {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: ${radius_md}px;
    padding: ${space_xs}px;
    font-size: ${body_sm}px;
}
QMenu::item {
    color: $text;
    padding: ${space_sm}px ${space_lg}px;
    border-radius: ${radius_sm}px;
}
QMenu::item:selected {
    background-color: $accent_light;
    color: $accent;
}
QMenu::item:disabled {
    color: $placeholder;
}
""")


def build_stylesheet(scale: int = DEFAULT_TEXT_SCALE) -> str:
    """Render the stylesheet for a selected accessibility scale."""
    if scale not in TEXT_SCALES:
        raise ValueError(f"Unsupported text scale: {scale}")
    tokens = {
        **COLORS,
        **{name: scaled_type(name, scale)[0] for name in TYPOGRAPHY},
        **{f"space_{name}": scaled_space(name, scale) for name in SPACING},
        **{f"radius_{name}": value for name, value in RADIUS.items()},
        # A 2 px focus border replaces 1 px: trim padding so text does not jump.
        "space_md_focus": scaled_space("md", scale) - 1,
        "badge_radius": scaled_px(11, scale),
        # Circles: radius must not exceed half the (rounded) widget side.
        "step_radius": scaled_px(28, scale) // 2,
        "check_radius": scaled_px(22, scale) // 2,
        "result_radius": scaled_px(18, scale) // 2,
        "chip_radius": scaled_px(10, scale),
        "space_sm_focus": max(scaled_space("sm", scale) - 1, 0),
        "font_sans": FONT_SANS,
        "font_mono": FONT_MONO,
    }
    return _QSS.substitute(tokens)
