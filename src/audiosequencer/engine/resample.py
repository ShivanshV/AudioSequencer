"""Polyphase resampling in numpy: ``scipy.signal.resample_poly``'s filter and alignment, without
scipy, whose Windows build alone would put the app over 150 MB (D-041, D-056).
"""
from __future__ import annotations

from math import gcd

import numpy as np

KAISER_BETA = 5.0
"""scipy's default window for ``resample_poly``: ("kaiser", 5.0)."""

HALF_LEN_PER_RATE = 10
"""Filter half-length in taps per unit of max(up, down), as in scipy."""

ROWS_PER_CHUNK = 1 << 16
"""Outputs computed at once per phase, which bounds the memory used to about 50 MB."""


def resample_poly(x: np.ndarray, up: int, down: int) -> np.ndarray:
    """``x`` resampled by ``up / down`` with a Kaiser-windowed low-pass FIR (float64).

    Same filter, output length and alignment as ``scipy.signal.resample_poly(x, up, down)``
    with its defaults (zero padding at both ends).
    """
    x = np.asarray(x, dtype=np.float64)
    g = gcd(up, down)
    up, down = up // g, down // g
    if up == down == 1:
        return x.copy()
    n_in = len(x)
    n_out = n_in * up // down + bool(n_in * up % down)
    h, n_pre_remove = _filter(n_in, up, down, n_out)
    # Upsampling inserts up - 1 zeros between samples, so each output uses every up-th tap,
    # starting at its phase: pad the filter to whole phases of `taps` taps each.
    taps = -(-len(h) // up)
    phases = np.zeros(taps * up)
    phases[:len(h)] = h
    phases = phases.reshape(taps, up).T[:, ::-1]  # phases[p] reversed, ready for a dot product
    t = (np.arange(n_out, dtype=np.int64) + n_pre_remove) * down  # upsampled-signal times
    last = int(t[-1] // up) if n_out else 0
    xp = np.zeros(taps - 1 + max(n_in, last + 1))
    xp[taps - 1:taps - 1 + n_in] = x
    windows = np.lib.stride_tricks.sliding_window_view(xp, taps)  # windows[i] ends at x[i]
    y = np.empty(n_out)
    for first in range(min(up, n_out)):  # outputs up apart share a phase; their x is down apart
        p, i0 = int(t[first] % up), int(t[first] // up)
        count = len(range(first, n_out, up))
        out = np.empty(count)
        for start in range(0, count, ROWS_PER_CHUNK):
            stop = min(count, start + ROWS_PER_CHUNK)
            block = windows[i0 + start * down:i0 + (stop - 1) * down + 1:down]
            out[start:stop] = block @ phases[p]
        y[first::up] = out
    return y


def _filter(n_in: int, up: int, down: int, n_out: int) -> tuple[np.ndarray, int]:
    """The anti-aliasing filter, zero-padded as scipy pads it, and how many outputs to skip."""
    max_rate = max(up, down)
    half_len = HALF_LEN_PER_RATE * max_rate
    n = np.arange(2 * half_len + 1) - half_len
    cutoff = 1.0 / max_rate
    h = cutoff * np.sinc(cutoff * n) * np.kaiser(2 * half_len + 1, KAISER_BETA)
    h *= up / h.sum()
    n_pre_pad = down - half_len % down
    n_pre_remove = (half_len + n_pre_pad) // down
    n_post_pad = 0
    while _upfirdn_len(len(h) + n_pre_pad + n_post_pad, n_in, up, down) < n_out + n_pre_remove:
        n_post_pad += 1
    return np.concatenate([np.zeros(n_pre_pad), h, np.zeros(n_post_pad)]), n_pre_remove


def _upfirdn_len(len_h: int, n_in: int, up: int, down: int) -> int:
    return ((n_in - 1) * up + len_h - 1) // down + 1

