"""Engine acceptance suite (M1): spike 1's cases against the approved criteria (D-009).

Everything goes through the Engine seam: an audio pair and format-free Cues in, a Music Map and one
Cue outcome per Cue out. Each synthetic case splices a known Old Mix into a New Mix, so every Cue
has an exact answer. Spike times are for the 553 s Performance Mix; on the shorter generated source
they are scaled to its length (inserted, moved and crossfaded lengths are not scaled).
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest
from synth import music, speed_up

from audiosequencer.engine import (ANALYSIS_RATE, Cue, LoadedAudio, Outcome, Span, build_music_map,
                                  load_audio, place_cues)

pytestmark = pytest.mark.slow

RATE = ANALYSIS_RATE
PERFORMANCE_MIX = "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"
JHALAK = "Raftaar Jhalak Backdrop.wav"
SPIKE_SOURCE_S = 553.24
GENERATED_S = 300.0


def audio(samples: np.ndarray) -> LoadedAudio:
    samples = np.asarray(samples, dtype=np.float32)
    return LoadedAudio(samples=samples, rate=RATE, length_ms=len(samples) * 1000.0 / RATE)


# --- Case description (old coordinates, seconds) -------------------------------------------------

@dataclass(frozen=True)
class Keep:
    """Old Mix [old0, old1) (old1 None = to the end), optionally sped up, optionally crossfaded in."""

    old0: float
    old1: float | None
    ratio: float = 1.0
    keep_pitch: bool = True
    xfade: float = 0.0


@dataclass(frozen=True)
class Insert:
    """New music that matches nothing in the Old Mix."""

    seconds: float


@dataclass(frozen=True)
class Truth:
    new0: float
    old0: float
    old1: float
    ratio: float
    findable: bool  # False beyond ±10% (D-043): the engine must report that music as unmatched


@dataclass(frozen=True)
class Case:
    old: tuple[tuple[float, float | None], ...]  # Old Mix = these source ranges, concatenated
    new: tuple  # Keep / Insert items in Old Mix coordinates
    repeated: tuple[tuple[float, float], ...] = ()  # old ranges that sound identical elsewhere


def cases(k: float) -> dict[str, Case]:
    """Spike 1's cases plus beyond-10%, with spike times scaled by ``k``."""
    s = lambda t: round(t * k, 2)  # noqa: E731
    whole = ((0.0, None),)
    return {
        "cut": Case(whole, (Keep(0, s(120)), Keep(s(160), None))),
        "swap": Case(whole, (Keep(0, s(100)), Keep(s(250), s(330)), Keep(s(180), s(250)),
                             Keep(s(100), s(180)), Keep(s(330), None))),
        "insert": Case(whole, (Keep(0, s(200)), Insert(8.0), Keep(s(200), None))),
        "speed-pitch-kept": Case(whole, (Keep(0, s(200)), Keep(s(200), s(260), 1.05, True),
                                         Keep(s(260), None))),
        "speed-pitch-not-kept": Case(whole, (Keep(0, s(200)), Keep(s(200), s(260), 1.05, False),
                                             Keep(s(260), None))),
        "crossfade": Case(whole, (Keep(0, s(120)), Keep(s(160), None, xfade=0.5))),
        "short-move": Case(whole, (Keep(0, s(300)), Keep(s(400), s(400) + 3), Keep(s(300), s(400)),
                                   Keep(s(400) + 3, None))),
        # Old Mix with a 50 s repeat built in: old 150-200 == old 250-300; new drops old 250-300.
        "repeat-resolvable": Case(((0, s(250)), (s(150), s(200)), (s(250), None)),
                                  (Keep(0, s(250)), Keep(s(300), None)),
                                  repeated=((s(150), s(200)), (s(250), s(300)))),
        # old 150-200 == old 200-250, one copy deleted: same audio, opposite answers (criterion 6).
        "repeat-second-deleted": Case(((0, s(200)), (s(150), s(200)), (s(200), None)),
                                      (Keep(0, s(200)), Keep(s(250), None)),
                                      repeated=((s(150), s(250)),)),
        "repeat-first-deleted": Case(((0, s(200)), (s(150), s(200)), (s(200), None)),
                                     (Keep(0, s(150)), Keep(s(200), None)),
                                     repeated=((s(150), s(250)),)),
        "combined": Case(whole, (Keep(0, s(60)), Keep(s(90), s(150), xfade=0.5), Keep(s(300), s(350)),
                                 Keep(s(200), s(300)), Keep(s(150), s(200)), Insert(8.0),
                                 Keep(s(350), s(400), 1.04, True), Keep(s(400), None))),
        "beyond-10-pitch-kept": Case(whole, (Keep(0, s(200)), Keep(s(200), s(260), 1.15, True),
                                             Keep(s(260), None))),
        "beyond-10-pitch-not-kept": Case(whole, (Keep(0, s(200)), Keep(s(200), s(260), 1.15, False),
                                                 Keep(s(260), None))),
    }


CASE_NAMES = list(cases(1.0))
SPEED_CASES = ["speed-pitch-kept", "speed-pitch-not-kept", "combined"]
INSERT_CASES = ["insert", "combined"]
BEYOND_CASES = ["beyond-10-pitch-kept", "beyond-10-pitch-not-kept"]
REPEAT_KEYS = ["repeat-second-deleted", "repeat-first-deleted"]


# --- Building a case -----------------------------------------------------------------------------

def _range(x: np.ndarray, a: float, b: float | None) -> np.ndarray:
    return x[int(round(a * RATE)):None if b is None else int(round(b * RATE))]


def _crossfade_in(out: np.ndarray, part: np.ndarray, seconds: float) -> np.ndarray:
    """Equal-power crossfade: ``part`` starts ``seconds`` before ``out`` ends."""
    n = int(round(seconds * RATE))
    theta = np.linspace(0, np.pi / 2, n, dtype=np.float32)
    mixed = out[-n:] * np.cos(theta) + part[:n] * np.sin(theta)
    return np.concatenate([out[:-n], mixed, part[n:]])


@dataclass(frozen=True)
class Built:
    old_ms: float
    new: np.ndarray
    truths: tuple[Truth, ...]
    inserted: tuple[tuple[float, float], ...]  # new seconds
    sped: tuple[Truth, ...]


def build(case: Case, source: np.ndarray, k: float) -> tuple[np.ndarray, Built]:
    old = np.concatenate([_range(source, a, b) for a, b in case.old])
    old_s = len(old) / RATE
    inserted_music = _range(source, 400 * k, 400 * k + 8)[::-1]  # spike 1: reversed source audio
    out = np.zeros(0, dtype=np.float32)
    truths, inserted, sped = [], [], []
    for item in case.new:
        if isinstance(item, Insert):
            part = inserted_music[:int(round(item.seconds * RATE))].astype(np.float32)
            inserted.append((len(out) / RATE, (len(out) + len(part)) / RATE))
            out = np.concatenate([out, part])
            continue
        old1 = old_s if item.old1 is None else item.old1
        part = _range(old, item.old0, item.old1)
        if item.ratio != 1.0:
            part = speed_up(part, item.ratio, item.keep_pitch)
        new0 = len(out) / RATE - item.xfade
        truth = Truth(new0, item.old0, old1, item.ratio, abs(item.ratio - 1) <= 0.10)
        truths.append(truth)
        if item.ratio != 1.0:
            sped.append(truth)
        out = _crossfade_in(out, part, item.xfade) if item.xfade else np.concatenate([out, part])
    return old, Built(old_s * 1000, out, tuple(truths), tuple(inserted), tuple(sped))


def probe_cues(old_ms: float, seed: int = 7) -> list[Cue]:
    """Seeded Cues all over the Old Mix: irregular starts, durations from 0.1 s to 8 s."""
    rng = np.random.default_rng(seed)
    cues, t = [], 200.0
    while t < old_ms - 500:
        dur = float(np.clip(rng.exponential(1500.0), 100.0, 8000.0))
        cues.append(Cue(f"c{len(cues)}", round(t, 1), round(dur, 1)))
        t += rng.uniform(700.0, 2500.0)
    return cues


@dataclass(frozen=True)
class Check:
    cue: Cue
    outcome: object  # CueOutcome
    want: tuple[float, float] | None  # true new (start, end) ms; None = its music is gone
    crosses: bool
    clear: bool  # unambiguous: answer ok, > 0.5 s from every edit, off repeated music
    findable: bool  # False beyond ±10%: Cut is right; Moved only if it still lands within 50 ms


def truth_of(built: Built, case: Case, cue: Cue) -> tuple[tuple[float, float] | None, bool, bool, bool]:
    s, e = cue.start_ms / 1000, (cue.start_ms + cue.duration_ms) / 1000
    for p in built.truths:
        if p.old0 <= s < p.old1:
            want = ((p.new0 + (s - p.old0) / p.ratio) * 1000, (p.new0 + (e - p.old0) / p.ratio) * 1000)
            crosses = e > p.old1 + 0.05
            edits = {t for q in built.truths for t in (q.old0, q.old1)}
            clear = (p.findable and not crosses and all(abs(x - t) > 0.5 for t in edits for x in (s, e))
                     and not any(s < b and a < e for a, b in case.repeated))
            return want, crosses, clear, p.findable
    return None, False, False, True


def error_ms(c: Check) -> float:
    o = c.outcome
    return max(abs(o.start_ms - c.want[0]), abs(o.start_ms + o.duration_ms - c.want[1]))


# --- Sources and per-case results (each case's Music Map is built once per source) --------------

@pytest.fixture(scope="module", params=["generated", "performance-mix"])
def source(request) -> tuple[str, np.ndarray, float]:
    if request.param == "generated":
        return "generated", music(GENERATED_S, RATE, seed=2), GENERATED_S / SPIKE_SOURCE_S
    samples = load_audio(request.getfixturevalue("samples_dir") / PERFORMANCE_MIX).samples
    return "performance-mix", samples, len(samples) / RATE / SPIKE_SOURCE_S


_RESULTS: dict[tuple[str, str], tuple] = {}


def run(source, name):
    """The case's built audio, Music Map and per-Cue checks, computed once per source."""
    source_name, samples, k = source
    if (source_name, name) not in _RESULTS:
        case = cases(k)[name]
        old, built = build(case, samples, k)
        music_map = build_music_map(audio(old), audio(built.new))
        cues = probe_cues(built.old_ms)
        outcomes = place_cues(cues, (Span(0.0, built.old_ms),), music_map)
        checks = [Check(c, o, *truth_of(built, case, c)) for c, o in zip(cues, outcomes)]
        _RESULTS[source_name, name] = built, music_map, checks
    return _RESULTS[source_name, name]


def unflagged(checks):
    return [c for c in checks if c.outcome.outcome is not Outcome.FLAGGED]


# --- Criteria (D-009) ----------------------------------------------------------------------------

@pytest.mark.parametrize("name", CASE_NAMES)
def test_unflagged_cues_land_within_50_ms(source, name):
    """Criterion 1: at least 95% of unflagged Cues whose music survives are within ±50 ms."""
    _, _, checks = run(source, name)
    pool = [c for c in unflagged(checks) if c.want is not None and not c.crosses
            and (c.findable or c.outcome.outcome is Outcome.MOVED)]
    good = [c for c in pool if c.outcome.outcome is Outcome.MOVED and error_ms(c) <= 50]
    assert len(good) >= 0.95 * len(pool), [(c.cue, c.outcome, c.want) for c in pool if c not in good]


@pytest.mark.parametrize("name", CASE_NAMES)
def test_no_unflagged_cue_is_more_than_200_ms_off_or_misplaced(source, name):
    """Criterion 2: no Moved Cue is > 200 ms off, or Moved although its music is gone or it
    crosses an edit."""
    _, _, checks = run(source, name)
    bad = [(c.cue, c.outcome, c.want) for c in checks if c.outcome.outcome is Outcome.MOVED
           and (c.want is None or c.crosses or error_ms(c) > 200)]
    assert not bad


@pytest.mark.parametrize("name", CASE_NAMES)
def test_every_cut_cue_is_detected(source, name):
    """Criterion 3: every Cue whose music is gone is Cut or Flagged, never Moved. Beyond ±10% the
    music is reported as unmatched, so its Cues are Cut too, unless still within 50 ms (right at
    the edit, before the speed difference adds up)."""
    _, _, checks = run(source, name)
    gone = [c for c in checks if c.want is None or not c.findable]
    if name in ("cut", "crossfade", "combined") or name in BEYOND_CASES:
        assert any(c.outcome.outcome is Outcome.CUT for c in gone), "the case should cut some Cues"
    bad = [(c.cue, c.outcome) for c in gone if c.outcome.outcome is Outcome.MOVED
           and (c.want is None or error_ms(c) > 50)]
    assert not bad


def overlap_s(span: Span, lo: float, hi: float) -> float:
    return max(0.0, min(span.end_ms / 1000, hi) - max(span.start_ms / 1000, lo))


@pytest.mark.parametrize("name", INSERT_CASES)
def test_inserted_seconds_are_reported_as_gaps(source, name):
    """Criterion 4: at least 90% of inserted seconds overlap reported Gaps."""
    built, music_map, _ = run(source, name)
    total = sum(hi - lo for lo, hi in built.inserted)
    covered = sum(overlap_s(g.new, lo, hi) for lo, hi in built.inserted for g in music_map.gaps)
    assert covered >= 0.9 * total, (built.inserted, music_map.gaps)


@pytest.mark.parametrize("name", SPEED_CASES)
def test_speed_ratio_is_measured_within_half_a_percent(source, name):
    """Criterion 5: the segment at the sped section's midpoint has its ratio within ±0.5%."""
    built, music_map, _ = run(source, name)
    [sped] = built.sped
    mid = (sped.new0 + (sped.old1 - sped.old0) / sped.ratio / 2) * 1000
    [seg] = [s for s in music_map.segments if s.new.start_ms <= mid < s.new.end_ms]
    assert seg.speed_ratio == pytest.approx(sped.ratio, rel=0.005)


@pytest.mark.parametrize("name", REPEAT_KEYS)
def test_deleted_repeat_cues_are_correct_or_flagged_under_either_answer(source, name):
    """Criterion 6: with one copy of a repeat deleted, the same audio has two opposite answers;
    every unflagged Cue must be right under the answer given."""
    _, _, checks = run(source, name)
    wrong = []
    for c in unflagged(checks):
        if c.outcome.outcome is Outcome.CUT:
            ok = c.want is None
        else:
            ok = c.want is not None and not c.crosses and error_ms(c) <= 50
        if not ok:
            wrong.append((c.cue, c.outcome, c.want))
    assert not wrong


@pytest.mark.parametrize("name", CASE_NAMES)
def test_few_clear_cues_are_flagged(source, name):
    """Criterion 7: no more than 10% of clear Cues are Flagged."""
    _, _, checks = run(source, name)
    clear = [c for c in checks if c.clear]
    flagged = [c for c in clear if c.outcome.outcome is Outcome.FLAGGED]
    assert clear and len(flagged) <= 0.10 * len(clear), \
        [(c.cue.id, c.cue.start_ms, c.outcome.reason) for c in flagged]


@pytest.mark.parametrize("name", BEYOND_CASES)
def test_section_sped_beyond_10_percent_is_a_gap(source, name):
    """D-043: beyond ±10% the sped music is unmatched (Gap), not stretched into a segment."""
    built, music_map, _ = run(source, name)
    [sped] = built.sped
    lo, hi = sped.new0, sped.new0 + (sped.old1 - sped.old0) / sped.ratio
    assert all(overlap_s(s.new, lo, hi) <= 1.0 for s in music_map.segments)
    assert sum(overlap_s(g.new, lo, hi) for g in music_map.gaps) >= 0.9 * (hi - lo)


# --- Real pairs (skip when the user's audio is absent) -------------------------------------------

def _extra_audio(name: str) -> Path:
    """Audio kept outside samples/ (AUDIOSEQ_EXTRA_AUDIO, default ~/Downloads)."""
    path = Path(os.environ.get("AUDIOSEQ_EXTRA_AUDIO") or Path.home() / "Downloads") / name
    if not path.is_file():
        pytest.skip(f"real-pair audio not found: {path}")
    return path


# Spike 1's five big Jhalak -> Performance segments, (new0, new1, old0) seconds, ratio 1, with the
# tolerance on each edge. Edges are loose (ticket #6 handoff): 1 s, and 2.5 s where the edge faces
# a crossfade or a tempo change in the New Mix (new ~206.7 s: raw audio agrees only weakly until
# ~208.5 s; new ~475.9 s: spike 1 found a 0.98-speed piece just before it).
JHALAK_SEGMENTS = [(13.20, 60.81, 13.27, 1.0, 1.0), (64.31, 116.57, 196.30, 1.0, 1.0),
                   (130.73, 185.80, 311.26, 1.0, 1.0), (206.73, 251.67, 72.91, 2.5, 1.0),
                   (475.87, 553.24, 462.04, 2.5, 1.0)]


@pytest.fixture(scope="module")
def jhalak_map(samples_dir):
    old = load_audio(samples_dir / JHALAK)
    new = load_audio(samples_dir / PERFORMANCE_MIX)
    return build_music_map(old, new)


@pytest.mark.parametrize("new0, new1, old0, start_tol, end_tol", JHALAK_SEGMENTS)
def test_jhalak_to_performance_reports_the_known_segments(jhalak_map, new0, new1, old0, start_tol,
                                                          end_tol):
    mid = (new0 + new1) / 2
    [seg] = [s for s in jhalak_map.segments if s.new.start_ms <= mid * 1000 < s.new.end_ms]
    assert seg.speed_ratio == pytest.approx(1.0, abs=0.005) and seg.confidence >= 0.6
    assert seg.new.start_ms / 1000 == pytest.approx(new0, abs=start_tol)
    assert seg.new.end_ms / 1000 == pytest.approx(new1, abs=end_tol)
    assert seg.old.start_ms / 1000 + (mid - seg.new.start_ms / 1000) == pytest.approx(
        old0 + (mid - new0), abs=0.05)


def test_jhalak_to_performance_reports_the_new_music_as_a_gap(jhalak_map):
    """New 252-462 s is 210 s of music not in the Old Mix."""
    lo, hi = 253.0, 461.0
    assert sum(overlap_s(g.new, lo, hi) for g in jhalak_map.gaps) == pytest.approx(hi - lo, abs=0.01)
    assert all(overlap_s(s.new, lo, hi) == 0 for s in jhalak_map.segments)


WRONG_PAIRS = [  # (old, new): spike 4, songs that are not edits of each other
    (PERFORMANCE_MIX, "Oh Wonder - Lose It (Jerry Folk Remix) (With Lyrics).mp3"),
    (PERFORMANCE_MIX, "Ural_Sound_Migos_-_Stir_Fry_(mp3.pm).mp3"),
    (PERFORMANCE_MIX, "Flight's Booked.mp3"),
    (JHALAK, "LONGS4U.mp3"),
    ("Oh Wonder - Lose It (Jerry Folk Remix) (With Lyrics).mp3", PERFORMANCE_MIX),
    ("Ural_Sound_Migos_-_Stir_Fry_(mp3.pm).mp3", JHALAK),
]


@pytest.mark.parametrize("old_name, new_name", WRONG_PAIRS)
def test_wrong_pair_finds_under_a_quarter_of_the_old_mix(samples_dir, old_name, new_name):
    """D-044: a pair that is not an edit must score under 25% of the Old Mix found."""
    path = lambda n: samples_dir / n if (samples_dir / n).is_file() else _extra_audio(n)  # noqa: E731
    music_map = build_music_map(load_audio(path(old_name)), load_audio(path(new_name)))
    assert music_map.fraction_found < 0.25


def test_ten_minute_pair_is_matched_in_about_a_minute():
    """SPEC: a 10-minute mix pair is matched in about a minute on a typical laptop."""
    old = music(600.0, RATE, seed=5)
    new = np.concatenate([old[:200 * RATE], old[260 * RATE:400 * RATE], old[200 * RATE:260 * RATE],
                          old[400 * RATE:]])
    began = time.monotonic()
    music_map = build_music_map(audio(old), audio(new))
    assert time.monotonic() - began <= 60
    assert music_map.fraction_found >= 0.95
