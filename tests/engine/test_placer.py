"""Cue placer: format-free Cues + Audio Cue spans + a hand-built Music Map in, one outcome per Cue out."""
import pytest

from audiosequencer.engine import (
    Cue, EditPoint, Gap, MatchedSegment, MusicMap, Outcome, Span, place_cues)


def seg(old0, old1, new0, new1, confidence=1.0):
    return MatchedSegment(Span(old0, old1), Span(new0, new1), (old1 - old0) / (new1 - new0),
                          confidence)


def music_map(*segments, gaps=(), edit_points=()):
    return MusicMap(tuple(segments), tuple(Gap(Span(*g)) for g in gaps),
                    tuple(EditPoint(t) for t in edit_points), (), 1.0)


AUDIO_AT_ZERO = (Span(0.0, 600_000.0),)

# "cut" case: old 0-120 s kept, old 120-160 s removed, old 160 s-end kept. Edit Point at new 120 s.
CUT_MAP = music_map(seg(0, 120_000, 0, 120_000), seg(160_000, 600_000, 120_000, 560_000),
                    edit_points=(120_000,))


def place_one(cue, audio=AUDIO_AT_ZERO, mmap=CUT_MAP):
    [outcome] = place_cues((cue,), audio, mmap)
    return outcome


def test_cue_in_found_music_is_moved_to_its_mapped_time_exactly():
    outcome = place_one(Cue("a", 200_000.0, 5_000.0))
    assert outcome.cue_id == "a"
    assert outcome.outcome is Outcome.MOVED
    assert outcome.start_ms == 160_000.0
    assert outcome.duration_ms == 5_000.0


def test_moved_cue_keeps_show_time_offset_of_the_audio_cue():
    # Audio Cue starts at Show time 10 s, so the new Audio Cue starts there too (D-030).
    outcome = place_one(Cue("a", 210_000.0, 5_000.0), audio=(Span(10_000.0, 610_000.0),))
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.MOVED, 170_000.0, 5_000.0)


def test_cue_whose_music_was_removed_is_cut_with_a_reason():
    outcome = place_one(Cue("gone", 130_000.0, 10_000.0))
    assert outcome.outcome is Outcome.CUT
    assert outcome.start_ms is None and outcome.duration_ms is None
    assert outcome.reason


def test_cue_running_past_the_end_of_its_music_is_flagged_and_trimmed_at_the_edit_point():
    # Old 110-130 s: the last 10 s were removed, so the Cue would run into unrelated music.
    outcome = place_one(Cue("x", 110_000.0, 20_000.0))
    assert outcome.outcome is Outcome.FLAGGED
    assert (outcome.start_ms, outcome.duration_ms) == (110_000.0, 10_000.0)
    assert "edit" in outcome.reason.lower()


def test_cue_starting_in_removed_music_and_running_into_found_music_is_flagged_and_trimmed():
    # Old 150-170 s: the first 10 s were removed; the rest is found at new 120-130 s.
    outcome = place_one(Cue("y", 150_000.0, 20_000.0))
    assert outcome.outcome is Outcome.FLAGGED
    assert (outcome.start_ms, outcome.duration_ms) == (120_000.0, 10_000.0)
    assert "edit" in outcome.reason.lower()


@pytest.mark.parametrize("start_ms, duration_ms", [
    (119_950.0, 30.0),    # ends 20 ms before the edit (new 120 s)
    (160_050.0, 2_000.0),  # starts 50 ms after it
])
def test_cue_near_an_edit_point_is_flagged_with_a_reason(start_ms, duration_ms):
    outcome = place_one(Cue("n", start_ms, duration_ms))
    assert outcome.outcome is Outcome.FLAGGED
    assert "near an edit" in outcome.reason.lower()


def test_cue_well_clear_of_an_edit_point_is_moved():
    assert place_one(Cue("c", 160_500.0, 2_000.0)).outcome is Outcome.MOVED


def test_cue_on_a_low_confidence_segment_is_flagged_at_its_mapped_time():
    mmap = music_map(seg(0, 120_000, 0, 120_000), seg(160_000, 600_000, 120_000, 560_000, 0.4),
                     edit_points=(120_000,))
    outcome = place_one(Cue("w", 200_000.0, 5_000.0), mmap=mmap)
    assert outcome.outcome is Outcome.FLAGGED
    assert (outcome.start_ms, outcome.duration_ms) == (160_000.0, 5_000.0)
    assert "confidence" in outcome.reason.lower()


def test_flagged_cue_gives_every_reason_that_applies():
    mmap = music_map(seg(0, 120_000, 0, 120_000, 0.4), seg(160_000, 600_000, 120_000, 560_000),
                     edit_points=(120_000,))
    reason = place_one(Cue("x", 110_000.0, 20_000.0), mmap=mmap).reason.lower()
    assert "edit" in reason and "confidence" in reason


def test_moved_cue_in_a_sped_up_section_lands_at_the_mapped_time_exactly():
    # Old 200-260 s plays 5% faster: new 200 s + 60/1.05 s. Placer adds no error.
    mmap = music_map(seg(0, 200_000, 0, 200_000), seg(200_000, 260_000, 200_000, 200_000 + 60_000 / 1.05),
                     edit_points=(200_000,))
    outcome = place_one(Cue("s", 221_000.0, 10_500.0), mmap=mmap)
    assert outcome.outcome is Outcome.MOVED
    assert outcome.start_ms == pytest.approx(220_000.0, abs=1e-6)
    assert outcome.duration_ms == pytest.approx(10_000.0, abs=1e-6)


def test_every_cue_gets_exactly_one_outcome_in_input_order():
    cues = [Cue("moved", 50_000.0, 1_000.0), Cue("cut", 140_000.0, 1_000.0),
            Cue("flagged", 119_000.0, 5_000.0), Cue("moved-too", 300_000.0, 0.0)]
    outcomes = place_cues(cues, AUDIO_AT_ZERO, CUT_MAP)
    assert [o.cue_id for o in outcomes] == ["moved", "cut", "flagged", "moved-too"]
    assert [o.outcome for o in outcomes] == [Outcome.MOVED, Outcome.CUT, Outcome.FLAGGED, Outcome.MOVED]
    assert all(o.reason for o in outcomes if o.outcome is not Outcome.MOVED)
