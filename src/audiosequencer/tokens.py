"""Design tokens: the "Stage tape" look (D-084) as plain data, in light and dark.

Defined once and read by both the Report (Repair) and the app window (GUI), so the two never drift
apart (SPEC story 53). Imports nothing from the package, Qt or any format (tests/test_import_boundaries.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Scheme = Literal["light", "dark"]


@dataclass(frozen=True)
class Palette:
    """Every colour of one appearance, as #RRGGBB."""

    floor: str          # the window and page ground (matte stage floor)
    surface: str        # cards, filled drop zones, panels
    raised: str         # fields and secondary buttons
    text: str
    muted: str          # secondary text, labels, ticks
    line: str           # hairline rules and borders
    accent: str         # glow-tape lime: only on what can be pressed or dropped onto
    accent_line: str    # accent borders and focus rings
    accent_text: str    # accent-coloured text, e.g. "Drop to use"
    accent_tint: str    # a valid drop target's background
    on_accent: str      # text on the accent fill
    moved: str          # outcome: Moved
    cut: str            # outcome: Cut
    flagged: str        # outcome: Flagged (caution, not an error), as text
    flagged_mark: str   # Flagged markers and highlighted card borders
    flagged_tint: str   # a highlighted "To check" card's background
    warning: str        # warning notice icon and rules
    warning_bg: str
    error: str          # refused input, e.g. the wrong file dragged onto a drop zone
    error_bg: str
    strip: str          # timeline: New Mix strip ground
    removed: str        # timeline: Old Mix music that is not in the New Mix
    hatch: str          # timeline: Gap hatching
    on_tape: str        # segment number on a tape mark
    tape: tuple[str, ...]  # segment bands, cycled; never a meaning colour (D-080)


LIGHT = Palette(
    floor="#E9E8E4", surface="#F4F3EF", raised="#FFFFFF", text="#1A1B1D", muted="#55585D", line="#D0CEC7",
    accent="#C7E36B", accent_line="#7E9B26", accent_text="#3F5710", accent_tint="#DDEDA6", on_accent="#1A1B1D",
    moved="#2A7350", cut="#686B70", flagged="#965800", flagged_mark="#E0920F", flagged_tint="#F6E3C0",
    warning="#7A5C00", warning_bg="#F1E5BF", error="#A3392A", error_bg="#F2D9D2",
    strip="#DCDAD4", removed="#C8C6BF", hatch="#B3B0A8", on_tape="#FFFFFF",
    tape=("#3D7FD0", "#8166CF", "#C0549F", "#2A97A6", "#62799F", "#93709F"),
)

DARK = Palette(
    floor="#17181A", surface="#1F2023", raised="#292A2E", text="#ECEAE4", muted="#A0A1A5", line="#36383C",
    accent="#C7E36B", accent_line="#C7E36B", accent_text="#C7E36B", accent_tint="#2D3418", on_accent="#17181A",
    moved="#62C08F", cut="#909297", flagged="#F2A93B", flagged_mark="#F2A93B", flagged_tint="#3A2C16",
    warning="#E9C46A", warning_bg="#332B19", error="#EE8573", error_bg="#3A211D",
    strip="#2B2C30", removed="#3A3B40", hatch="#4E5056", on_tape="#111214",
    tape=("#5B9BEA", "#9C83E8", "#D874C1", "#3DBAC6", "#8299CC", "#B48EBC"),
)

BAND_OPACITY = 0.30         # timeline bands are 30% tints of their tape colour
RADIUS_PX = 4               # cards, buttons, fields, notices; tape marks are square
WINDOW_RADIUS_PX = 10
SPACING_PX = (4, 8, 12, 16, 24, 32, 48)
TYPE_PX = {"caption": 11, "small": 12, "body": 13, "card": 14, "lead": 16, "title": 20, "show": 26, "count": 56}


def palette(scheme: Scheme) -> Palette:
    """The colours for the reader's or the system's appearance."""
    if scheme == "light":
        return LIGHT
    if scheme == "dark":
        return DARK
    raise ValueError(f"Unknown colour scheme: {scheme!r}")
