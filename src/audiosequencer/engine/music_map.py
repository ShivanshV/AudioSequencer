"""Music Map builder: Old Mix + New Mix audio in, Music Map out (SPEC Engine; RESEARCH §2a, spike 1).

Pipeline: coarse log-mel cross-similarity with diagonal enhancement and a dynamic program
(``coarse``), then per segment a fine onset-envelope fit of the offset (segments under 30%
window agreement are rejected as unmatched), then fine edge refinement that searches outward
into neighbouring gaps, then Gaps, Edit Points and fraction found.

Handles same-speed edits. Each segment carries a ``ratio`` so speed changes (#6) and repeat
ambiguity (#7) can be added as further stages.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from audiosequencer.engine.audio import ANALYSIS_RATE, LoadedAudio
from audiosequencer.engine.coarse import SMOOTH_FRAMES, coarse_runs
from audiosequencer.engine.contracts import EditPoint, Gap, MatchedSegment, MusicMap, Span
from audiosequencer.engine.features import log_mel, normalise_pair, onset_envelope
from audiosequencer.engine.repeats import ambiguous_regions

COARSE_HOP, COARSE_FFT = 2048, 4096
FINE_HOP, FINE_FFT = 256, 1024

WINDOW_MS, WINDOW_STEP_MS, MAX_LAG_MS = 3000.0, 1000.0, 250.0
GOOD_WINDOW_PEAK = 0.5
REJECT_AGREEMENT = 0.3          # SPEC: segments under 30% fine-window agreement are unmatched
LOW_AGREEMENT = 0.6             # below this a segment is low confidence (placer Flags its Cues)
LOW_CONFIDENCE_CAP = 0.5        # confidence reported for low-confidence segments
MAX_RESIDUAL_MS = 25.0
SHORT_SEGMENT_MS = 1000.0
DROP_SEGMENT_MS = 200.0
MERGE_OFFSET_MS = 30.0
MERGE_GAP_MS = 1000.0
JUNCTION_GAP_MS = 500.0
JUNCTION_SEARCH_MS = 1500.0
OUTWARD_MS = 6000.0
DISPLACED_MS = 7300.0
EDGE_LEVEL = 0.7             # edge threshold, from displaced-map level (0) to interior level (1)
SNAP_MS = 50.0
MIN_HOLE_MS = 300.0
SIM_SMOOTH_FRAMES = 3


@dataclass(frozen=True)
class _Piece:
    """Working segment: new span (ms), old = new * ratio + offset, fine-window agreement."""

    start: float
    end: float
    offset: float
    ratio: float = 1.0
    agreement: float = 1.0
    residual: float = 0.0


class _Fine:
    """Fine-resolution features of both mixes and similarity under a map."""

    def __init__(self, old: LoadedAudio, new: LoadedAudio):
        old_mel = log_mel(old.samples, old.rate, FINE_FFT, FINE_HOP)
        new_mel = log_mel(new.samples, new.rate, FINE_FFT, FINE_HOP)
        self.old_env, self.new_env = onset_envelope(old_mel), onset_envelope(new_mel)
        self.old, self.new = normalise_pair(old_mel, new_mel)
        self.frame_ms = FINE_HOP * 1000.0 / new.rate

    def frame(self, ms: float) -> int:
        return int(round(ms / self.frame_ms))

    def sim(self, t0: int, t1: int, offset_ms: float, ratio: float = 1.0) -> np.ndarray:
        """Smoothed cosine similarity of new frames [t0, t1) to the old frames under the map;
        -1 where the map falls outside the Old Mix."""
        t = np.arange(max(t0, 0), min(t1, len(self.new)))
        out = np.full(t1 - t0, -1.0, dtype=np.float32)
        if len(t) == 0:
            return out
        j = np.rint((t * self.frame_ms * ratio + offset_ms) / self.frame_ms).astype(np.int64)
        ok = (j >= 0) & (j < len(self.old))
        vals = np.full(len(t), -1.0, dtype=np.float32)
        vals[ok] = np.einsum("ij,ij->i", self.new[t[ok]], self.old[j[ok]])
        out[t - t0] = vals
        k = np.ones(SIM_SMOOTH_FRAMES, dtype=np.float32) / SIM_SMOOTH_FRAMES
        return np.convolve(np.pad(out, SIM_SMOOTH_FRAMES // 2, mode="edge"), k, mode="valid")

    def window_offset(self, start_ms: float, length_ms: float, offset_ms: float):
        """Best offset (ms) of one new window against the old envelope, and its correlation peak."""
        lag = int(round(MAX_LAG_MS / self.frame_ms))
        i0, nw = self.frame(start_ms), max(8, self.frame(length_ms))
        x = self.new_env[i0:i0 + nw]
        if len(x) < nw:
            return offset_ms, 0.0
        base = (i0 * self.frame_ms + offset_ms) / self.frame_ms
        pos = base + np.arange(-lag, nw + lag)
        y = np.interp(pos, np.arange(len(self.old_env)), self.old_env, left=0.0, right=0.0)
        segs = np.lib.stride_tricks.sliding_window_view(y, nw)
        xc = x - x.mean()
        yc = segs - segs.mean(axis=1, keepdims=True)
        denom = np.linalg.norm(xc) * np.linalg.norm(yc, axis=1) + 1e-9
        corr = (yc @ xc) / denom
        k = int(np.argmax(corr))
        shift = 0.0
        if 0 < k < len(corr) - 1:
            a, b, c = corr[k - 1], corr[k], corr[k + 1]
            d = a - 2 * b + c
            if d < 0:
                shift = 0.5 * (a - c) / d
        return offset_ms + (k - lag + shift) * self.frame_ms, float(corr[k])


def _fit(piece: _Piece, fine: _Fine) -> _Piece:
    """Refine the offset from fine onset windows; agreement = fraction of windows that agree."""
    length = piece.end - piece.start
    win = min(WINDOW_MS, max(length, SHORT_SEGMENT_MS))
    centre0, centre1 = piece.start + win / 2, piece.end - win / 2
    count = max(1, int((centre1 - centre0) // WINDOW_STEP_MS) + 1)
    centres = np.linspace(centre0, centre1, count) if count > 1 else [(piece.start + piece.end) / 2]
    results = [fine.window_offset(c - win / 2, win, piece.offset) for c in centres]
    good = np.array([o for o, peak in results if peak > GOOD_WINDOW_PEAK])
    if len(good) == 0:
        return replace(piece, agreement=0.0)
    keep = good
    for _ in range(3):
        centre = np.median(keep)
        spread = max(30.0, 2.5 * float(np.std(keep)))
        kept = good[np.abs(good - centre) <= spread]
        if len(kept) == 0:
            break
        keep = kept
    offset = float(np.mean(keep))
    residual = float(np.sqrt(np.mean((keep - offset) ** 2)))
    return replace(piece, offset=offset, agreement=len(keep) / len(results), residual=residual)


def _agreeing(pieces: list[_Piece], fine: _Fine) -> list[_Piece]:
    """Fit every piece and drop those under 30% fine-window agreement (unmatched, not weak)."""
    return [p for p in (_fit(p, fine) for p in pieces) if p.agreement >= REJECT_AGREEMENT]


def _merge(pieces: list[_Piece]) -> list[_Piece]:
    """Join neighbours that follow the same old diagonal across a short break."""
    out: list[_Piece] = []
    for p in pieces:
        if (out and abs(p.offset - out[-1].offset) <= MERGE_OFFSET_MS
                and p.start - out[-1].end <= MERGE_GAP_MS):
            q = out[-1]
            w0, w1 = q.end - q.start, p.end - p.start
            out[-1] = replace(q, end=max(q.end, p.end),
                              offset=(q.offset * w0 + p.offset * w1) / (w0 + w1),
                              agreement=(q.agreement * w0 + p.agreement * w1) / (w0 + w1))
        else:
            out.append(p)
    return out


def _gap_edge(piece: _Piece, fine: _Fine, is_end: bool, room_ms: float) -> float:
    """Move one edge facing a gap or file end: search inward (coarse overshoot) and outward."""
    edge = piece.end if is_end else piece.start
    length = piece.end - piece.start
    inward = min(SMOOTH_FRAMES * COARSE_HOP * 1000.0 / ANALYSIS_RATE + 2100.0, length / 2)
    outward = max(0.0, min(OUTWARD_MS, room_ms))
    lo, hi = (edge - inward, edge + outward) if is_end else (edge - outward, edge + inward)
    t0, t1 = fine.frame(lo), fine.frame(hi)
    if t1 - t0 < 2:
        return edge
    i0, i1 = fine.frame(piece.start + length / 4), fine.frame(piece.end - length / 4)
    interior = np.median(fine.sim(i0, max(i1, i0 + 1), piece.offset, piece.ratio))
    displaced = np.median(fine.sim(i0, max(i1, i0 + 1), piece.offset + DISPLACED_MS, piece.ratio))
    gain = fine.sim(t0, t1, piece.offset, piece.ratio) - (displaced + EDGE_LEVEL * (interior - displaced))
    if is_end:
        k = int(np.argmax(np.cumsum(gain)))
        return (t0 + k + 0.5) * fine.frame_ms
    k = int(np.argmax(np.cumsum(gain[::-1])))
    return (t1 - 1 - k - 0.5) * fine.frame_ms


def _junction(a: _Piece, b: _Piece, fine: _Fine) -> float:
    """Split point between two touching segments: where b's map starts to beat a's."""
    centre = (a.end + b.start) / 2
    lo = max(centre - JUNCTION_SEARCH_MS, (a.start + centre) / 2)
    hi = min(centre + JUNCTION_SEARCH_MS, (b.end + centre) / 2)
    t0, t1 = fine.frame(lo), fine.frame(hi)
    if t1 - t0 < 2:
        return centre
    diff = fine.sim(t0, t1, a.offset, a.ratio) - fine.sim(t0, t1, b.offset, b.ratio)
    k = int(np.argmax(np.cumsum(diff)))
    return (t0 + k + 0.5) * fine.frame_ms


def _refine_edges(pieces: list[_Piece], fine: _Fine, new_ms: float) -> list[_Piece]:
    pieces = list(pieces)
    for i, p in enumerate(pieces):
        prev_end = pieces[i - 1].end if i > 0 else 0.0
        if i > 0 and p.start - prev_end <= JUNCTION_GAP_MS:
            cut = _junction(pieces[i - 1], p, fine)
            pieces[i - 1] = replace(pieces[i - 1], end=cut)
            p = replace(p, start=cut)
        else:
            p = replace(p, start=_gap_edge(p, fine, is_end=False, room_ms=p.start - prev_end))
        nxt = pieces[i + 1] if i + 1 < len(pieces) else None
        if nxt is None or nxt.start - p.end > JUNCTION_GAP_MS:
            room = (nxt.start if nxt else new_ms) - p.end
            p = replace(p, end=_gap_edge(p, fine, is_end=True, room_ms=room))
        pieces[i] = p
    for i, p in enumerate(pieces):
        start = 0.0 if p.start <= SNAP_MS else p.start
        end = new_ms if new_ms - p.end <= SNAP_MS else min(p.end, new_ms)
        pieces[i] = replace(p, start=max(0.0, start), end=end)
    for i in range(1, len(pieces)):  # close slivers between neighbours; never overlap
        a, b = pieces[i - 1], pieces[i]
        if b.start - a.end <= MIN_HOLE_MS:
            meet = (a.end + b.start) / 2
            pieces[i - 1], pieces[i] = replace(a, end=meet), replace(b, start=meet)
    return [p for p in pieces if p.end - p.start > DROP_SEGMENT_MS]


def _confidence(p: _Piece) -> float:
    low = (p.agreement < LOW_AGREEMENT or p.residual > MAX_RESIDUAL_MS
           or p.end - p.start < SHORT_SEGMENT_MS)
    return min(p.agreement, LOW_CONFIDENCE_CAP) if low else p.agreement


def _segment(p: _Piece) -> MatchedSegment:
    old = Span(p.start * p.ratio + p.offset, p.end * p.ratio + p.offset)
    return MatchedSegment(old=old, new=Span(p.start, p.end), speed_ratio=p.ratio,
                          confidence=_confidence(p))


def _gaps(segments: list[MatchedSegment], new_ms: float) -> list[Gap]:
    """Every New Mix range no segment covers, so segments and Gaps together span the New Mix."""
    gaps, t = [], 0.0
    for start, end in [(s.new.start_ms, s.new.end_ms) for s in segments] + [(new_ms, new_ms)]:
        if start > t:
            gaps.append(Gap(Span(t, start)))
        t = max(t, end)
    return gaps


def _edit_points(segments: list[MatchedSegment], new_ms: float) -> list[EditPoint]:
    times: list[float] = []
    for s in segments:
        for t in (s.new.start_ms, s.new.end_ms):
            if SNAP_MS < t < new_ms - SNAP_MS and not any(abs(t - u) <= SNAP_MS for u in times):
                times.append(t)
    return [EditPoint(t) for t in sorted(times)]


def _fraction_found(segments: list[MatchedSegment], old_ms: float) -> float:
    if old_ms <= 0:
        return 0.0
    total, reach = 0.0, 0.0
    for lo, hi in sorted((max(0.0, s.old.start_ms), min(old_ms, s.old.end_ms)) for s in segments):
        lo = max(lo, reach)
        if hi > lo:
            total += hi - lo
            reach = hi
    return min(1.0, total / old_ms)


def build_music_map(old: LoadedAudio, new: LoadedAudio) -> MusicMap:
    """Find where each part of the Old Mix is in the New Mix (same-speed edits)."""
    old_c, new_c = normalise_pair(log_mel(old.samples, old.rate, COARSE_FFT, COARSE_HOP),
                                  log_mel(new.samples, new.rate, COARSE_FFT, COARSE_HOP))
    coarse_ms = COARSE_HOP * 1000.0 / new.rate
    pieces = [_Piece(start=r.new0 * coarse_ms, end=(r.new1 + 1) * coarse_ms,
                     offset=r.offset_frames * coarse_ms, ratio=r.ratio)
              for r in coarse_runs(new_c, old_c)]
    fine = _Fine(old, new)
    pieces = _refine_edges(_merge(_agreeing(pieces, fine)), fine, new.length_ms)
    for _ in range(3):  # re-check on the final spans; a dropped piece opens a gap to refine into
        checked = _agreeing(pieces, fine)
        if len(checked) == len(pieces):
            pieces = checked
            break
        pieces = _refine_edges(_merge(checked), fine, new.length_ms)
    segments = [_segment(p) for p in pieces]
    return MusicMap(segments=tuple(segments), gaps=tuple(_gaps(segments, new.length_ms)),
                    edit_points=tuple(_edit_points(segments, new.length_ms)),
                    ambiguous=ambiguous_regions(pieces, fine, old_c, new_c, coarse_ms),
                    fraction_found=_fraction_found(segments, old.length_ms))
