"""Audio loading: decode to mono at the analysis rate, plus the exact length (D-045, D-013)."""
from __future__ import annotations

from dataclasses import dataclass
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf

from audiosequencer.engine.resample import resample_poly
from audiosequencer.refusals import AudioUnreadable, UnsupportedAudioFormat

ANALYSIS_RATE = 22050
"""Sample rate (Hz) of every ``LoadedAudio.samples``."""

SUPPORTED_SUFFIXES = (".wav", ".mp3", ".flac", ".ogg")


@dataclass(frozen=True, eq=False)
class LoadedAudio:
    """A decoded audio file.

    ``samples``: mono float32 at ``rate`` (always ``ANALYSIS_RATE``).
    ``length_ms``: the file's exact length in milliseconds, from its own frame count and rate
    (not from the resampled signal and not rounded).
    """

    samples: np.ndarray
    rate: int
    length_ms: float


def load_audio(path: str | Path) -> LoadedAudio:
    """Decode ``path`` to mono at ``ANALYSIS_RATE``.

    Raises ``UnsupportedAudioFormat`` for anything but WAV, MP3, FLAC or OGG, and
    ``AudioUnreadable`` for a missing or undecodable file.
    """
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise UnsupportedAudioFormat(
            f'"{path.name}" is not a supported audio format. '
            "Please convert to WAV or MP3 and try again.")
    if not path.is_file():
        raise AudioUnreadable(f"The audio file could not be found: {path}")
    try:
        data, file_rate = sf.read(str(path), dtype="float32", always_2d=True)
    except (sf.LibsndfileError, RuntimeError, ValueError):
        raise AudioUnreadable(
            f'"{path.name}" could not be read as audio. It may be damaged; '
            "try exporting it again as WAV or MP3.") from None
    if len(data) == 0:
        raise AudioUnreadable(f'"{path.name}" contains no audio.')

    mono = data.mean(axis=1)
    g = gcd(ANALYSIS_RATE, file_rate)
    samples = resample_poly(mono, ANALYSIS_RATE // g, file_rate // g).astype(np.float32)
    return LoadedAudio(samples=samples, rate=ANALYSIS_RATE, length_ms=len(data) * 1000.0 / file_rate)
