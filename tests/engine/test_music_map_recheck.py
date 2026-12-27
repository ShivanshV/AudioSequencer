"""Music Map builder: no segment reaches the Music Map without passing the fine-window check.

Edge refinement can reopen a span after its check; the builder re-checks the final spans a few
rounds. A refinement that keeps producing an unverified piece must still never let it through.
"""
from __future__ import annotations

import numpy as np
from synth import music

from audiosequencer.engine import ANALYSIS_RATE, LoadedAudio, build_music_map
from audiosequencer.engine import music_map

RATE = ANALYSIS_RATE


def audio(samples: np.ndarray) -> LoadedAudio:
    samples = np.asarray(samples, dtype=np.float32)
    return LoadedAudio(samples=samples, rate=RATE, length_ms=len(samples) * 1000.0 / RATE)


def test_a_piece_refinement_keeps_reopening_is_checked_before_it_becomes_a_segment(monkeypatch):
    old = music(40.0, RATE, seed=7)
    inserted = music(5.0, RATE, seed=99)
    new = np.concatenate([old[:15 * RATE], inserted, old[20 * RATE:]])
    # Fault injection: every refinement brings back a piece mapping the inserted music onto
    # unrelated old music (offset +10 s). It fails the check every round, so the rounds run out.
    real_refine = music_map._refine_edges
    bogus = music_map._Piece(start=15500.0, end=19500.0, offset=10000.0)

    def reopening_refine(pieces, fine, new_ms):
        refined = [p for p in real_refine(pieces, fine, new_ms)
                   if p.end <= bogus.start or p.start >= bogus.end]
        return sorted(refined + [bogus], key=lambda p: p.start)

    monkeypatch.setattr(music_map, "_refine_edges", reopening_refine)
    result = build_music_map(audio(old), audio(new))
    for s in result.segments:
        assert s.new.end_ms <= 16000.0 or s.new.start_ms >= 19000.0, result.segments
