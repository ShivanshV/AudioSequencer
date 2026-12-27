"""Repair seam: Flagged Track, unlocked Cues, repeated music and save safety (#11).

Same fixture as test_repair_single_audio_cue: the New Mix is the Old Mix with old 20-30 s cut out,
and the Audio Cue starts at 2 s, so the edit is at Show time 22 s.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

import numpy as np
import pytest
from test_repair_single_audio_cue import (  # noqa: F401  (fixtures)
    MAIN_SHOW, RATE, TOLERANCE_MS, folder, new_mix, old_music, repair_and_save, show_path,
    write_wav)

from audiosequencer import repair
from audiosequencer.engine import Outcome
from audiosequencer.refusals import Refusal
from audiosequencer.showformat import load_show_file

# "Flicker" at Show 21.5-22.5 s (old 19.5-20.5 s) crosses the edit at Show 22 s, so it is Flagged.
CROSSING = '    <ShowFunction ID="3" StartTime="21500" Duration="1000" Color="#646464"/>\n'


def edit_show(folder: Path, old: str, new: str) -> None:
    text = show_path(folder).read_text(encoding="utf-8")
    assert old in text
    show_path(folder).write_text(text.replace(old, new, 1), encoding="utf-8")


def add_to_lights(folder: Path, line: str) -> None:
    before = '    <ShowFunction ID="4" StartTime="500"'
    edit_show(folder, before, line + before)


def tracks(path: Path) -> dict[str, object]:
    return {t.name: t for t in load_show_file(path).show(MAIN_SHOW).tracks}


def flagged_tracks(path: Path):
    return [t for t in load_show_file(path).show(MAIN_SHOW).tracks if t.is_flagged]


def test_flagged_cues_go_on_one_muted_flagged_track_at_their_proposed_times(folder):
    add_to_lights(folder, CROSSING)
    result, out = repair_and_save(folder)
    (flagged,) = [c for c in result.cues if c.outcome.outcome is Outcome.FLAGGED]
    assert flagged.start_ms == 21500.0

    (track,) = flagged_tracks(out)
    assert track.muted
    assert track.id == 8  # max Track ID 7, plus one
    (item,) = track.items
    assert item.function_id == 3
    assert abs(item.start_ms - 21500) <= TOLERANCE_MS
    assert item.duration_ms == pytest.approx(flagged.outcome.duration_ms, abs=1)
    assert 21500.0 not in [i.start_ms for i in tracks(out)["Lights"].items]


def test_locked_cues_are_moved_and_every_cue_is_written_unlocked(folder):
    # QLC+ treats any Locked attribute as locked (showfunction.cpp) and writes Locked="1".
    edit_show(folder, 'StartTime="42000" Duration="2500" Color="#646464"',
              'StartTime="42000" Duration="2500" Color="#646464" Locked="1"')
    edit_show(folder, 'StartTime="7000" Duration="1000" Color="#646464"',
              'StartTime="7000" Duration="1000" Locked="True" Color="#646464"')
    add_to_lights(folder, CROSSING.replace('Color="#646464"', 'Color="#646464" Locked="1"'))
    assert sum(i.locked for i in load_show_file(show_path(folder)).show(MAIN_SHOW).items) == 3

    _, out = repair_and_save(folder)
    items = load_show_file(out).show(MAIN_SHOW).items
    assert not any(i.locked for i in items)
    assert "Locked" not in out.read_text(encoding="utf-8")
    lights = sorted(i.start_ms for i in tracks(out)["Lights"].items)
    assert abs(lights[-1] - 32000) <= TOLERANCE_MS  # the locked Cue at 42 s moved with its music
    assert any(abs(i.start_ms - 7000) <= TOLERANCE_MS for i in tracks(out)["Lights"].items)


def test_a_show_with_a_flagged_track_already_warns_and_gets_a_fresh_one(folder):
    edit_show(folder, '<Track ID="7" Name="Empty" isMute="1"/>',
              '<Track ID="7" Name="FLAGGED - review (proposed new times)" isMute="1">\n'
              '    <ShowFunction ID="4" StartTime="37000" Duration="1000" Color="#646464"/>\n'
              '   </Track>')
    add_to_lights(folder, CROSSING)
    result, out = repair_and_save(folder)
    (prior,) = [w for w in result.warnings if w.kind is repair.WarningKind.PRIOR_FLAGGED_TRACK]
    assert "Flagged Track" in prior.message

    old_track, fresh = flagged_tracks(out)
    assert old_track.id == 7 and fresh.id == 8 and fresh.muted
    # The old Flagged Track's Cue is repaired like any other: Show 37 s -> 27 s (D-048).
    (old_item,), (new_item,) = old_track.items, fresh.items
    assert abs(old_item.start_ms - 27000) <= TOLERANCE_MS
    assert abs(new_item.start_ms - 21500) <= TOLERANCE_MS


def original_show(folder):
    return show_path(folder)


def old_mix(folder):
    return folder / "show" / "Song (v1).wav"


def old_mix_by_another_path(folder):
    return folder / "show" / ".." / "show" / "Song (v1).wav"


@pytest.mark.parametrize("target, says", [
    (original_show, "original show"), (old_mix, "Old Mix"), (old_mix_by_another_path, "Old Mix"),
    (new_mix, "New Mix")])
def test_saving_over_the_original_show_or_either_mix_is_refused(folder, target, says):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    path = target(folder)
    before = path.read_bytes()
    with pytest.raises(Refusal) as refused:
        repair.save(result, path)
    assert says in refused.value.message and "Choose another name" in refused.value.message
    assert path.read_bytes() == before


def test_saving_outside_the_new_mix_folder_warns_and_still_saves(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    out = folder / "show" / "Show - repaired.qxw"
    saved = repair.save(result, out)
    (away,) = saved.warnings
    assert away.kind is repair.WarningKind.NOT_BESIDE_NEW_MIX
    assert "not next to the New Mix" in away.message
    assert escape(away.message) in saved.report_path.read_text(encoding="utf-8")
    assert load_show_file(out).show(MAIN_SHOW).audio_cues[0].path.resolve() == \
        new_mix(folder).resolve()


def test_saving_next_to_the_new_mix_gives_no_warning(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    saved = repair.save(result, folder / "show" / ".." / "new mix" / "Show - repaired.qxw")
    assert saved.warnings == ()


@pytest.fixture
def repeated(folder, old_music):
    """New Mix plays old 20-40 s twice: new 0-40 s is old 0-40 s, new 40-80 s is old 20-60 s."""
    write_wav(new_mix(folder), np.concatenate([old_music[:40 * RATE], old_music[20 * RATE:]]))
    return folder


def starts(track) -> list[float]:
    return sorted(i.start_ms for i in track.items)


def near(actual: list[float], expected: list[float]) -> bool:
    return len(actual) == len(expected) and all(
        abs(a - e) <= TOLERANCE_MS for a, e in zip(actual, expected))


def test_cues_on_repeated_music_are_written_at_every_occurrence(repeated):
    # "Chase" at Show 27 s (old 25 s) is heard at new 25 s and new 45 s: Show 27 s and 47 s.
    result, out = repair_and_save(repeated)
    chase = next(c for c in result.cues if c.start_ms == 27000.0)
    assert chase.outcome.outcome is Outcome.MOVED and len(chase.outcome.extra_occurrences) == 1

    written = [(i.function_id, i.start_ms, i.duration_ms) for i in tracks(out)["Lights"].items]
    chases = sorted(s for f, s, _ in written if f == 4 and s > 1000)
    assert near(chases, [27000.0, 47000.0])
    assert all(d == 1000.0 for f, _, d in written if f == 4)
    assert len(written) == 4  # plus 7 s and 0.5 s; "Flicker" at 42 s crosses the new edit


def test_a_flagged_cues_extra_occurrences_go_on_the_flagged_track(repeated):
    # Old 20.03 s is new 20.03 s (clean) and new 40.03 s, 30 ms after the edit: Flagged. The
    # template's "Flicker" at Show 42 s (old 40 s) crosses the edit at new 40 s and is Flagged too,
    # with its music heard again at new 60 s.
    add_to_lights(repeated, CROSSING.replace('StartTime="21500"', 'StartTime="22030"'))
    result, out = repair_and_save(repeated)
    flagged = next(c for c in result.cues if c.start_ms == 22030.0)
    assert flagged.outcome.outcome is Outcome.FLAGGED

    (track,) = flagged_tracks(out)
    assert near(starts(track), [22030.0, 42000.0, 42030.0, 62000.0])
    assert all(i.function_id == 3 for i in track.items)
    assert sorted(i.duration_ms for i in track.items)[1:] == [1000.0, 1000.0, 2500.0]
    assert not any(abs(s - 22030) <= TOLERANCE_MS for s in starts(tracks(out)["Lights"]))
