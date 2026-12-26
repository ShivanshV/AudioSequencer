"""Cue placer: format-free Cues, the Audio Cue spans and a Music Map in, one outcome per Cue out.

Cues arrive in Show time. The Old Mix starts where the first Audio Cue starts, and the new Audio
Cue starts at the same Show time (D-029, D-030), so Old Mix time = Show time - that origin and
Show time = New Mix time + that origin.
"""
from __future__ import annotations

from collections.abc import Sequence

from audiosequencer.engine.contracts import Cue, CueOutcome, MatchedSegment, MusicMap, Outcome, Span

NEAR_EDIT_MS = 100.0
"""A Cue starting or ending this close to an Edit Point (New Mix time) is Flagged (spike 1 EDGE_MARGIN)."""

LOW_CONFIDENCE = 0.6
"""Segments with confidence below this are low confidence; their Cues are Flagged (spike 1 lowconf)."""

CUT_REASON = "Its music is not in the New Mix."
CROSSES_EDIT_REASON = "It crosses an edit in the music, so it was trimmed at the edit."
NEAR_EDIT_REASON = "It starts or ends near an edit in the music."
LOW_CONFIDENCE_REASON = "Its music was found with low confidence."


def place_cues(cues: Sequence[Cue], audio_cue_spans: Sequence[Span],
               music_map: MusicMap) -> tuple[CueOutcome, ...]:
    """One outcome per Cue, in input order."""
    origin = audio_cue_spans[0].start_ms
    return tuple(_place(cue, origin, music_map) for cue in cues)


def _place(cue: Cue, origin: float, music_map: MusicMap) -> CueOutcome:
    old = Span(cue.start_ms - origin, cue.start_ms - origin + cue.duration_ms)
    segment = _segment_for(old, music_map.segments)
    if segment is None:
        return CueOutcome(cue.id, Outcome.CUT, None, None, CUT_REASON)
    kept = Span(max(old.start_ms, segment.old.start_ms), min(old.end_ms, segment.old.end_ms))
    new = Span(_to_new(segment, kept.start_ms), _to_new(segment, kept.end_ms))
    reasons = []
    if kept != old:
        reasons.append(CROSSES_EDIT_REASON)
    elif _near_edit(new, music_map):
        reasons.append(NEAR_EDIT_REASON)
    if segment.confidence < LOW_CONFIDENCE:
        reasons.append(LOW_CONFIDENCE_REASON)
    outcome = Outcome.FLAGGED if reasons else Outcome.MOVED
    return CueOutcome(cue.id, outcome, new.start_ms + origin, new.duration_ms, " ".join(reasons))


def _segment_for(old: Span, segments: Sequence[MatchedSegment]) -> MatchedSegment | None:
    """The segment holding the Cue's start; else the earliest one holding any of its music."""
    for segment in segments:
        if segment.old.start_ms <= old.start_ms < segment.old.end_ms:
            return segment
    overlapping = [s for s in segments
                   if s.old.start_ms < old.end_ms and old.start_ms < s.old.end_ms]
    return min(overlapping, key=lambda s: s.old.start_ms, default=None)


def _near_edit(new: Span, music_map: MusicMap) -> bool:
    return any(abs(t - edit.new_ms) <= NEAR_EDIT_MS
               for edit in music_map.edit_points for t in (new.start_ms, new.end_ms))


def _to_new(segment: MatchedSegment, old_ms: float) -> float:
    return segment.new.start_ms + (old_ms - segment.old.start_ms) / segment.speed_ratio

