"""Repeats through the Engine seam: audio pair and format-free Cues in, Music Map and outcomes out.

Music used twice in the New Mix gets its Cues at every occurrence (D-036). Music that is identical
in two places of the Old Mix is an ambiguous repeat; Cues on it are Flagged (spike 1 lesson 4).
"""
from __future__ import annotations

import numpy as np
import pytest
from synth import music
from test_music_map import RATE, TOLERANCE_MS, audio, splice, source  # noqa: F401  (fixture)

from audiosequencer.engine import Cue, Outcome, Span, build_music_map, place_cues


def cues_every(start_s: float, end_s: float, step_s: float = 2.0, dur_s: float = 1.0) -> list[Cue]:
    return [Cue(f"c{t:.1f}", t * 1000.0, dur_s * 1000.0) for t in np.arange(start_s, end_s, step_s)]


def test_repeated_chorus_gets_its_cues_at_both_occurrences(source):
    # Old 60-100 s is played twice: new 60-100 s and again at new 100-140 s.
    new, _ = splice(source, [(0, 100), (60, 100), (100, None)])
    music_map = build_music_map(audio(source), audio(new))
    old_ms = len(source) * 1000.0 / RATE
    cues = cues_every(61.0, 98.0)
    outcomes = place_cues(cues, (Span(0.0, old_ms),), music_map)
    for cue, o in zip(cues, outcomes):
        assert o.outcome is Outcome.MOVED, (cue, o)
        assert o.start_ms == pytest.approx(cue.start_ms, abs=TOLERANCE_MS)
        [extra] = o.extra_occurrences
        assert extra.start_ms == pytest.approx(cue.start_ms + 40_000, abs=TOLERANCE_MS)
        assert extra.duration_ms == pytest.approx(cue.duration_ms, abs=TOLERANCE_MS)


# Old Mix with a built-in 30 s repeat: source 0-100 s, source 70-100 s again, source 100 s-end, so
# old 70-100 s == old 100-130 s. The New Mix is source 0 s-end. Key A: the second copy was deleted
# (new = old 0-100 s + old 130 s-end). Key B: the first copy was deleted (new = old 0-70 s +
# old 100 s-end). Same audio, opposite truth.
REPEAT_S, FIRST_S = 30.0, 70.0
KEYS = {
    "second copy deleted": [(0.0, 100.0, 0.0), (100.0, None, 130.0)],
    "first copy deleted": [(0.0, 70.0, 0.0), (70.0, None, 100.0)],
}


@pytest.fixture(scope="module")
def deleted_repeat(source):
    old = np.concatenate([source[:int(100 * RATE)], source[int(FIRST_S * RATE):int(100 * RATE)],
                          source[int(100 * RATE):]])
    old_ms = len(old) * 1000.0 / RATE
    music_map = build_music_map(audio(old), audio(source))
    cues = cues_every(0.5, old_ms / 1000 - 2, step_s=1.3, dur_s=1.0)
    return old_ms, music_map, cues, place_cues(cues, (Span(0.0, old_ms),), music_map)


def truth(key, old_ms_start, old_ms_end):
    """New time of an old Cue under ``key``, or None if its music is gone (or it crosses an edit)."""
    for new0, new1, old0 in KEYS[key]:
        a, b = old0 * 1000, (old0 + (new1 - new0)) * 1000 if new1 is not None else float("inf")
        if a <= old_ms_start < b:
            return None if old_ms_end > b + 50 else new0 * 1000 + old_ms_start - a
    return None


@pytest.mark.parametrize("key", KEYS)
def test_deleted_repeat_cues_are_correct_or_flagged_under_either_answer(deleted_repeat, key):
    _, _, cues, outcomes = deleted_repeat
    wrong = []
    for cue, o in zip(cues, outcomes):
        if o.outcome is Outcome.FLAGGED:
            continue
        want = truth(key, cue.start_ms, cue.start_ms + cue.duration_ms)
        if o.outcome is Outcome.CUT:
            ok = want is None
        else:
            ok = want is not None and abs(o.start_ms - want) <= TOLERANCE_MS and not o.extra_occurrences
        if not ok:
            wrong.append((cue.id, o.outcome, o.start_ms, want))
    assert not wrong, wrong


def test_cues_on_an_ambiguous_repeat_are_flagged_with_a_reason(deleted_repeat):
    _, music_map, cues, outcomes = deleted_repeat
    assert music_map.ambiguous
    on_repeat = [(c, o) for c, o in zip(cues, outcomes)
                 if FIRST_S * 1000 <= c.start_ms and c.start_ms + c.duration_ms <= (FIRST_S + 2 * REPEAT_S) * 1000]
    assert on_repeat
    for cue, o in on_repeat:
        assert o.outcome is Outcome.FLAGGED, (cue, o)
        assert "repeat" in o.reason.lower()


def test_cues_clear_of_the_repeat_are_mostly_not_flagged(deleted_repeat):
    """Criterion 7: no more than 10% of clear Cues Flagged."""
    _, _, cues, outcomes = deleted_repeat
    lo, hi = (FIRST_S - 1) * 1000, (FIRST_S + 2 * REPEAT_S + 1) * 1000
    clear = [o for c, o in zip(cues, outcomes) if c.start_ms + c.duration_ms < lo or c.start_ms > hi]
    assert sum(o.outcome is Outcome.FLAGGED for o in clear) <= 0.1 * len(clear)
