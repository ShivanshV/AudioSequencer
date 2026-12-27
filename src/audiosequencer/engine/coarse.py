"""Coarse alignment: cross-similarity, diagonal enhancement and a dynamic program along the New Mix.

Output is a list of runs: stretches of New Mix frames that follow one Old Mix line
old = ratio * new + offset (frames). Speed changes (D-043) are searched with speed variants of the
Old Mix: each is smoothed along its own diagonal, then all are folded into one score matrix in Old
Mix frames, so the path can follow any slope in the grid. Runs are split where the slope changes.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SMOOTH_FRAMES = 16      # diagonal smoothing length (~1.5 s at the coarse hop)
INSERT_SCORE = 0.55     # a frame must beat this similarity to count as matched
JITTER_COST = 0.08      # old step of 0 or 2 frames instead of 1
JUMP_COST = 1.5         # jump to anywhere else in the Old Mix
SWITCH_COST = 0.75      # entering or leaving unmatched (inserted) music
SPLIT_RESIDUAL = 2.5    # frames off a run's fitted line that mean its slope changed
MIN_SPLIT_FRAMES = 22   # ~2 s: shortest piece a run is split into
FIT_FRAMES = 100        # ~9 s: shorter pieces take their ratio from the best speed variant
TILE_ROWS = 256         # New Mix frames per tile of the score grid (D-053)

_DIAG, _SAME, _SKIP, _JUMP, _FROM_INSERT = range(5)


@dataclass(frozen=True)
class Variant:
    """The Old Mix played ``ratio`` times as fast: frame j is (about) Old Mix frame j * ratio."""

    ratio: float
    frames: np.ndarray


@dataclass(frozen=True)
class Run:
    """New frames [new0, new1] (inclusive) following old frame = ratio * new frame + offset."""

    new0: int
    new1: int
    offset_frames: float
    ratio: float = 1.0


def smooth_diagonals(sim: np.ndarray, length: int = SMOOTH_FRAMES) -> np.ndarray:
    """Max of forward and backward slope-1 moving means, so edges are not smeared one way."""
    return _smooth_rows(sim, 0, len(sim), len(sim), length)


def _smooth_rows(sim: np.ndarray, r0: int, r1: int, n: int, length: int = SMOOTH_FRAMES
                 ) -> np.ndarray:
    """Rows [r0, r1) of ``smooth_diagonals`` of an n-row matrix, given only its rows
    [r0 - length + 1, r1 + length - 1) (clipped to [0, n)) as ``sim``."""
    lo = max(0, r0 - length + 1)
    rows, m = r1 - r0, sim.shape[1]
    fwd = np.zeros((rows, m), dtype=np.float32)
    bwd = np.zeros((rows, m), dtype=np.float32)
    a = r0 - lo  # tile row 0 in sim
    for k in range(length):
        f_rows = min(rows, n - k - r0)  # fwd[i, j] += sim[i + k, j + k] while i + k < n
        if f_rows > 0 and k < m:
            fwd[:f_rows, :m - k] += sim[a + k:a + k + f_rows, k:]
        b0 = max(0, k - r0)  # bwd[i, j] += sim[i - k, j - k] while i - k >= 0
        if b0 < rows and k < m:
            bwd[b0:, k:] += sim[a + b0 - k:a + rows - k, :m - k]
    i = np.arange(r0, r1, dtype=np.float32)[:, None]
    j = np.arange(m, dtype=np.float32)[None, :]
    fwd /= np.minimum(np.minimum(n - i, m - j), np.float32(length))
    bwd /= np.minimum(np.minimum(i + 1, j + 1), np.float32(length))
    return np.maximum(fwd, bwd, out=fwd)


def _smoothed_tile(new_frames: np.ndarray, old_frames: np.ndarray, r0: int, r1: int) -> np.ndarray:
    """Rows [r0, r1) of smooth_diagonals(new_frames @ old_frames.T), without the whole matrix."""
    n = len(new_frames)
    sim = new_frames[max(0, r0 - SMOOTH_FRAMES + 1):min(n, r1 + SMOOTH_FRAMES - 1)] @ old_frames.T
    return _smooth_rows(sim, r0, r1, n)


class _Viterbi:
    """Viterbi along new frames, fed one score row at a time. Keeps one int8 code per frame pair."""

    def __init__(self, n: int, m: int):
        self.codes = np.zeros((n, m), dtype=np.int8)
        self.jump_from = np.zeros(n, dtype=np.int64)
        self.insert_from_matched = np.zeros(n, dtype=bool)
        self.options = np.empty((5, m))
        self.cols = np.arange(m)
        self.i = 0
        self.prev = None
        self.prev_insert = INSERT_SCORE

    def feed(self, row: np.ndarray) -> None:
        i, prev, options = self.i, self.prev, self.options
        self.i += 1
        if i == 0:
            self.prev = row.astype(np.float64)
            return
        best = int(np.argmax(prev))
        options[_DIAG, 0] = -np.inf
        options[_DIAG, 1:] = prev[:-1]
        options[_SAME] = prev - JITTER_COST
        options[_SKIP, :2] = -np.inf
        options[_SKIP, 2:] = prev[:-2] - JITTER_COST
        options[_JUMP] = prev[best] - JUMP_COST
        options[_FROM_INSERT] = self.prev_insert - SWITCH_COST
        choice = np.argmax(options, axis=0)
        self.codes[i] = choice
        self.jump_from[i] = best
        cur = options[choice, self.cols] + row
        from_matched = prev[best] - SWITCH_COST
        self.insert_from_matched[i] = from_matched > self.prev_insert
        self.prev_insert = INSERT_SCORE + max(self.prev_insert, from_matched)
        self.prev = cur

    def path(self) -> np.ndarray:
        """Old frame per new frame, or -1 for unmatched."""
        n, prev = self.i, self.prev
        path = np.full(n, -1, dtype=np.int64)
        j = -1 if self.prev_insert >= prev.max() else int(np.argmax(prev))
        for i in range(n - 1, -1, -1):
            path[i] = j
            if i == 0:
                break
            if j < 0:
                j = int(self.jump_from[i]) if self.insert_from_matched[i] else -1
                continue
            code = self.codes[i, j]
            j = {_DIAG: j - 1, _SAME: j, _SKIP: j - 2, _JUMP: int(self.jump_from[i]),
                 _FROM_INSERT: -1}[code]
        return path


def best_path(score: np.ndarray) -> np.ndarray:
    """Viterbi along new frames. Returns old frame per new frame, or -1 for unmatched."""
    viterbi = _Viterbi(*score.shape)
    for row in score:
        viterbi.feed(row)
    return viterbi.path()


def runs_from_path(path: np.ndarray, min_frames: int = 3) -> list[Run]:
    """Split the path into runs of near-diagonal steps (old step 0..2)."""
    runs, start = [], None
    for i in range(len(path) + 1):
        continues = (start is not None and i < len(path) and path[i] >= 0
                     and 0 <= path[i] - path[i - 1] <= 2)
        if continues:
            continue
        if start is not None and i - start >= min_frames:
            idx = np.arange(start, i)
            runs.append(Run(start, i - 1, float(np.median(path[start:i] - idx))))
        start = i if i < len(path) and path[i] >= 0 else None
    return runs


def _line(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    """Least-squares y = a*x + b; returns a, b and the sum of squared residuals."""
    a, b = np.polyfit(x, y, 1)
    return float(a), float(b), float(np.sum((y - (a * x + b)) ** 2))


def _split_by_slope(x: np.ndarray, y: np.ndarray) -> list[tuple[int, int]]:
    """Index ranges [i, j) of the path that each follow one straight line (Lesson 1, spike 1)."""
    n = len(x)
    if n < 2 * MIN_SPLIT_FRAMES:
        return [(0, n)]
    a, b, _ = _line(x, y)
    if np.max(np.abs(y - (a * x + b))) <= SPLIT_RESIDUAL:
        return [(0, n)]
    best, cut = np.inf, None
    for k in range(MIN_SPLIT_FRAMES, n - MIN_SPLIT_FRAMES + 1, 2):
        sse = _line(x[:k], y[:k])[2] + _line(x[k:], y[k:])[2]
        if sse < best:
            best, cut = sse, k
    left, right = _split_by_slope(x[:cut], y[:cut]), _split_by_slope(x[cut:], y[cut:])
    return left + [(i + cut, j + cut) for i, j in right]


def _runs(path: np.ndarray, which: np.ndarray, ratios: np.ndarray) -> list[Run]:
    """Near-diagonal stretches of the path, split where the slope changes, each with a ratio."""
    out = []
    for run in runs_from_path(path):
        x = np.arange(run.new0, run.new1 + 1)
        y = path[x].astype(np.float64)
        for i, j in _split_by_slope(x, y):
            xs, ys = x[i:j], y[i:j]
            if len(xs) < 3:
                continue
            ratio = float(np.median(ratios[which[xs, path[xs]]]))
            if len(xs) >= FIT_FRAMES:
                fitted = _line(xs, ys)[0]
                if abs(fitted - ratio) < 0.05:
                    ratio = fitted
            out.append(Run(int(xs[0]), int(xs[-1]), float(np.median(ys - ratio * xs)), ratio))
    return out


def coarse_runs(new_frames: np.ndarray, old_frames: np.ndarray,
                variants: tuple[Variant, ...] = (), tile_rows: int = TILE_ROWS) -> list[Run]:
    """Runs of the New Mix that follow a line of the Old Mix, at same speed or any variant's.

    Works in tiles of ``tile_rows`` New Mix frames (D-053): only the path codes and the best
    variant per frame pair (one byte each) are kept for the whole New Mix x Old Mix grid.
    """
    if len(new_frames) == 0 or len(old_frames) == 0:
        return []
    n, m = len(new_frames), len(old_frames)
    which = np.zeros((n, m), dtype=np.int8)
    ratios = np.array([1.0] + [v.ratio for v in variants])
    folds = [(k, v, np.rint(np.arange(m) / v.ratio).astype(np.int64))
             for k, v in enumerate(variants, start=1) if len(v.frames)]
    viterbi = _Viterbi(n, m)
    for r0 in range(0, n, tile_rows):
        r1 = min(n, r0 + tile_rows)
        score = _smoothed_tile(new_frames, old_frames, r0, r1)
        for k, v, cols in folds:
            smoothed = _smoothed_tile(new_frames, v.frames, r0, r1)
            inside = cols < smoothed.shape[1]
            folded = smoothed[:, np.minimum(cols, smoothed.shape[1] - 1)]
            folded[:, ~inside] = -1.0
            better = folded > score
            np.copyto(score, folded, where=better)
            which[r0:r1][better] = k
        for row in score:
            viterbi.feed(row)
    return _runs(viterbi.path(), which, ratios)
