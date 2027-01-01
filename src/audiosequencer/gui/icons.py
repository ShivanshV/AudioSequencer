"""The small bundled SVG icons (one stroke family, drawn in ``currentColor``), tinted per use.

They are decoded by Qt's SVG image plugin, so the QtSvg Python module is never imported (it is
left out of the build, packaging/AudioSequencer.spec).
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QIcon, QPixmap

ICON_DIR = Path(__file__).parent / "icons"
APP_ICON = Path(__file__).parent.parent / "app-icon.svg"
"""The app icon (D-072, D-084): the window icon, the Report header, and the source of the builds'
.icns and .ico (packaging/make_icons.py)."""
APP_ICON_SIZES = (16, 32, 256)
_MACOS_VIEWBOX = 'viewBox="-7.77 -7.77 79.54 79.54"'
"""macOS icon grid: the 64-unit rounded square drawn 824 px wide on a 1024 px canvas, as the
other apps in the Dock are."""
NAMES = ("check", "chevron", "new-mix", "refused", "show-file", "warning")


@lru_cache(maxsize=64)
def _svg(name: str) -> str:
    return (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")


@lru_cache(maxsize=128)
def pixmap(name: str, colour: str, size: int, ratio: float = 1.0) -> QPixmap:
    """Icon ``name`` stroked in ``colour`` (#RRGGBB), ``size`` logical pixels square, drawn sharp
    for a screen of device pixel ratio ``ratio``."""
    device = max(1, round(size * ratio))
    svg = _svg(name).replace("currentColor", colour).replace(
        'width="16" height="16"', f'width="{device}" height="{device}"', 1)
    image = QPixmap()
    image.loadFromData(svg.encode("utf-8"), "SVG")
    image.setDevicePixelRatio(ratio)
    return image


def app_icon_svg(size: int, *, macos: bool = False) -> str:
    """The app icon as SVG ``size`` pixels square; ``macos`` adds the Dock's margin."""
    svg = APP_ICON.read_text(encoding="utf-8").replace(
        'width="64" height="64"', f'width="{size}" height="{size}"', 1)
    return svg.replace('viewBox="0 0 64 64"', _MACOS_VIEWBOX, 1) if macos else svg


def app_icon_pixmap(size: int, *, macos: bool = False) -> QPixmap:
    image = QPixmap()
    image.loadFromData(app_icon_svg(size, macos=macos).encode("utf-8"), "SVG")
    return image


def app_icon() -> QIcon:
    """The window icon (taskbar on Windows, Dock while running on macOS, with the macOS margin
    so it matches the bundle's .icns)."""
    macos = sys.platform == "darwin"
    icon = QIcon()
    for size in APP_ICON_SIZES:
        icon.addPixmap(app_icon_pixmap(size, macos=macos))
    return icon
