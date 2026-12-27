"""Music Map builder, same-speed edits, through the Engine seam only (SPEC "Testing Decisions").

Every case splices a known Old Mix into a New Mix, so the answer key is exact. Assertions are on
the Music Map alone: segments, Gaps, Edit Points and fraction found.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest
from synth import music

from audiosequencer.engine import ANALYSIS_RATE, LoadedAudio, build_music_map, load_audio

RATE = ANALYSIS_RATE
TOLERANCE_MS = 50.0


def audio(samples: np.ndarray) -> LoadedAudio:
    samples = np.asarray(samples, dtype=np.float32)
    return LoadedAudio(samples=samples, rate=RATE, length_ms=len(samples) * 1000.0 / RATE)


@dataclass(frozen=True)
class Piece:
    """Old Mix range [old0, old1) placed at new0 (seconds), or inserted new music if old0 is None."""

    new0: float
    new1: float
    old0: float | None


def splice(old: np.ndarray, items: list) -> tuple[np.ndarray, list[Piece]]:
    """Build a New Mix from ``items``: (old0, old1) ranges in seconds (None = end) or raw arrays."""
    parts, pieces, t = [], [], 0.0
    for item in items:
        if isinstance(item, np.ndarray):
            part, old0 = item, None
        else:
            a, b = item
            part, old0 = old[int(round(a * RATE)):None if b is None else int(round(b * RATE))], a
        parts.append(part)
        pieces.append(Piece(t, t + len(part) / RATE, old0))
        t += len(part) / RATE
    return np.concatenate(parts), pieces


PERFORMANCE_MIX = "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"


@pytest.fixture(scope="module",
                params=["generated", pytest.param("performance-mix", marks=pytest.mark.slow)])
def source(request) -> np.ndarray:
    """The Old Mix every synthetic case is cut from: generated music, and the real Performance
    Mix (spike 1's source) when the user's samples are present."""
    if request.param == "generated":
        return music(240.0, RATE, seed=2)
    return load_audio(request.getfixturevalue("samples_dir") / PERFORMANCE_MIX).samples


def assert_segments_match(music_map, pieces):
    matched = [p for p in pieces if p.old0 is not None]
    got = sorted(music_map.segments, key=lambda s: s.new.start_ms)
    assert len(got) == len(matched), [(s.new, s.old) for s in got]
    for seg, p in zip(got, matched):
        assert seg.new.start_ms == pytest.approx(p.new0 * 1000, abs=TOLERANCE_MS)
        assert seg.new.end_ms == pytest.approx(p.new1 * 1000, abs=TOLERANCE_MS)
        assert seg.old.start_ms == pytest.approx(p.old0 * 1000, abs=TOLERANCE_MS)
        assert seg.old.end_ms == pytest.approx((p.old0 + p.new1 - p.new0) * 1000, abs=TOLERANCE_MS)
        assert seg.speed_ratio == pytest.approx(1.0, abs=0.005)
        assert seg.confidence >= 0.6


def test_cut_section_is_mapped_around(source):
    new, pieces = splice(source, [(0, 90), (130, None)])
    music_map = build_music_map(audio(source), audio(new))
    assert_segments_match(music_map, pieces)


def test_reordered_sections_are_each_found(source):
    new, pieces = splice(source, [(0, 50), (140, 190), (90, 140), (50, 90), (190, None)])
    music_map = build_music_map(audio(source), audio(new))
    assert_segments_match(music_map, pieces)


def overlap_ms(span, lo_ms, hi_ms):
    return max(0.0, min(span.end_ms, hi_ms) - max(span.start_ms, lo_ms))


def test_inserted_new_music_is_reported_as_a_gap(source):
    inserted = music(8.0, RATE, seed=99)  # new music: matches nothing in the Old Mix
    new, pieces = splice(source, [(0, 100), inserted, (100, None)])
    music_map = build_music_map(audio(source), audio(new))
    assert_segments_match(music_map, pieces)
    covered = sum(overlap_ms(g.new, 100_000, 108_000) for g in music_map.gaps)
    assert covered >= 0.9 * 8000


def test_new_mix_starting_and_ending_inside_the_old_mix_is_offset(source):
    new, pieces = splice(source, [(37.5, 215)])
    music_map = build_music_map(audio(source), audio(new))
    assert_segments_match(music_map, pieces)


@pytest.mark.parametrize("lead_s, tail_s", [(6.0, 0.2), (0.15, 5.0)])
def test_segments_and_gaps_cover_the_whole_new_mix(source, lead_s, tail_s):
    """The placer takes the New Mix end from the Music Map, so nothing may be left uncovered."""
    lead, tail = music(lead_s, RATE, seed=98), music(tail_s, RATE, seed=97)
    new, _ = splice(source, [lead, (20, 200), tail])
    music_map = build_music_map(audio(source), audio(new))
    spans = sorted([s.new for s in music_map.segments] + [g.new for g in music_map.gaps],
                   key=lambda s: s.start_ms)
    assert spans[0].start_ms == 0.0
    reach = 0.0
    for span in spans:
        assert span.start_ms <= reach + 1e-6, f"hole before {span}"
        reach = max(reach, span.end_ms)
    assert reach == pytest.approx(len(new) * 1000.0 / RATE, abs=1e-6)


def test_edit_points_and_fraction_found_are_reported(source):
    new, _ = splice(source, [(0, 60), music(8.0, RATE, seed=99), (60, 100), (160, None)])
    music_map = build_music_map(audio(source), audio(new))
    points = [p.new_ms for p in music_map.edit_points]
    assert points == pytest.approx([60_000, 68_000, 108_000], abs=TOLERANCE_MS)
    old_s = len(source) / RATE  # 60 s of the Old Mix (100-160 s) is gone from the New Mix
    assert music_map.fraction_found == pytest.approx((old_s - 60) / old_s, abs=0.002)


def test_identical_mixes_have_no_edit_points_and_everything_found(source):
    music_map = build_music_map(audio(source), audio(source))
    assert len(music_map.segments) == 1 and music_map.gaps == () and music_map.edit_points == ()
    assert music_map.fraction_found == pytest.approx(1.0, abs=0.001)


def _downloads_file(name: str) -> Path:
    """Real-pair audio kept outside samples/ (AUDIOSEQ_EXTRA_AUDIO, default ~/Downloads)."""
    path = Path(os.environ.get("AUDIOSEQ_EXTRA_AUDIO") or Path.home() / "Downloads") / name
    if not path.is_file():
        pytest.skip(f"real-pair audio not found: {path}")
    return path


@pytest.mark.slow
def test_real_trim_632_to_553_is_one_segment_offset_46_81_s(samples_dir):
    """The user's real trim (RESEARCH §3). The old MP3 decodes to ~600 s; the answer is on that."""
    old = load_audio(_downloads_file("UTDRaftaar_PerformanceMix_2026.mp3"))
    new = load_audio(samples_dir / PERFORMANCE_MIX)
    began = time.monotonic()
    music_map = build_music_map(old, new)
    assert time.monotonic() - began < 60
    assert len(music_map.segments) == 1 and music_map.gaps == ()
    seg = music_map.segments[0]
    assert seg.old.start_ms == pytest.approx(46_810, abs=TOLERANCE_MS)
    assert seg.new.start_ms == 0.0 and seg.new.end_ms == pytest.approx(new.length_ms, abs=1e-6)
    assert seg.speed_ratio == pytest.approx(1.0, abs=0.005) and seg.confidence >= 0.6


def test_a_very_short_new_mix_is_mapped_without_failing():
    # Half a second is shorter than the onset detrend window; it must still map, not crash.
    old = music(20.0, RATE, seed=7)
    music_map = build_music_map(audio(old), audio(old[:RATE // 2]))
    reach = max(s.end_ms for s in [*(m.new for m in music_map.segments),
                                   *(g.new for g in music_map.gaps)])
    assert reach == pytest.approx(500.0, abs=1e-6)
