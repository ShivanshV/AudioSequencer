"""Music Map builder, speed changes (D-043), through the Engine seam only.

New Mixes are spliced from a known Old Mix with some sections played faster or slower, with pitch
kept (time stretch) or not (resampling). Within ±10% the section must be found with its speed
ratio; beyond 10% it must be reported as unmatched music.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest
from synth import music, speed_up

from audiosequencer.engine import ANALYSIS_RATE, LoadedAudio, build_music_map, load_audio

RATE = ANALYSIS_RATE
PERFORMANCE_MIX = "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"


def audio(samples: np.ndarray) -> LoadedAudio:
    samples = np.asarray(samples, dtype=np.float32)
    return LoadedAudio(samples=samples, rate=RATE, length_ms=len(samples) * 1000.0 / RATE)


@dataclass(frozen=True)
class Sped:
    """Old Mix range [old0, old1) seconds, played ``ratio`` times as fast."""

    old0: float
    old1: float
    ratio: float
    keep_pitch: bool


@dataclass(frozen=True)
class Piece:
    new0: float
    new1: float
    old0: float
    ratio: float


def splice(old: np.ndarray, items: list) -> tuple[np.ndarray, list[Piece]]:
    """New Mix from (old0, old1) ranges (None = end) and ``Sped`` ranges; answer key in seconds."""
    parts, pieces, t = [], [], 0.0
    for item in items:
        if isinstance(item, Sped):
            a, ratio = item.old0, item.ratio
            raw = old[int(round(item.old0 * RATE)):int(round(item.old1 * RATE))]
            part = speed_up(raw, ratio, item.keep_pitch)
        else:
            a, b = item
            ratio = 1.0
            part = old[int(round(a * RATE)):None if b is None else int(round(b * RATE))]
        parts.append(part)
        pieces.append(Piece(t, t + len(part) / RATE, a, ratio))
        t += len(part) / RATE
    return np.concatenate(parts), pieces


@pytest.fixture(scope="module", params=["generated", "performance-mix"])
def source(request) -> np.ndarray:
    if request.param == "generated":
        return music(240.0, RATE, seed=2)
    return load_audio(request.getfixturevalue("samples_dir") / PERFORMANCE_MIX).samples


def covering(music_map, new_s: float):
    hits = [s for s in music_map.segments if s.new.start_ms <= new_s * 1000 < s.new.end_ms]
    assert hits, f"no segment covers new {new_s:.2f} s: {[(s.new, s.speed_ratio) for s in music_map.segments]}"
    return hits[0]


@pytest.mark.parametrize("ratio, keep_pitch", [
    (1.05, True), (1.05, False), (0.95, True), (0.95, False),
    (1.095, False), (0.905, True)],  # near the ±10% limit (D-043)
    ids=["1.05-pitch-kept", "1.05-pitch-not-kept", "0.95-pitch-kept", "0.95-pitch-not-kept",
         "1.095-pitch-not-kept", "0.905-pitch-kept"])
def test_section_sped_within_10_percent_is_found_with_its_speed_ratio(source, ratio, keep_pitch):
    new, pieces = splice(source, [(0, 100), Sped(100, 150, ratio, keep_pitch), (150, None)])
    music_map = build_music_map(audio(source), audio(new))
    sped = pieces[1]
    seg = covering(music_map, (sped.new0 + sped.new1) / 2)
    assert seg.speed_ratio == pytest.approx(ratio, rel=0.005)
    assert seg.confidence >= 0.6
    mid_old = seg.old.start_ms + (sped.new0 * 1000 + 20_000 - seg.new.start_ms) * seg.speed_ratio
    assert mid_old == pytest.approx((sped.old0 + 20 * ratio) * 1000, abs=50)
    for p in (pieces[0], pieces[2]):
        assert covering(music_map, (p.new0 + p.new1) / 2).speed_ratio == pytest.approx(1.0, abs=0.005)


def overlap_ms(span, lo_ms, hi_ms):
    return max(0.0, min(span.end_ms, hi_ms) - max(span.start_ms, lo_ms))


@pytest.mark.parametrize("keep_pitch", [True, False], ids=["pitch-kept", "pitch-not-kept"])
@pytest.mark.parametrize("ratio", [1.15, 0.85])
def test_section_sped_beyond_10_percent_is_unmatched(source, ratio, keep_pitch):
    new, pieces = splice(source, [(0, 100), Sped(100, 150, ratio, keep_pitch), (150, None)])
    music_map = build_music_map(audio(source), audio(new))
    lo, hi = pieces[1].new0 * 1000, pieces[1].new1 * 1000
    for seg in music_map.segments:  # nothing may stretch a segment over the sped section
        assert overlap_ms(seg.new, lo, hi) <= 1000, (seg.new, seg.speed_ratio)
    gap = sum(overlap_ms(g.new, lo, hi) for g in music_map.gaps)
    assert gap >= 0.9 * (hi - lo)
    for p in (pieces[0], pieces[2]):
        assert covering(music_map, (p.new0 + p.new1) / 2).speed_ratio == pytest.approx(1.0, abs=0.005)


@pytest.mark.parametrize("keep_pitch", [True, False], ids=["pitch-kept", "pitch-not-kept"])
def test_short_speed_changed_segment_is_low_confidence(source, keep_pitch):
    """A 3 s section moved and sped up: found, but its Cues must be Flagged (D-052)."""
    new, pieces = splice(source, [(0, 100), Sped(160, 163.15, 1.05, keep_pitch), (100, None)])
    music_map = build_music_map(audio(source), audio(new))
    short = pieces[1]
    seg = covering(music_map, (short.new0 + short.new1) / 2)
    assert seg.speed_ratio != pytest.approx(1.0, abs=0.01)
    assert seg.confidence < 0.6
