"""Music Map builder: Old Mix + New Mix audio in, Music Map out (SPEC Engine; RESEARCH §2a, spike 1).

Pipeline: coarse log-mel cross-similarity with diagonal enhancement and a dynamic program
(``coarse``), then per segment a fine onset-envelope fit of the offset (segments under 30%
window agreement are rejected as unmatched), then fine edge refinement that searches outward
into neighbouring gaps, then Gaps, Edit Points and fraction found.

Speed changes up to ±10% (D-043) are matched with speed variants of the Old Mix, pitch kept
(old features interpolated in time) and not kept (old audio resampled, which shifts pitch like
the edit did). Each segment's ratio is then fitted from the fine windows; segments whose speed is
beyond ±10% are dropped as unmatched music.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np

from audiosequencer.engine.audio import ANALYSIS_RATE, LoadedAudio
from audiosequencer.engine.coarse import SMOOTH_FRAMES, Variant, coarse_runs
from audiosequencer.engine.contracts import EditPoint, Gap, MatchedSegment, MusicMap, Span
from audiosequencer.engine.features import (band_stats, log_mel, normalise_frames, normalise_pair,
                                            onset_envelope)
from audiosequencer.engine.repeats import ambiguous_regions
from audiosequencer.engine.resample import resample_poly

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
SPEED_LIMIT = 0.10              # D-043: speed changes within ±10% are matched
SPEED_SLACK = 0.005             # fitted-ratio tolerance at the limit
SPEED_STEP = 0.025              # speed variant grid step (ratio)
FIT_ROUNDS = 3
MIN_SLOPE_WINDOWS = 4           # fewer agreeing windows: keep the coarse ratio, fit offset only
MIN_SLOPE_SPAN_MS = 4000.0
SHORT_SPEED_MS = 4000.0         # shorter speed-changed segments are low confidence (Lesson 5)
SPEED_CHANGED = 0.01
DRIFT_WINDOW_MS, DRIFT_STEP_MS = 1000.0, 250.0
SHORT_DRIFT_WINDOW_MS = 500.0   # tried when a 1 s window is weak: fast drift smears 1 s windows
DRIFT_MS = 30.0                 # onset offset this far off the map: the music has drifted away
MAX_TRIM_MS = 4000.0
SILENT_LEVEL = 1e-4             # log-mel level of digital silence (e.g. stitched between songs)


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
        self.old_silent = old_mel.max(axis=1) < SILENT_LEVEL
        self.new_silent = new_mel.max(axis=1) < SILENT_LEVEL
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

    def window_offset(self, start_ms: float, length_ms: float, offset_ms: float,
                      ratio: float = 1.0):
        """Best offset (ms) of one new window against the old envelope under
        old = ratio * new + offset, and its correlation peak."""
        lag = int(round(MAX_LAG_MS / self.frame_ms))
        i0, nw = self.frame(start_ms), max(8, self.frame(length_ms))
        x = self.new_env[i0:i0 + nw]
        if len(x) < nw:
            return offset_ms, 0.0
        base = ((i0 + np.arange(nw)) * self.frame_ms * ratio + offset_ms) / self.frame_ms
        pos = base[None, :] + np.arange(-lag, lag + 1)[:, None]
        segs = np.interp(pos, np.arange(len(self.old_env)), self.old_env, left=0.0, right=0.0)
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
    """Refit old = ratio * new + offset from fine onset windows; agreement = fraction of windows
    that agree. The ratio is refitted only when enough windows span enough of the piece."""
    length = piece.end - piece.start
    win = min(WINDOW_MS, max(length, SHORT_SEGMENT_MS))
    centre0, centre1 = piece.start + win / 2, piece.end - win / 2
    count = max(1, int((centre1 - centre0) // WINDOW_STEP_MS) + 1)
    centres = (np.linspace(centre0, centre1, count) if count > 1
               else np.array([(piece.start + piece.end) / 2]))
    for _ in range(FIT_ROUNDS):
        results = [fine.window_offset(c - win / 2, win, piece.offset, piece.ratio) for c in centres]
        good = np.array([peak > GOOD_WINDOW_PEAK for _, peak in results])
        if not good.any():
            return replace(piece, agreement=0.0)
        t = centres[good]
        old = t * piece.ratio + np.array([o for o, _ in results])[good]
        keep = np.ones(len(t), dtype=bool)
        ratio, offset = piece.ratio, float(np.median(old - piece.ratio * t))
        for _ in range(3):
            slope = (keep.sum() >= MIN_SLOPE_WINDOWS
                     and np.ptp(t[keep]) >= MIN_SLOPE_SPAN_MS)
            if slope:
                ratio, offset = (float(v) for v in np.polyfit(t[keep], old[keep], 1))
            else:
                ratio, offset = piece.ratio, float(np.median(old[keep] - piece.ratio * t[keep]))
            resid = old - (ratio * t + offset)
            spread = max(30.0, 2.5 * float(np.std(resid[keep])))
            kept = np.abs(resid) <= spread
            if not kept.any():
                break
            keep = kept
        if not slope:
            offset = float(np.mean(old[keep] - ratio * t[keep]))
        moved = abs(ratio - piece.ratio) * length + abs(offset - piece.offset)
        resid = old[keep] - (ratio * t[keep] + offset)
        piece = replace(piece, ratio=ratio, offset=offset, agreement=keep.sum() / len(results),
                        residual=float(np.sqrt(np.mean(resid ** 2))))
        if moved < 1.0:
            break
    return piece


def _trim_silence(piece: _Piece, fine: _Fine) -> _Piece:
    """Music is never found in Old Mix silence: pull in ends whose old side is digital silence
    while the new side is not (a speed fit can otherwise reach across stitched silence)."""
    t = np.arange(fine.frame(piece.start), fine.frame(piece.end))
    t = t[(t >= 0) & (t < len(fine.new_silent))]
    if len(t) == 0:
        return piece
    j = np.rint((t * fine.frame_ms * piece.ratio + piece.offset) / fine.frame_ms).astype(np.int64)
    old_silent = np.where((j >= 0) & (j < len(fine.old_silent)),
                          fine.old_silent[np.clip(j, 0, len(fine.old_silent) - 1)], True)
    sounding = np.flatnonzero(~(old_silent & ~fine.new_silent[t]))
    if len(sounding) == 0:
        return replace(piece, end=piece.start)
    start = piece.start if sounding[0] == 0 else t[sounding[0]] * fine.frame_ms
    end = piece.end if sounding[-1] == len(t) - 1 else (t[sounding[-1]] + 1) * fine.frame_ms
    return replace(piece, start=start, end=end)


def _within_speed_limit(p: _Piece) -> bool:
    return abs(p.ratio - 1.0) <= SPEED_LIMIT + SPEED_SLACK


def _agreeing(pieces: list[_Piece], fine: _Fine) -> list[_Piece]:
    """Fit every piece and drop those under 30% fine-window agreement (unmatched, not weak) or
    whose speed is beyond ±10% (D-043: reported as unmatched music)."""
    fitted = [_trim_silence(p, fine) for p in (_fit(p, fine) for p in pieces)]
    return [p for p in fitted if p.agreement >= REJECT_AGREEMENT and _within_speed_limit(p)
            and p.end - p.start > DROP_SEGMENT_MS]


def _explains(a: _Piece, b: _Piece) -> bool:
    """``a``'s map puts both ends of ``b`` where ``b``'s own map does."""
    return all(abs(t * (a.ratio - b.ratio) + a.offset - b.offset) <= MERGE_OFFSET_MS
               for t in (b.start, b.end))


def _merge(pieces: list[_Piece]) -> list[_Piece]:
    """Join neighbours that follow the same old line across a short break; the longer one's map
    is kept."""
    out: list[_Piece] = []
    for p in pieces:
        q = out[-1] if out else None
        if q is not None and p.start - q.end <= MERGE_GAP_MS and (_explains(q, p) or _explains(p, q)):
            w0, w1 = q.end - q.start, p.end - p.start
            keep = q if w0 >= w1 else p
            out[-1] = replace(keep, start=q.start, end=max(q.end, p.end),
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


def _trim_drift(piece: _Piece, fine: _Fine, is_end: bool) -> float:
    """Pull an edge facing a gap back while its onsets drift off the map. Mel similarity stays
    high for a second or two into music that is merely played at another speed (sustained
    notes); onset timing shows the drift within a few hundred ms. Beyond 10% the drift within
    a 1 s window smears its correlation, so a weak 1 s window is retried at 500 ms."""
    edge = piece.end if is_end else piece.start
    limit = min(MAX_TRIM_MS, (piece.end - piece.start) / 2)
    trimmed, step = 0.0, 0.0
    while step + DRIFT_STEP_MS <= limit:  # weak windows say nothing; trim past clear drift only
        e = edge - step if is_end else edge + step
        for window in (DRIFT_WINDOW_MS, SHORT_DRIFT_WINDOW_MS):
            start = e - window if is_end else e
            offset, peak = fine.window_offset(start, window, piece.offset, piece.ratio)
            if peak > GOOD_WINDOW_PEAK:
                break
        step += DRIFT_STEP_MS
        if peak > GOOD_WINDOW_PEAK:
            if abs(offset - piece.offset) <= DRIFT_MS:
                break
            trimmed = step
    return edge - trimmed if is_end else edge + trimmed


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
            p = replace(p, start=_trim_drift(p, fine, is_end=False))
        nxt = pieces[i + 1] if i + 1 < len(pieces) else None
        if nxt is None or nxt.start - p.end > JUNCTION_GAP_MS:
            room = (nxt.start if nxt else new_ms) - p.end
            p = replace(p, end=_gap_edge(p, fine, is_end=True, room_ms=room))
            p = replace(p, end=_trim_drift(p, fine, is_end=True))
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
    length = p.end - p.start
    low = (p.agreement < LOW_AGREEMENT or p.residual > MAX_RESIDUAL_MS
           or length < SHORT_SEGMENT_MS
           or (length < SHORT_SPEED_MS and abs(p.ratio - 1.0) > SPEED_CHANGED))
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


def _speed_variants(old: LoadedAudio, old_mel: np.ndarray, stats) -> tuple[Variant, ...]:
    """The Old Mix sped up or slowed down across ±10%, with pitch kept and not kept."""
    steps = int(round(SPEED_LIMIT / SPEED_STEP))
    variants = []
    for ratio in (1.0 + k * SPEED_STEP for k in range(-steps, steps + 1) if k):
        pos = np.arange(0.0, len(old_mel) - 1, ratio)  # pitch kept: stretch the features in time
        lo = np.floor(pos).astype(np.int64)
        w = (pos - lo)[:, None].astype(np.float32)
        kept = old_mel[lo] * (1 - w) + old_mel[np.minimum(lo + 1, len(old_mel) - 1)] * w
        variants.append(Variant(ratio, normalise_frames(kept, stats)))
        f = Fraction(1.0 / ratio).limit_denominator(100)  # pitch not kept: resample the audio
        played = resample_poly(old.samples, f.numerator, f.denominator).astype(np.float32)
        variants.append(Variant(f.denominator / f.numerator,
                                normalise_frames(log_mel(played, old.rate, COARSE_FFT, COARSE_HOP),
                                                 stats)))
    return tuple(variants)


def build_music_map(old: LoadedAudio, new: LoadedAudio) -> MusicMap:
    """Find where each part of the Old Mix is in the New Mix, at same speed or within ±10%."""
    old_mel = log_mel(old.samples, old.rate, COARSE_FFT, COARSE_HOP)
    new_mel = log_mel(new.samples, new.rate, COARSE_FFT, COARSE_HOP)
    stats = band_stats(old_mel, new_mel)
    old_c, new_c = normalise_frames(old_mel, stats), normalise_frames(new_mel, stats)
    coarse_ms = COARSE_HOP * 1000.0 / new.rate
    pieces = [_Piece(start=r.new0 * coarse_ms, end=(r.new1 + 1) * coarse_ms,
                     offset=r.offset_frames * coarse_ms, ratio=r.ratio)
              for r in coarse_runs(new_c, old_c, _speed_variants(old, old_mel, stats))]
    fine = _Fine(old, new)
    pieces = _refine_edges(_merge(_agreeing(pieces, fine)), fine, new.length_ms)
    for _ in range(3):  # re-check on the final spans; a dropped piece opens a gap to refine into
        checked = _agreeing(pieces, fine)
        if len(checked) == len(pieces):
            pieces = checked
            break
        pieces = _refine_edges(_merge(checked), fine, new.length_ms)
    else:  # not settled: never let a span that was refined after its last check through
        pieces = _agreeing(pieces, fine)
    segments = [_segment(p) for p in pieces]
    return MusicMap(segments=tuple(segments), gaps=tuple(_gaps(segments, new.length_ms)),
                    edit_points=tuple(_edit_points(segments, new.length_ms)),
                    ambiguous=ambiguous_regions(pieces, fine, old_c, new_c, coarse_ms),
                    fraction_found=_fraction_found(segments, old.length_ms))
