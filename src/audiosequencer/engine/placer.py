"""Cue placer: format-free Cues, the Audio Cue spans and a Music Map in, one outcome per Cue out.

Cues arrive in Show time. The Old Mix starts where the first Audio Cue starts, and the new Audio
Cue starts at the same Show time (D-029, D-030), so Old Mix time = Show time - that origin and
Show time = New Mix time + that origin.
"""
from __future__ import annotations

from collections.abc import Sequence

from audiosequencer.engine.contracts import (
    AmbiguousRegion, Cue, CueOutcome, MatchedSegment, MusicMap, Outcome, OverlapWarning, Span)

NEAR_EDIT_MS = 100.0
"""A Cue starting or ending this close to an Edit Point (New Mix time) is Flagged (spike 1 EDGE_MARGIN)."""

LOW_CONFIDENCE = 0.6
"""Segments with confidence below this are low confidence; their Cues are Flagged (spike 1 lowconf)."""

ENDING_MATCH_MS = NEAR_EDIT_MS
"""The old ending survives if a segment ends this close to both the Old Mix end and the New Mix end."""

CUT_REASON = "Its music is not in the New Mix."
CROSSES_EDIT_REASON = "It crosses an edit in the music, so it was trimmed at the edit."
NEAR_EDIT_REASON = "It starts or ends near an edit in the music."
LOW_CONFIDENCE_REASON = "Its music was found with low confidence."
ENDING_CHANGED_REASON = ("It is after the old music ends, and the music has a different ending now, "
                         "so it was kept at the same distance from the new end.")
AMBIGUOUS_REASON = ("Its music is repeated identically in the old music, so it could belong to either "
                    "copy; check which one.")
BETWEEN_SONGS_REASON = ("It is in the silence between two songs, so it was kept at the same distance "
                        "from the end of the song before; check which song it belongs to.")


def place_cues(cues: Sequence[Cue], audio_cue_spans: Sequence[Span],
               music_map: MusicMap) -> tuple[CueOutcome, ...]:
    """One outcome per Cue, in input order."""
    return tuple(_place(cue, audio_cue_spans, music_map) for cue in cues)


def overlap_warnings(cues: Sequence[Cue], outcomes: Sequence[CueOutcome]) -> tuple[OverlapWarning, ...]:
    """Pairs of Moved Cues that overlap as placed but did not overlap before (D-039).

    A Cue is placed at its new time and again at each extra occurrence (D-036); any of those
    overlapping the other Cue's placements counts. ``outcomes`` are ``place_cues(cues, ...)``'s,
    in the same order as ``cues``.
    """
    moved = [(Span(c.start_ms, c.start_ms + c.duration_ms),
              (Span(o.start_ms, o.start_ms + o.duration_ms), *o.extra_occurrences), c.id)
             for c, o in zip(cues, outcomes) if o.outcome is Outcome.MOVED]
    return tuple(OverlapWarning((a_id, b_id))
                 for i, (a_old, a_new, a_id) in enumerate(moved)
                 for b_old, b_new, b_id in moved[i + 1:]
                 if not _overlap(a_old, b_old) and any(_overlap(a, b) for a in a_new for b in b_new))


def _overlap(a: Span, b: Span) -> bool:
    return a.start_ms < b.end_ms and b.start_ms < a.end_ms


def _place(cue: Cue, audio_cue_spans: Sequence[Span], music_map: MusicMap) -> CueOutcome:
    origin = audio_cue_spans[0].start_ms
    if cue.start_ms < origin:
        # Before the first Audio Cue: same offset from the new Audio Cue start, which is unchanged (D-035).
        return CueOutcome(cue.id, Outcome.MOVED, cue.start_ms, cue.duration_ms)
    for before, after in zip(audio_cue_spans, audio_cue_spans[1:]):
        if before.end_ms <= cue.start_ms < after.start_ms:
            # In the silence between stitched Audio Cues: always Flagged, from the preceding song's end (D-035).
            song_end = _old_point_to_new(before.end_ms - origin, music_map)
            new_start = cue.start_ms if song_end is None else origin + song_end + (cue.start_ms - before.end_ms)
            return CueOutcome(cue.id, Outcome.FLAGGED, new_start, cue.duration_ms, BETWEEN_SONGS_REASON)
    old_end = audio_cue_spans[-1].end_ms
    if cue.start_ms >= old_end:
        # After the Old Mix ends: same offset from the New Mix end (D-035).
        new_end = _new_mix_end(music_map)
        new_start = origin + new_end + (cue.start_ms - old_end)
        if _ending_survives(old_end - origin, new_end, music_map):
            return CueOutcome(cue.id, Outcome.MOVED, new_start, cue.duration_ms)
        return CueOutcome(cue.id, Outcome.FLAGGED, new_start, cue.duration_ms, ENDING_CHANGED_REASON)
    old = Span(cue.start_ms - origin, cue.start_ms - origin + cue.duration_ms)
    ambiguous = [r for r in music_map.ambiguous if _overlap(old, r.old)]
    segments = _segments_for(old, music_map.segments)
    if not segments:
        old, segments = _other_copy(old, ambiguous, music_map.segments)
        if not segments:
            return CueOutcome(cue.id, Outcome.CUT, None, None, CUT_REASON)
    placements = [_placement(old, segment, music_map) for segment in segments]
    (first, _), extras = placements[0], placements[1:]
    reasons = list(dict.fromkeys(r for _, rs in placements for r in rs))
    if ambiguous:
        reasons.append(AMBIGUOUS_REASON)
    outcome = Outcome.FLAGGED if reasons else Outcome.MOVED
    return CueOutcome(cue.id, outcome, first.start_ms + origin, first.duration_ms, " ".join(reasons),
                      tuple(Span(new.start_ms + origin, new.end_ms + origin) for new, _ in extras))


def _other_copy(old: Span, ambiguous: Sequence[AmbiguousRegion],
                segments: Sequence[MatchedSegment]) -> tuple[Span, list[MatchedSegment]]:
    """The Cue moved onto the identical copy of its music, and that copy's occurrences, if found."""
    for region in ambiguous:
        if region.same_as is not None:
            shift = region.same_as.start_ms - region.old.start_ms
            moved = Span(old.start_ms + shift, old.end_ms + shift)
            found = _segments_for(moved, segments)
            if found:
                return moved, found
    return old, []


def _placement(old: Span, segment: MatchedSegment, music_map: MusicMap) -> tuple[Span, list[str]]:
    """Where one occurrence of the Cue's music puts it (New Mix time), and why to flag it."""
    kept = Span(max(old.start_ms, segment.old.start_ms), min(old.end_ms, segment.old.end_ms))
    new = Span(_to_new(segment, kept.start_ms), _to_new(segment, kept.end_ms))
    reasons = []
    if kept != old:
        reasons.append(CROSSES_EDIT_REASON)
    elif _near_edit(new, music_map):
        reasons.append(NEAR_EDIT_REASON)
    if segment.confidence < LOW_CONFIDENCE:
        reasons.append(LOW_CONFIDENCE_REASON)
    return new, reasons


def _new_mix_end(music_map: MusicMap) -> float:
    """New Mix length (New Mix time): segments and Gaps together cover the whole New Mix."""
    return max(span.end_ms for span in [*(s.new for s in music_map.segments),
                                         *(g.new for g in music_map.gaps)])


def _old_point_to_new(old_ms: float, music_map: MusicMap) -> float | None:
    """Where an Old Mix instant (end-inclusive, so a song's last instant counts) is in the New Mix."""
    for segment in music_map.segments:
        if segment.old.start_ms < old_ms <= segment.old.end_ms:
            return _to_new(segment, old_ms)
    return None


def _ending_survives(old_end: float, new_end: float, music_map: MusicMap) -> bool:
    return any(abs(s.old.end_ms - old_end) <= ENDING_MATCH_MS and abs(s.new.end_ms - new_end) <= ENDING_MATCH_MS
               for s in music_map.segments)


def _segments_for(old: Span, segments: Sequence[MatchedSegment]) -> list[MatchedSegment]:
    """Every occurrence of the Cue's music, in New Mix order: the segments holding its start;
    if none, the earliest one holding any of its music (D-036)."""
    holding = [s for s in segments if s.old.start_ms <= old.start_ms < s.old.end_ms]
    if holding:
        return holding
    overlapping = [s for s in segments
                   if s.old.start_ms < old.end_ms and old.start_ms < s.old.end_ms]
    return [min(overlapping, key=lambda s: s.old.start_ms)] if overlapping else []


def _near_edit(new: Span, music_map: MusicMap) -> bool:
    return any(abs(t - edit.new_ms) <= NEAR_EDIT_MS
               for edit in music_map.edit_points for t in (new.start_ms, new.end_ms))


def _to_new(segment: MatchedSegment, old_ms: float) -> float:
    return segment.new.start_ms + (old_ms - segment.old.start_ms) / segment.speed_ratio

