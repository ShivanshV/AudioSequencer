"""Cue placer: format-free Cues + Audio Cue spans + a hand-built Music Map in, one outcome per Cue out."""
import pytest

from audiosequencer.engine import (
    AmbiguousRegion, Cue, CueOutcome, EditPoint, Gap, MatchedSegment, MusicMap, Outcome, OverlapWarning, Span, overlap_warnings,
    place_cues)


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


# --- Edge rules (D-035, D-005/D-047, D-039) ---

AUDIO_AT_10S = (Span(10_000.0, 610_000.0),)


def test_cue_before_the_first_audio_cue_keeps_its_offset_from_the_new_audio_cue_start():
    # Audio Cue at Show 10 s; the new one starts there too, so a Cue at Show 4 s stays at 4 s.
    outcome = place_one(Cue("pre", 4_000.0, 3_000.0), audio=AUDIO_AT_10S)
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.MOVED, 4_000.0, 3_000.0)


def test_cue_after_the_old_mix_end_keeps_its_offset_from_the_new_mix_end_when_the_ending_survives():
    # Old Mix ends at 600 s; its last 440 s are the New Mix's ending (new end 560 s).
    outcome = place_one(Cue("post", 605_000.0, 2_000.0))
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.MOVED, 565_000.0, 2_000.0)


@pytest.mark.parametrize("mmap, new_start", [
    # The old ending (old 500-600 s) was removed: the New Mix ends at 500 s.
    (music_map(seg(0, 500_000, 0, 500_000)), 505_000.0),
    # The old ending is kept, but new music follows it: the New Mix ends at 630 s.
    (music_map(seg(0, 600_000, 0, 600_000), gaps=((600_000, 630_000),), edit_points=(600_000,)), 635_000.0),
])
def test_cue_after_the_old_mix_end_is_flagged_from_the_new_mix_end_when_the_ending_does_not_survive(
        mmap, new_start):
    outcome = place_one(Cue("post", 605_000.0, 2_000.0), mmap=mmap)
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.FLAGGED, new_start, 2_000.0)
    assert "ending" in outcome.reason.lower()


# Two stitched Audio Cues: song 1 at Show 0-100 s, 10 s of silence, song 2 at Show 110-300 s.
TWO_SONGS = (Span(0.0, 100_000.0), Span(110_000.0, 300_000.0))


@pytest.mark.parametrize("mmap, new_start", [
    # Old 40-60 s and the silence were removed: song 1 now ends at new 80 s.
    (music_map(seg(0, 40_000, 0, 40_000), seg(60_000, 100_000, 40_000, 80_000),
               seg(110_000, 300_000, 80_000, 270_000), edit_points=(40_000, 80_000)), 84_000.0),
    # Nothing changed, and the silence itself was matched: still Flagged.
    (music_map(seg(0, 300_000, 0, 300_000)), 104_000.0),
])
def test_cue_in_the_silence_between_stitched_audio_cues_is_flagged_from_the_preceding_song_end(
        mmap, new_start):
    outcome = place_one(Cue("between", 104_000.0, 1_000.0), audio=TWO_SONGS, mmap=mmap)
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.FLAGGED, new_start, 1_000.0)
    assert "between" in outcome.reason.lower()


def test_moved_cue_in_a_slowed_down_section_has_start_and_duration_scaled_to_cover_the_same_music():
    # Old 200-257 s now plays at 0.95x, filling new 200-260 s (D-005, D-047).
    mmap = music_map(seg(0, 200_000, 0, 200_000), seg(200_000, 257_000, 200_000, 260_000),
                     edit_points=(200_000,))
    outcome = place_one(Cue("slow", 219_000.0, 9_500.0), mmap=mmap)
    assert outcome.outcome is Outcome.MOVED
    assert outcome.start_ms == pytest.approx(220_000.0, abs=1e-6)  # 19 s of old music -> 20 s
    assert outcome.duration_ms == pytest.approx(10_000.0, abs=1e-6)  # 9.5 s of old music -> 10 s


# Audio Cue at Show 10 s; the first 8 s of the Old Mix (its intro) were removed.
INTRO_CUT = music_map(seg(8_000, 600_000, 0, 592_000))


def test_moved_cues_that_end_up_overlapping_are_left_as_placed_and_warned_about_by_name():
    cues = [Cue("pre", 5_000.0, 10_000.0),    # before the music: stays at Show 5-15 s
            Cue("early", 6_000.0, 2_000.0),   # already overlapped "pre": no new warning
            Cue("music", 20_000.0, 5_000.0),  # old 10 s, now new 2 s: Show 12-17 s, into "pre"
            Cue("later", 40_000.0, 5_000.0)]  # Show 32-37 s: clear of everything
    outcomes = place_cues(cues, AUDIO_AT_10S, INTRO_CUT)
    assert [(o.outcome, o.start_ms, o.duration_ms) for o in outcomes] == [
        (Outcome.MOVED, 5_000.0, 10_000.0), (Outcome.MOVED, 6_000.0, 2_000.0),
        (Outcome.MOVED, 12_000.0, 5_000.0), (Outcome.MOVED, 32_000.0, 5_000.0)]
    assert overlap_warnings(cues, outcomes) == (OverlapWarning(("pre", "music")),)


# --- Repeats (D-036, spike 1 lesson 4) ---

# Old 60-100 s (a chorus) is played twice: new 0-100 s, then again at new 100-140 s, then old 100 s-end.
CHORUS_TWICE = music_map(seg(0, 100_000, 0, 100_000), seg(60_000, 100_000, 100_000, 140_000),
                         seg(100_000, 600_000, 140_000, 640_000), edit_points=(100_000, 140_000))


def test_cue_on_music_used_twice_is_moved_to_the_first_occurrence_with_the_second_as_extra():
    outcome = place_one(Cue("chorus", 70_000.0, 5_000.0), mmap=CHORUS_TWICE)
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.MOVED, 70_000.0, 5_000.0)
    assert outcome.extra_occurrences == (Span(110_000.0, 115_000.0),)


def test_extra_occurrences_are_in_show_time():
    outcome = place_one(Cue("chorus", 80_000.0, 5_000.0), audio=(Span(10_000.0, 610_000.0),),
                        mmap=CHORUS_TWICE)
    assert (outcome.start_ms, outcome.extra_occurrences) == (80_000.0, (Span(120_000.0, 125_000.0),))


def test_cue_on_music_used_once_has_no_extra_occurrences():
    assert place_one(Cue("verse", 30_000.0, 5_000.0), mmap=CHORUS_TWICE).extra_occurrences == ()


def test_cue_near_an_edit_at_only_its_extra_occurrence_is_flagged():
    # Old 60.05 s is clear of edits at new 60.05 s, but its second occurrence starts at new 100.05 s.
    outcome = place_one(Cue("n", 60_050.0, 2_000.0), mmap=CHORUS_TWICE)
    assert (outcome.outcome, outcome.start_ms) == (Outcome.FLAGGED, 60_050.0)
    assert outcome.extra_occurrences == (Span(100_050.0, 102_050.0),)
    assert "near an edit" in outcome.reason.lower()


# Old 150-200 s and old 200-250 s are identical; the New Mix kept one copy (new 0-200 s <- old 0-200 s,
# new 200 s- <- old 250 s-), but which one is unknowable from the audio (deleted repeat, spike 1).
DELETED_REPEAT = MusicMap(
    (seg(0, 200_000, 0, 200_000), seg(250_000, 600_000, 200_000, 550_000)), (), (EditPoint(200_000),),
    (AmbiguousRegion(Span(150_000, 200_000), same_as=Span(200_000, 250_000)),
     AmbiguousRegion(Span(200_000, 250_000), same_as=Span(150_000, 200_000))), 0.9)


def test_cue_on_an_ambiguous_repeat_is_flagged_at_its_mapped_time_with_a_reason():
    outcome = place_one(Cue("r", 170_000.0, 5_000.0), mmap=DELETED_REPEAT)
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.FLAGGED, 170_000.0, 5_000.0)
    assert "repeat" in outcome.reason.lower()


def test_cue_on_the_unplaced_copy_of_an_ambiguous_repeat_is_flagged_where_the_other_copy_is():
    # Old 220 s is not mapped, but it is identical to old 170 s, which is at new 170 s.
    outcome = place_one(Cue("r2", 220_000.0, 5_000.0), mmap=DELETED_REPEAT)
    assert (outcome.outcome, outcome.start_ms, outcome.duration_ms) == (Outcome.FLAGGED, 170_000.0, 5_000.0)
    assert "repeat" in outcome.reason.lower()


def test_cue_partly_on_an_ambiguous_repeat_is_flagged():
    outcome = place_one(Cue("edge", 145_000.0, 10_000.0), mmap=DELETED_REPEAT)
    assert (outcome.outcome, outcome.start_ms) == (Outcome.FLAGGED, 145_000.0)
    assert "repeat" in outcome.reason.lower()


def test_cue_clear_of_an_ambiguous_repeat_is_moved():
    assert place_one(Cue("clear", 100_000.0, 5_000.0), mmap=DELETED_REPEAT).outcome is Outcome.MOVED


def test_a_moved_cues_extra_occurrence_that_lands_on_another_cue_is_warned_about():
    # "chorus" is written again at its music's second occurrence, Show 100-105 s (D-036),
    # on top of "solo", which stays at 101-103 s: they did not overlap before.
    cues = [Cue("chorus", 60_000.0, 5_000.0), Cue("solo", 101_000.0, 2_000.0)]
    outcomes = [CueOutcome("chorus", Outcome.MOVED, 60_000.0, 5_000.0,
                           extra_occurrences=(Span(100_000.0, 105_000.0),)),
                CueOutcome("solo", Outcome.MOVED, 101_000.0, 2_000.0)]
    assert overlap_warnings(cues, outcomes) == (OverlapWarning(("chorus", "solo")),)
