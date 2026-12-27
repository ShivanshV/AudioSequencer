"""Coarse matcher: results do not depend on how the work is tiled, and memory stays near n x m bytes."""
import tracemalloc

import numpy as np

from audiosequencer.engine.coarse import Variant, coarse_runs


def _frames(n: int, seed: int) -> np.ndarray:
    x = np.random.default_rng(seed).standard_normal((n, 32)).astype(np.float32)
    # neighbouring frames alike, as in real music, so diagonals stand out after smoothing
    x = (x + np.roll(x, 1, axis=0) + np.roll(x, 2, axis=0)) / 3
    x -= x.mean(axis=1, keepdims=True)
    return (x / np.linalg.norm(x, axis=1, keepdims=True)).astype(np.float32)


def _pair(n: int) -> tuple[np.ndarray, np.ndarray, tuple[Variant, ...]]:
    """Old Mix frames; a New Mix with sections moved, some new music, and a sped-up section."""
    old = _frames(n, seed=1)
    q = n // 4
    pos = np.arange(0.0, q - 1, 1.05)
    fast = old[np.floor(pos).astype(np.int64) + 2 * q]
    new = np.concatenate([old[q:2 * q], _frames(q // 2, seed=2), old[:q], fast, old[3 * q:]])
    variants = (Variant(1.05, old[np.floor(np.arange(0.0, n - 1, 1.05)).astype(np.int64)]),
                Variant(0.95, old[np.floor(np.arange(0.0, n - 1, 0.95)).astype(np.int64)]))
    return new, old, variants


def test_runs_do_not_depend_on_the_tile_size():
    new, old, variants = _pair(800)
    whole = coarse_runs(new, old, variants, tile_rows=10 ** 6)
    assert len(whole) >= 4
    for tile_rows in (1, 7, 100):
        assert coarse_runs(new, old, variants, tile_rows=tile_rows) == whole


def test_finds_the_moved_and_sped_up_sections():
    new, old, variants = _pair(800)
    runs = coarse_runs(new, old, variants)
    # old frames 0..199 moved to new 300..499, at same speed
    assert any(r.new0 <= 305 and r.new1 >= 495 and abs(r.offset_frames + 300) < 2 and abs(r.ratio - 1) < 0.01
               for r in runs)
    assert any(abs(r.ratio - 1.05) < 0.01 for r in runs)


def test_peak_memory_is_a_few_bytes_per_frame_pair():
    new, old, variants = _pair(3000)
    n, m = len(new), len(old)
    tracemalloc.start()
    coarse_runs(new, old, variants, tile_rows=32)  # small tiles, so the n x m part dominates
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    # two n x m int8 matrices (path codes, best variant) plus row tiles; the full float32 score
    # matrix alone would be 4 bytes per pair
    assert peak < 3 * n * m
