"""Format-free contracts shared by every module (SPEC "Contracts"; GLOSSARY.md).

All times are milliseconds (float), in Old Mix time, New Mix time or Show time as named.
Show-format units are converted only inside the Show format module.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Span:
    """A half-open time range [start_ms, end_ms)."""

    start_ms: float
    end_ms: float

    @property
    def duration_ms(self) -> float:
        return self.end_ms - self.start_ms


@dataclass(frozen=True)
class MatchedSegment:
    """A piece of the Old Mix found in the New Mix.

    ``speed_ratio`` is old duration / new duration (1.0 = unchanged; within 0.9..1.1, D-043),
    so ``old_ms = old.start_ms + (new_ms - new.start_ms) * speed_ratio``.
    ``confidence`` is in 0..1.
    """

    old: Span
    new: Span
    speed_ratio: float
    confidence: float


@dataclass(frozen=True)
class Gap:
    """New Mix range with no counterpart in the Old Mix: new music to program (D-026)."""

    new: Span


@dataclass(frozen=True)
class EditPoint:
    """A New Mix time where the music jumps to a different place in the Old Mix (or a Gap)."""

    new_ms: float


@dataclass(frozen=True)
class AmbiguousRegion:
    """Old Mix range whose music is identical elsewhere, so a Cue there could belong to either copy.

    ``same_as`` is the Old Mix range holding the identical copy (same length), when known; the
    placer uses it to place a Cue whose own copy is not in the New Mix.
    """

    old: Span
    same_as: Span | None = None


@dataclass(frozen=True)
class MusicMap:
    """How the Old Mix maps onto the New Mix.

    ``segments`` are in New Mix order. ``fraction_found`` is the fraction (0..1) of the Old Mix
    found in the New Mix; under 0.25 triggers the low-match warning (D-044).
    """

    segments: tuple[MatchedSegment, ...]
    gaps: tuple[Gap, ...]
    edit_points: tuple[EditPoint, ...]
    ambiguous: tuple[AmbiguousRegion, ...]
    fraction_found: float


@dataclass(frozen=True)
class Cue:
    """A format-free Cue: one function placed on the timeline, in Show time.

    ``id`` is opaque to the Engine; the Show format module uses it to find the Cue again.
    """

    id: str
    start_ms: float
    duration_ms: float


class Outcome(Enum):
    MOVED = "Moved"
    CUT = "Cut"
    FLAGGED = "Flagged"


@dataclass(frozen=True)
class CueOutcome:
    """What the Repair does with one Cue.

    For ``CUT``, ``start_ms``/``duration_ms`` are None. For ``MOVED`` and ``FLAGGED`` they are the
    new (proposed, for Flagged) placement in Show time. ``reason`` is plain language and
    required for Cut and Flagged. ``extra_occurrences`` are further placements when the
    Cue's music occurs more than once in the New Mix (D-036).
    """

    cue_id: str
    outcome: Outcome
    start_ms: float | None
    duration_ms: float | None
    reason: str = ""
    extra_occurrences: tuple[Span, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class OverlapWarning:
    """Two Moved Cues that overlap in the repaired Show but did not before; left as placed (D-039).

    ``cue_ids`` are in input order.
    """

    cue_ids: tuple[str, str]
