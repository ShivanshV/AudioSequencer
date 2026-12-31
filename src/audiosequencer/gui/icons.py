"""The small bundled SVG icons (one stroke family, drawn in ``currentColor``), tinted per use.

They are decoded by Qt's SVG image plugin, so the QtSvg Python module is never imported (it is
left out of the build, packaging/AudioSequencer.spec).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QPixmap

ICON_DIR = Path(__file__).parent / "icons"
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
