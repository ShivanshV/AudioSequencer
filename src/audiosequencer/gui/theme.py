"""One app-wide Qt stylesheet built from the design tokens for the system colour scheme (D-084),
rebuilt when the system switches between light and dark (SPEC M5 "Styling", story 10).

System fonts only: the stylesheet sets sizes and weights, never a font family.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

import audiosequencer.tokens as tokens

TYPE = tokens.TYPE_PX
R = tokens.RADIUS_PX


def rgba(colour: str, alpha: float) -> str:
    c = QColor(colour)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {round(alpha * 255)})"


def stylesheet(p: tokens.Palette) -> str:
    """The whole app's look in one appearance. Drop zone grounds and borders are painted by the
    drop zone itself (they animate); everything else is here."""
    return f"""
QMainWindow, QDialog {{ background: {p.floor}; }}
QWidget {{ color: {p.text}; font-size: {TYPE["body"]}px; }}
QScrollArea, QWidget#column {{ background: transparent; border: none; }}
QToolTip {{ background: {p.raised}; color: {p.text}; border: 1px solid {p.line}; padding: 4px 6px; }}

QLabel#lead {{ font-size: {TYPE["title"]}px; font-weight: 600; }}
QLabel#fieldLabel {{ font-size: {TYPE["small"]}px; font-weight: 600; color: {p.muted}; }}
QLabel#why, QLabel#pickerNote {{ font-size: {TYPE["small"]}px; color: {p.muted}; }}

QLabel[role="zoneTitle"] {{ font-size: 15px; font-weight: 600; }}
QLabel[role="zoneSub"] {{ font-size: {TYPE["small"]}px; color: {p.muted}; }}
QLabel[role="zoneHint"] {{ font-size: {TYPE["small"]}px; color: {p.muted}; }}
QLabel[role="zoneStatus"] {{ font-size: {TYPE["body"]}px; font-weight: 600; }}
QFrame#dropZone[state="valid"] QLabel[role="zoneStatus"] {{ color: {p.accent_text}; }}
QFrame#dropZone[state="invalid"] QLabel[role="zoneStatus"],
QFrame#dropZone[state="refused"] QLabel[role="zoneStatus"] {{ color: {p.error}; }}

QComboBox#picker {{
    min-height: 34px; padding: 0 36px 0 12px; font-size: {TYPE["card"]}px;
    background: {p.raised}; color: {p.text}; border: 1px solid {p.line}; border-radius: {R}px;
}}
QComboBox#picker:hover {{ border-color: {p.muted}; }}
QComboBox#picker:focus {{ border-color: {p.accent_line}; }}
QComboBox#picker:disabled {{ background: transparent; color: {p.muted}; }}
QComboBox#picker::drop-down {{ border: none; width: 32px; }}
QComboBox#picker::down-arrow {{ image: none; width: 0; height: 0; }}
QComboBox#picker QAbstractItemView {{
    background: {p.raised}; color: {p.text}; border: 1px solid {p.line}; outline: 0; padding: 4px;
    selection-background-color: {p.accent_tint}; selection-color: {p.text};
}}

QPushButton {{
    font-size: {TYPE["body"]}px; font-weight: 600; padding: 7px 16px; border-radius: {R}px;
    background: {p.raised}; color: {p.text}; border: 1px solid {p.line};
}}
QPushButton:hover {{ border-color: {p.muted}; }}
QPushButton:pressed {{ background: {p.surface}; }}
QPushButton:focus {{ border-color: {p.accent_line}; }}
QPushButton[primary="true"] {{ background: {p.accent}; color: {p.on_accent}; border-color: {rgba(p.accent_line, 0.7)}; }}
QPushButton[primary="true"]:hover {{ border-color: {p.accent_line}; }}
QPushButton:disabled, QPushButton[primary="true"]:disabled {{ background: transparent; color: {p.muted}; border-color: {p.line}; }}
QPushButton#repairAnother {{
    background: transparent; border: none; padding: 7px 0; font-weight: 400; color: {p.muted};
    text-decoration: underline;
}}
QPushButton#repairAnother:hover, QPushButton#repairAnother:focus {{ color: {p.text}; }}

QLabel#stageName {{ font-weight: 600; }}
QLabel#stageCount {{ font-size: {TYPE["small"]}px; color: {p.muted}; }}

QFrame#problem {{ background: {p.error_bg}; border: none; border-radius: {R}px; }}
QLabel#problemTitle {{ font-weight: 600; color: {p.error}; }}
QLabel#problemMessage {{ color: {p.text}; }}

QLabel#showName {{ font-size: {TYPE["show"]}px; font-weight: 700; }}
QLabel#savedLine {{ color: {p.muted}; }}
QLabel[role="count"] {{ font-size: {TYPE["count"]}px; font-weight: 700; }}
QLabel#countMoved {{ color: {p.moved}; }}
QLabel#countCut {{ color: {p.cut}; }}
QLabel#countFlagged {{ color: {p.flagged}; }}
QLabel[role="countLabel"] {{ font-weight: 600; color: {p.muted}; }}
QLabel#safe {{ font-size: {TYPE["small"]}px; color: {p.muted}; }}

QScrollArea#warnings {{ background: {p.warning_bg}; border: none; border-radius: {R}px; }}
QScrollArea#warnings:focus {{ border: 1px solid {p.accent_line}; }}
QWidget#warningsBody {{ background: transparent; }}
QLabel[role="warningText"] {{ color: {p.text}; }}
QLabel[role="warningText"][lowMatch="true"] {{ font-weight: 600; }}
QFrame[role="warningRule"] {{ background: {rgba(p.warning, 0.25)}; border: none; }}
QScrollArea#warnings QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 2px 4px 0; }}
QScrollArea#warnings QScrollBar::handle:vertical {{ background: {rgba(p.warning, 0.35)}; border-radius: 3px; min-height: 24px; }}
QScrollArea#warnings QScrollBar::add-line:vertical, QScrollArea#warnings QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollArea#warnings QScrollBar::add-page:vertical, QScrollArea#warnings QScrollBar::sub-page:vertical {{ background: none; }}
"""


def scheme_for(hint: Qt.ColorScheme, palette: QPalette) -> tokens.Scheme:
    """The system's colour scheme; where the platform does not say, read it off the palette."""
    if hint == Qt.ColorScheme.Dark:
        return "dark"
    if hint == Qt.ColorScheme.Light:
        return "light"
    return "dark" if palette.color(QPalette.ColorRole.Window).lightness() < 128 else "light"


class Theme(QObject):
    """Keeps the app's stylesheet in step with the system colour scheme."""

    changed = Signal(str)

    def __init__(self, app: QApplication):
        super().__init__(app)
        self._app = app
        self._scheme: tokens.Scheme | None = None
        app.styleHints().colorSchemeChanged.connect(self._system_switched)

    @property
    def scheme(self) -> tokens.Scheme:
        return self._scheme or "light"

    @property
    def palette(self) -> tokens.Palette:
        return tokens.palette(self.scheme)

    def refresh(self, hint: Qt.ColorScheme | None = None) -> None:
        """Rebuild the stylesheet if the scheme differs from the one applied."""
        if hint is None:
            hint = self._app.styleHints().colorScheme()
        scheme = scheme_for(hint, self._app.palette())
        if scheme != self._scheme:
            self._scheme = scheme
            self._app.setStyleSheet(stylesheet(tokens.palette(scheme)))
            self.changed.emit(scheme)

    @Slot(Qt.ColorScheme)
    def _system_switched(self, hint: Qt.ColorScheme) -> None:
        self.refresh(hint)


_theme: Theme | None = None


def install(app: QApplication) -> Theme:
    """The app's one Theme, created on first use and brought up to date on every call."""
    global _theme
    if _theme is None or _theme.parent() is not app:
        _theme = Theme(app)
    _theme.refresh()
    return _theme


def current_palette() -> tokens.Palette:
    """The token colours in use now, for what paints itself (the drop zones)."""
    return _theme.palette if _theme is not None else tokens.LIGHT
