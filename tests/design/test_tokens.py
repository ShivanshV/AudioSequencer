"""The design tokens: the chosen "Stage tape" values (D-084), shared by the Report and the app (SPEC story 53)."""
import re
from dataclasses import fields

from audiosequencer import tokens

HEX = re.compile(r"#[0-9A-F]{6}")


def test_light_and_dark_define_every_colour_as_hex():
    for scheme in ("light", "dark"):
        p = tokens.palette(scheme)
        for f in fields(p):
            value = getattr(p, f.name)
            for colour in (value if isinstance(value, tuple) else (value,)):
                assert HEX.fullmatch(colour), (scheme, f.name, colour)


def test_values_are_the_accepted_ones():
    assert tokens.LIGHT.floor == "#E9E8E4" and tokens.DARK.floor == "#17181A"
    assert tokens.LIGHT.accent == tokens.DARK.accent == "#C7E36B"
    assert tokens.LIGHT.flagged == "#965800" and tokens.DARK.flagged == "#F2A93B"


def test_tape_palette_has_six_colours_and_never_reuses_a_meaning_colour():
    """D-080: segment bands never borrow the accent, outcome, warning or error colours."""
    for p in (tokens.LIGHT, tokens.DARK):
        meaning = {p.accent, p.accent_line, p.moved, p.cut, p.flagged, p.flagged_mark, p.warning, p.error}
        assert len(p.tape) == len(set(p.tape)) == 6
        assert not meaning & set(p.tape)


def test_unknown_scheme_is_refused():
    try:
        tokens.palette("sepia")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_sizes():
    assert tokens.RADIUS_PX == 4 and tokens.WINDOW_RADIUS_PX == 10
    assert tokens.SPACING_PX == (4, 8, 12, 16, 24, 32, 48)
    assert tokens.TYPE_PX["count"] == 56 and tokens.TYPE_PX["body"] == 13
