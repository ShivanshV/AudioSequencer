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
