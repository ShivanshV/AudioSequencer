"""M2 acceptance: the user's real FFNight show repaired end to end through the Repair seam.

Old Mix ``Raftaar Jhalak Backdrop.wav`` (542.7 s) -> New Mix ``UTDRaftaar_PerformanceMix_2026
(mp3cut.net).wav`` (553.2 s). Spike 3 (docs/RESEARCH.md) ran the same pair and is the reference;
its per-cue results are in ``fixtures/spike3_ffnight_outcomes.csv``. There is no answer key, so
``Legends Finale.qxw`` (hand-programmed on the New Mix) is the independent check.

"Close to spike 3" is judged as: each outcome count within 4 Cues (5% of 85) of spike 3's, at
least 90% of Cues with the same outcome as spike 3, and Cues Moved by both within 20 ms of spike 3's
time. The spec deliberately differs from the spike (Flagged Cues are trimmed at the edit and given a
proposed time; a Cue only partly in the New Mix is Flagged, not Cut), so exact counts are not
expected. The samples are the user's files: read in place, never written (the repair works in a
temp folder of symlinks).
"""
from __future__ import annotations

import csv
import hashlib
import os
from collections import Counter
from pathlib import Path

import pytest

from audiosequencer import repair
from audiosequencer.engine import Outcome
from audiosequencer.showformat import load_show_file

pytestmark = pytest.mark.slow

SHOW = "FFNight.qxw"
OLD_MIX = "Raftaar Jhalak Backdrop.wav"
NEW_MIX = "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"
SHOW_ID = 1
SPIKE3 = Path(__file__).parent / "fixtures" / "spike3_ffnight_outcomes.csv"
SPIKE3_COUNTS = {Outcome.MOVED: 49, Outcome.CUT: 32, Outcome.FLAGGED: 4}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def originals(samples_dir):
    paths = [samples_dir / n for n in (SHOW, OLD_MIX, NEW_MIX, "Legends Finale.qxw")]
    for p in paths:
        if not p.is_file():
            pytest.skip(f"sample {p.name} not found")
    before = {p: sha256(p) for p in paths}
    yield paths
    assert {p: sha256(p) for p in paths} == before, "a sample file was modified"


@pytest.fixture(scope="module")
def folder(originals, tmp_path_factory):
    """The show and both mixes side by side, as symlinks to the untouched samples."""
    folder = tmp_path_factory.mktemp("ffnight")
    for p in originals[:3]:
        os.symlink(p, folder / p.name)
    return folder


@pytest.fixture(scope="module")
def result(folder):
    return repair.repair(folder / SHOW, SHOW_ID, folder / NEW_MIX)


@pytest.fixture(scope="module")
def saved(result, folder):
    saved = repair.save_repaired(result)
    assert saved.path.parent == folder and saved.path.name == "FFNight (repaired).qxw"
    return saved


def spike3() -> dict[tuple[int, float], tuple[Outcome, float | None]]:
    with SPIKE3.open(newline="") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        return {(int(r["track_id"]), float(r["old_start_ms"])):
                (Outcome[r["outcome"].upper()], float(r["new_start_ms"]) if r["new_start_ms"] else None)
                for r in rows}


def by_track_and_start(result) -> dict[tuple[int, float], repair.RepairedCue]:
    return {(int(c.cue_id.split(":")[0]), c.start_ms): c for c in result.cues}


def test_ffnight_outcome_counts_are_close_to_spike_3(result):
    counts = Counter(c.outcome.outcome for c in result.cues)
    assert sum(counts.values()) == 85
    for outcome, expected in SPIKE3_COUNTS.items():
        assert abs(counts[outcome] - expected) <= 4, (outcome, counts)


def test_ffnight_cues_mostly_get_the_same_outcome_and_time_as_in_spike_3(result):
    reference, ours = spike3(), by_track_and_start(result)
    assert set(ours) == set(reference)
    same = [k for k in ours if ours[k].outcome.outcome is reference[k][0]]
    assert len(same) >= 0.9 * len(ours)
    moved = [k for k in same if reference[k][0] is Outcome.MOVED]
    assert len(moved) >= 45
    for k in moved:
        assert abs(ours[k].outcome.start_ms - reference[k][1]) <= 20.0, k


def test_half_the_moved_cues_land_on_a_cue_the_user_programmed_by_hand_on_the_new_mix(
        result, samples_dir):
    # Legends Finale's audio is not in samples/, so it is read only for its Cue times (Show time,
    # its New Mix Audio Cue starts at 0 like the repaired FFNight's). Spike 3: 61%; chance ~6%.
    (legends,) = load_show_file(samples_dir / "Legends Finale.qxw").shows
    assert [a.start_ms for a in legends.audio_cues] == [0.0]
    assert result.new_mix_length_ms == pytest.approx(553237, abs=1)
    hand = [c.start_ms for c in legends.cues]
    moved = [c.outcome.start_ms for c in result.cues if c.outcome.outcome is Outcome.MOVED]
    near = sum(min(abs(m - h) for h in hand) <= 100.0 for m in moved)
    assert near >= 0.5 * len(moved), f"{near} of {len(moved)}"


def test_everything_outside_the_timeline_and_the_added_audio_function_is_byte_identical(
        saved, samples_dir):
    original = (samples_dir / SHOW).read_bytes().decode("utf-8")
    written = saved.path.read_bytes().decode("utf-8")
    added = ('\n  <Function ID="71" Type="Audio" Name="' + NEW_MIX + '">'
             '\n   <Speed FadeIn="0" FadeOut="0" Duration="553237"/>'
             "\n   <RunOrder>SingleShot</RunOrder>"
             "\n   <Source>" + NEW_MIX + "</Source>"
             "\n  </Function>")
    assert written.count(added) == 1
    written = written.replace(added, "")
    show = original.index('<Function ID="1" Type="Show" Name="RaftaarV8">')
    first_track = original.index("<Track", show)
    show_end = original.index("  </Function>", show)
    assert written.startswith(original[:first_track])
    assert written.endswith(original[show_end:])
    assert ('<Output Plugin="DMX USB" Name="FT232R USB UART (S/N: BH00M4PI)" UID="" Line="0">\n'
            '     <PluginParameters UniverseChannels="104"/>') in written


def test_the_saved_file_reads_back_with_every_kept_cue_and_its_report(result, saved, folder):
    assert saved.warnings == () and saved.report_path.is_file()
    (show,) = load_show_file(saved.path).shows
    assert show.refusal is None
    assert [(a.start_ms, a.duration_ms, a.path) for a in show.audio_cues] == [
        (0.0, 553237.0, folder / NEW_MIX)]
    kept = [c.outcome for c in result.cues if c.outcome.outcome is not Outcome.CUT]
    assert len(show.cues) == len(kept) + sum(len(o.extra_occurrences) for o in kept)
    flagged = [t for t in show.tracks if t.name.startswith("FLAGGED")]
    assert len(flagged) == 1 and flagged[0].muted
    assert len(flagged[0].items) == sum(1 + len(o.extra_occurrences) for o in kept
                                        if o.outcome is Outcome.FLAGGED)


def test_the_ffnight_report_is_a_to_do_list_with_the_record_folded_away(result, saved):
    from test_report import read_report

    html, page = read_report(saved.report_path)
    counts = result.counts
    cut = counts.cut
    assert page.headline.startswith(f"{counts.moved} of 85 Cues moved cleanly. "
                                    f"{counts.cut} were Cut because their music is gone. ")
    assert f"Check {counts.flagged} Flagged Cues on the Flagged Track in QLC+." in page.headline
    assert page.headline.endswith(f"{len(result.gaps)} stretches of new music (about 4 min) "
                                  "have no Cues yet.")  # D-081: FFNight's Gaps add up to 266 s
    assert len(page.cards) == counts.flagged and all(c["time"] and c["why"] for c in page.cards)
    assert len(page.gaps) == len(result.gaps)
    assert page.sections == {f"Music Map {len(result.music_map.segments)}": ["music-map"],
                             "Every Cue 85": ["cues"], f"Cut Cues {cut}": ["cut"]}
    assert len(page.tables["cues"]) - 1 == 85 and len(page.tables["cut"]) - 1 == cut
    assert page.warnings == [] and "FFNight (repaired).qxw" in page.visible
    assert "<script" not in html.lower()
