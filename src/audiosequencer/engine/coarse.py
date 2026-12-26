"""Coarse alignment: cross-similarity, diagonal enhancement and a dynamic program along the New Mix.

Output is a list of runs: stretches of New Mix frames that follow one Old Mix diagonal.
Only same-speed (slope 1) diagonals are searched for now; speed variants (#6) add more
similarity matrices, each with its own nominal ratio.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SMOOTH_FRAMES = 16      # diagonal smoothing length (~1.5 s at the coarse hop)
INSERT_SCORE = 0.55     # a frame must beat this similarity to count as matched
JITTER_COST = 0.08      # old step of 0 or 2 frames instead of 1
JUMP_COST = 1.5         # jump to anywhere else in the Old Mix
SWITCH_COST = 0.75      # entering or leaving unmatched (inserted) music

_DIAG, _SAME, _SKIP, _JUMP, _FROM_INSERT = range(5)


@dataclass(frozen=True)
class Run:
    """New frames [new0, new1] (inclusive) following old frame = new frame + offset (frames)."""

    new0: int
    new1: int
    offset_frames: float
    ratio: float = 1.0


def smooth_diagonals(sim: np.ndarray, length: int = SMOOTH_FRAMES) -> np.ndarray:
    """Max of forward and backward slope-1 moving means, so edges are not smeared one way."""
    n, m = sim.shape
    fwd = np.zeros((n, m), dtype=np.float32)
    bwd = np.zeros((n, m), dtype=np.float32)
    for k in range(length):
        fwd[:n - k, :m - k] += sim[k:, k:]
        bwd[k:, k:] += sim[:n - k, :m - k]
    i, j = np.arange(n)[:, None], np.arange(m)[None, :]
    fwd /= np.minimum(np.minimum(n - i, m - j), length).astype(np.float32)
    bwd /= np.minimum(np.minimum(i + 1, j + 1), length).astype(np.float32)
    return np.maximum(fwd, bwd, out=fwd)


def best_path(score: np.ndarray) -> np.ndarray:
    """Viterbi along new frames. Returns old frame per new frame, or -1 for unmatched."""
    n, m = score.shape
    codes = np.zeros((n, m), dtype=np.int8)
    jump_from = np.zeros(n, dtype=np.int64)
    insert_from_matched = np.zeros(n, dtype=bool)
    prev = score[0].astype(np.float64)
    prev_insert = INSERT_SCORE
    options = np.empty((5, m))
    for i in range(1, n):
        best = int(np.argmax(prev))
        options[_DIAG, 0] = -np.inf
        options[_DIAG, 1:] = prev[:-1]
        options[_SAME] = prev - JITTER_COST
        options[_SKIP, :2] = -np.inf
        options[_SKIP, 2:] = prev[:-2] - JITTER_COST
        options[_JUMP] = prev[best] - JUMP_COST
        options[_FROM_INSERT] = prev_insert - SWITCH_COST
        choice = np.argmax(options, axis=0)
        codes[i] = choice
        jump_from[i] = best
        cur = options[choice, np.arange(m)] + score[i]
        from_matched = prev[best] - SWITCH_COST
        insert_from_matched[i] = from_matched > prev_insert
        prev_insert = INSERT_SCORE + max(prev_insert, from_matched)
        prev = cur

    path = np.full(n, -1, dtype=np.int64)
    j = -1 if prev_insert >= prev.max() else int(np.argmax(prev))
    for i in range(n - 1, -1, -1):
        path[i] = j
        if i == 0:
            break
        if j < 0:
            j = int(jump_from[i]) if insert_from_matched[i] else -1
            continue
        code = codes[i, j]
        j = {_DIAG: j - 1, _SAME: j, _SKIP: j - 2, _JUMP: int(jump_from[i]), _FROM_INSERT: -1}[code]
    return path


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


def coarse_runs(new_frames: np.ndarray, old_frames: np.ndarray) -> list[Run]:
    """Runs of the New Mix that follow a same-speed diagonal of the Old Mix."""
    if len(new_frames) == 0 or len(old_frames) == 0:
        return []
    sim = new_frames @ old_frames.T
    return runs_from_path(best_path(smooth_diagonals(sim)))
