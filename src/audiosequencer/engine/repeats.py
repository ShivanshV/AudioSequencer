"""Ambiguous repeats: Old Mix music identical in two places, so a Cue could belong to either copy.

Checked at every segment edge (SPEC Engine; spike 1 lesson 4). The coarse similarity nominates
other Old Mix places that match the music just inside the edge; each is aligned at fine
resolution (a coarse-only check misses identical repeats a fraction of a frame out of phase), then
walked inward from the edge while it matches as well as the segment's own map. Where the walk goes
far enough, both copies are ambiguous.

Pieces are duck-typed: ``start``, ``end`` (New Mix ms), ``offset`` and ``ratio`` with
old = new * ratio + offset.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from audiosequencer.engine.contracts import AmbiguousRegion, Span

MIN_SEGMENT_MS = 2000.0
PROBE_INSET_MS = 200.0
PROBE_FRAMES = 16           # coarse frames compared along each candidate diagonal (~1.5 s)
MAX_CANDIDATES = 5
CANDIDATE_SLACK = 0.25      # a candidate scores at least the own map's score minus this
EXCLUDE_MS = 1500.0         # candidates this close to the own map are the own map
ALIGN_MS = 150.0
WALK_STEP_MS, WALK_WINDOW_MS = 500.0, 1000.0
WALK_SLACK = 0.08           # the other copy matches as well as the own map within this
MIN_WALK_MS = 600.0
MIN_OWN_SIM = 0.4           # where the own map matches worse than this, "as well as" means nothing
MERGE_SHIFT_MS = 100.0
MERGE_GAP_MS = 1000.0


def ambiguous_regions(pieces: Sequence, fine, old_coarse: np.ndarray, new_coarse: np.ndarray,
                      coarse_ms: float) -> tuple[AmbiguousRegion, ...]:
    """Both copies of every repeat found at a segment edge, each naming its identical copy."""
    pairs: list[tuple[Span, float]] = []   # (old span, shift to its identical copy)
    for p in pieces:
        if p.end - p.start < MIN_SEGMENT_MS:
            continue
        for is_end in (False, True):
            for own, shift in _edge_repeats(p, is_end, fine, old_coarse, new_coarse, coarse_ms):
                pairs.append((own, shift))
                pairs.append((Span(own.start_ms + shift, own.end_ms + shift), -shift))
    return _merge(pairs)


def _edge_repeats(p, is_end: bool, fine, old_coarse, new_coarse, coarse_ms):
    edge = p.end if is_end else p.start
    inward = -1.0 if is_end else 1.0
    probe_ms = edge + inward * PROBE_INSET_MS
    i0 = int(round((probe_ms - (PROBE_FRAMES * coarse_ms if is_end else 0.0)) / coarse_ms))
    i0 = max(0, min(i0, len(new_coarse) - PROBE_FRAMES))
    if i0 < 0 or len(old_coarse) <= PROBE_FRAMES:
        return
    score = _diagonal_scores(new_coarse[i0:i0 + PROBE_FRAMES], old_coarse)
    own_j = int(round((i0 * coarse_ms * p.ratio + p.offset) / coarse_ms))
    near = score[max(0, own_j - 1):own_j + 2]
    own_score = float(near.max()) if len(near) else -1.0
    exclude = int(np.ceil(EXCLUDE_MS / coarse_ms))
    taken: list[int] = []
    for j in np.argsort(score)[::-1]:
        if len(taken) == MAX_CANDIDATES or score[j] < own_score - CANDIDATE_SLACK:
            break
        if abs(j - own_j) <= exclude or any(abs(j - k) <= PROBE_FRAMES for k in taken):
            continue
        taken.append(int(j))
        shift = _align(p, edge, inward, (j - own_j) * coarse_ms, fine)
        reach = _walk(p, edge, inward, shift, fine)
        if reach >= MIN_WALK_MS:
            lo, hi = sorted((edge, edge + inward * reach))
            yield Span(float(lo * p.ratio + p.offset), float(hi * p.ratio + p.offset)), float(shift)


def _diagonal_scores(probe: np.ndarray, old: np.ndarray) -> np.ndarray:
    """Mean similarity of the probe frames along the slope-1 diagonal starting at each old frame."""
    sim = probe @ old.T
    n, m = sim.shape
    out = np.zeros(m - n + 1, dtype=np.float64)
    for k in range(n):
        out += sim[k, k:m - n + 1 + k]
    return out / n


def _window_sim(p, fine, a_ms: float, b_ms: float, shift: float) -> float:
    t0, t1 = fine.frame(a_ms), fine.frame(b_ms)
    if t1 <= t0:
        return -1.0
    return float(np.mean(fine.sim(t0, t1, p.offset + shift, p.ratio)))


def _window(edge: float, inward: float, d0: float, d1: float) -> tuple[float, float]:
    a, b = edge + inward * d0, edge + inward * d1
    return (a, b) if a < b else (b, a)


def _align(p, edge: float, inward: float, shift: float, fine) -> float:
    """Best shift within +-ALIGN_MS on the fine grid, over the first walk window."""
    a, b = _window(edge, inward, 0.0, WALK_WINDOW_MS)
    steps = np.arange(-ALIGN_MS, ALIGN_MS + fine.frame_ms / 2, fine.frame_ms / 2)
    sims = [_window_sim(p, fine, a, b, shift + d) for d in steps]
    return shift + float(steps[int(np.argmax(sims))])


def _walk(p, edge: float, inward: float, shift: float, fine) -> float:
    """How far inward from the edge (ms) the other copy keeps matching as well as the own map."""
    length = p.end - p.start
    reach, d = 0.0, 0.0
    while d + WALK_WINDOW_MS <= length:
        a, b = _window(edge, inward, d, d + WALK_WINDOW_MS)
        own = _window_sim(p, fine, a, b, 0.0)
        if own >= MIN_OWN_SIM:  # weaker windows (e.g. pitch shifted by a speed change) say nothing
            if _window_sim(p, fine, a, b, shift) < own - WALK_SLACK:
                break
            reach = d + WALK_WINDOW_MS
        d += WALK_STEP_MS
    if reach:  # the copies part somewhere in the failing window: cover it
        reach = min(length, reach + WALK_STEP_MS)
    return reach


def _merge(pairs: list[tuple[Span, float]]) -> tuple[AmbiguousRegion, ...]:
    """Join spans of the same repeat (same shift) that overlap or nearly touch."""
    merged: list[tuple[Span, float]] = []
    for span, shift in sorted(pairs, key=lambda x: (round(x[1] / MERGE_SHIFT_MS), x[0].start_ms)):
        if merged:
            last, last_shift = merged[-1]
            if abs(shift - last_shift) <= MERGE_SHIFT_MS and span.start_ms <= last.end_ms + MERGE_GAP_MS:
                merged[-1] = (Span(last.start_ms, max(last.end_ms, span.end_ms)), last_shift)
                continue
        merged.append((span, shift))
    regions = [AmbiguousRegion(s, Span(s.start_ms + sh, s.end_ms + sh)) for s, sh in merged]
    return tuple(sorted(regions, key=lambda r: r.old.start_ms))
