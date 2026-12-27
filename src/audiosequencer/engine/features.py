"""Audio features for matching: log-mel frames and an onset envelope (numpy only, ADR 0002).

Feature choice is internal (D-050): log-mel is what spike 1 passed with.
Frame ``k`` of any feature is centred on sample ``k * hop`` (the signal is padded by half a window).
"""
from __future__ import annotations

import numpy as np

N_MELS = 64
FMIN_HZ = 40.0
FMAX_HZ = 10000.0
_CHUNK_FRAMES = 4096


def _hz_to_mel(f):
    return 2595.0 * np.log10(1.0 + np.asarray(f) / 700.0)


def _mel_to_hz(m):
    return 700.0 * (10.0 ** (np.asarray(m) / 2595.0) - 1.0)


def mel_filterbank(rate: int, n_fft: int) -> np.ndarray:
    """Triangular mel filters, shape (N_MELS, n_fft // 2 + 1)."""
    freqs = np.arange(n_fft // 2 + 1) * rate / n_fft
    edges = _mel_to_hz(np.linspace(_hz_to_mel(FMIN_HZ), _hz_to_mel(FMAX_HZ), N_MELS + 2))
    lo, mid, hi = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    up = (freqs[None, :] - lo) / (mid - lo)
    down = (hi - freqs[None, :]) / (hi - mid)
    return np.maximum(0.0, np.minimum(up, down)).astype(np.float32)


def log_mel(samples: np.ndarray, rate: int, n_fft: int, hop: int) -> np.ndarray:
    """Log-mel frames, shape (frames, N_MELS), frame k centred on sample k * hop."""
    x = np.pad(np.asarray(samples, dtype=np.float32), (n_fft // 2, n_fft // 2))
    n_frames = 1 + (len(x) - n_fft) // hop if len(x) >= n_fft else 0
    window = np.hanning(n_fft).astype(np.float32)
    bank = mel_filterbank(rate, n_fft)
    frames = np.lib.stride_tricks.sliding_window_view(x, n_fft)[::hop][:n_frames]
    out = np.empty((n_frames, N_MELS), dtype=np.float32)
    for c in range(0, n_frames, _CHUNK_FRAMES):
        spec = np.fft.rfft(frames[c:c + _CHUNK_FRAMES] * window, axis=1)
        power = (spec.real ** 2 + spec.imag ** 2).astype(np.float32)
        out[c:c + _CHUNK_FRAMES] = np.log1p(1000.0 * (power @ bank.T))
    return out


def band_stats(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per-band mean and spread over both mixes together."""
    both = np.concatenate([a, b])
    return both.mean(axis=0), both.std(axis=0) + 1e-6


def normalise_frames(x: np.ndarray, stats: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
    """Standardise bands with ``stats``, then make each frame zero-mean and unit-length."""
    z = (x - stats[0]) / stats[1]
    z -= z.mean(axis=1, keepdims=True)
    return (z / (np.linalg.norm(z, axis=1, keepdims=True) + 1e-6)).astype(np.float32)


def normalise_pair(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Standardise bands over both mixes together, then make each frame zero-mean and unit-length,
    so a dot product of two frames is their cosine similarity."""
    stats = band_stats(a, b)
    return normalise_frames(a, stats), normalise_frames(b, stats)


def onset_envelope(mel: np.ndarray, detrend_frames: int = 64) -> np.ndarray:
    """Positive spectral flux of log-mel frames minus its moving average (one value per frame)."""
    flux = np.zeros(len(mel), dtype=np.float32)
    if len(mel) > 1:
        flux[1:] = np.maximum(0.0, np.diff(mel, axis=0)).sum(axis=1)
    width = max(1, min(detrend_frames, len(flux)))  # "same" returns the longer input's length
    trend = np.convolve(flux, np.ones(width) / width, mode="same")
    return (flux - trend).astype(np.float32)
