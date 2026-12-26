"""Synthetic audio for tests, so no test needs files from ``samples/``."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

FORMATS = {".wav": ("WAV", "PCM_16"), ".flac": ("FLAC", "PCM_16"),
           ".ogg": ("OGG", "VORBIS"), ".mp3": ("MP3", "MPEG_LAYER_III")}


def tone(frames: int, rate: int, channels: int = 1, freq: float = 440.0, seed: int = 0) -> np.ndarray:
    """A tone plus a little noise, shape (frames, channels), each channel distinct."""
    t = np.arange(frames) / rate
    rng = np.random.default_rng(seed)
    cols = [0.4 * np.sin(2 * np.pi * freq * (c + 1) * t) + 0.05 * rng.standard_normal(frames)
            for c in range(channels)]
    return np.stack(cols, axis=1).astype(np.float32)


def write_audio(path: Path, frames: int, rate: int = 44100, channels: int = 2) -> Path:
    """Write ``frames`` frames of synthetic audio in the format given by ``path``'s suffix."""
    fmt, subtype = FORMATS[path.suffix.lower()]
    sf.write(str(path), tone(frames, rate, channels), rate, format=fmt, subtype=subtype)
    return path


def music(seconds: float, rate: int = 22050, seed: int = 0) -> np.ndarray:
    """Seeded, non-repeating "music": random notes and drum hits at irregular times, mono float32.

    Loudness, register and timbre vary from event to event, so every stretch of a second or two
    sounds unlike any other and any match the engine finds is a real one.
    """
    rng = np.random.default_rng(seed)
    n = int(round(seconds * rate))
    out = np.zeros(n + rate, dtype=np.float64)
    t = 0.0
    register = 0
    while t < seconds:
        start = int(t * rate)
        m = int(rng.uniform(0.15, 0.8) * rate)
        tt = np.arange(m) / rate
        gain = rng.uniform(0.1, 1.0) ** 2
        if rng.random() < 0.08:
            register = int(rng.integers(0, 4)) * 12
        if rng.random() < 0.25:  # drum: noise burst through a random band
            k = int(rng.integers(1, 24))
            burst = np.convolve(rng.standard_normal(m), np.ones(k) / k, mode="same")
            if rng.random() < 0.5:
                burst = np.diff(burst, prepend=0.0) * 4
            out[start:start + m] += gain * burst * np.exp(-tt * rng.uniform(10, 40))
        else:  # note or chord with random harmonics
            env = np.exp(-tt * rng.uniform(1.0, 8.0)) * np.minimum(1.0, tt * rng.uniform(30, 300))
            for _ in range(int(rng.integers(1, 4))):
                f0 = 55.0 * 2 ** ((register + rng.integers(0, 24)) / 12 + rng.normal(0, 0.003))
                note = sum(rng.uniform(0.0, 1.0) ** 2 / h * np.sin(2 * np.pi * f0 * h * tt)
                           for h in range(1, 9) if f0 * h < rate / 2)
                out[start:start + m] += gain * env * note
        t += rng.exponential(0.15)
    out = out[:n]
    return (0.8 * out / np.max(np.abs(out))).astype(np.float32)


def speed_up(samples: np.ndarray, ratio: float, keep_pitch: bool) -> np.ndarray:
    """Play ``samples`` ``ratio`` times as fast (ratio = old duration / new duration).

    Pitch kept: WSOLA time stretch (numpy only, D-051). Pitch not kept: plain resampling, which
    shifts pitch with speed like a DJ's pitch fader.
    """
    from fractions import Fraction

    from scipy.signal import resample_poly

    x = np.asarray(samples, dtype=np.float64)
    if not keep_pitch:
        f = Fraction(1.0 / ratio).limit_denominator(1000)
        return resample_poly(x, f.numerator, f.denominator).astype(np.float32)
    size, hop, tol = 1024, 512, 256
    window = np.hanning(size + 1)[:size]  # periodic Hann: 50% overlaps sum to one
    n_out = int(len(x) / ratio)
    out = np.zeros(n_out + size)
    x = np.pad(x, (tol, size + tol))
    prev = None
    for k in range(n_out // hop + 1):
        nominal = int(round(k * hop * ratio)) + tol
        if prev is None:
            pos = nominal
        else:  # pick the offset whose frame best continues the previous one
            target = x[prev + hop:prev + hop + size]
            lo = max(0, nominal - tol)
            region = x[lo:nominal + tol + size]
            if len(region) < size + 1:
                pos = nominal
            else:
                corr = np.correlate(region, target, mode="valid")
                pos = lo + int(np.argmax(corr))
        frame = x[pos:pos + size]
        if len(frame) < size:
            break
        out[k * hop:k * hop + size] += window * frame
        prev = pos
    return out[:n_out].astype(np.float32)
