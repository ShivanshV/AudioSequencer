"""Repair seam, several Audio Cues: the Old Mix is their audio stitched in timeline order (D-029).

Hand-written .qxw with two songs as separate Audio Cues, listed out of timeline order:
song A plays at Show time 2-22 s, song B at 25-45 s, with 3 s of silence between them.
The New Mix is A with its 5-10 s cut out, straight into B: so A's 0-5 s is at New Mix 0-5 s,
A's 10-20 s at 5-15 s and B at 15-35 s. The new Audio Cue starts at 2 s (D-030), so
Show time = New Mix time + 2 s.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from synth import music

from audiosequencer import repair
from audiosequencer.engine import Outcome
from audiosequencer.showformat import load_show_file

RATE = 22050
TOLERANCE_MS = 50.0
SHOW = 1

SHOW_FILE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE Workspace>
<Workspace xmlns="http://www.qlcplus.org/Workspace" CurrentWindow="SHOWMGR">
 <Creator>
  <Name>Q Light Controller Plus</Name>
  <Version>5.3.1</Version>
  <Author>Fixture</Author>
 </Creator>
 <Engine>
  <Function ID="0" Type="Audio" Name="Song B.wav">
   <Speed FadeIn="0" FadeOut="0" Duration="20000"/>
   <RunOrder>SingleShot</RunOrder>
   <Source>Song B.wav</Source>
  </Function>
  <Function ID="1" Type="Show" Name="Set">
   <TimeDivision Type="Time" BPM="120"/>
   <Track ID="0" Name="Music B" isMute="0">
    <ShowFunction ID="0" StartTime="25000" Duration="20000" Color="#608053"/>
   </Track>
   <Track ID="1" Name="Music A" isMute="0">
    <ShowFunction ID="2" StartTime="2000" Duration="20000" Color="#608053"/>
   </Track>
   <Track ID="4" Name="Lights" isMute="0">
    <ShowFunction ID="3" StartTime="4000" Duration="1000" Color="#646464"/>
    <ShowFunction ID="3" StartTime="9000" Duration="1000" Color="#646464"/>
    <ShowFunction ID="3" StartTime="17000" Duration="1000" Color="#646464"/>
    <ShowFunction ID="3" StartTime="23000" Duration="1000" Color="#646464"/>
    <ShowFunction ID="3" StartTime="35000" Duration="1000" Color="#646464"/>
   </Track>
  </Function>
  <Function ID="2" Type="Audio" Name="Song A.wav">
   <Speed FadeIn="0" FadeOut="0" Duration="20000"/>
   <RunOrder>SingleShot</RunOrder>
   <Source>Song A.wav</Source>
  </Function>
  <Function ID="3" Type="Scene" Name="Flash">
   <Speed FadeIn="0" FadeOut="0" Duration="0"/>
  </Function>
 </Engine>
</Workspace>
"""

# Lights cue id -> (outcome, new Show-time start). 9 s is A's 7 s, in the cut. 23 s is 1 s
# into the silence after A, which ends at New Mix 15 s: proposed at 15 + 1 + 2 = 18 s (D-035).
EXPECTED = {
    "4:0": (Outcome.MOVED, 4000.0),
    "4:1": (Outcome.CUT, None),
    "4:2": (Outcome.MOVED, 12000.0),
    "4:3": (Outcome.FLAGGED, 18000.0),
    "4:4": (Outcome.MOVED, 27000.0),
}


def write_wav(path: Path, samples: np.ndarray) -> Path:
    sf.write(str(path), samples, RATE, subtype="PCM_16")
    return path


@pytest.fixture
def folder(tmp_path) -> Path:
    song_a, song_b = music(20.0, RATE, seed=21), music(20.0, RATE, seed=22)
    write_wav(tmp_path / "Song A.wav", song_a)
    write_wav(tmp_path / "Song B.wav", song_b)
    write_wav(tmp_path / "New Mix.wav",
              np.concatenate([song_a[:5 * RATE], song_a[10 * RATE:], song_b]))
    (tmp_path / "Show.qxw").write_text(SHOW_FILE, encoding="utf-8")
    return tmp_path


def repair_and_save(folder: Path):
    result = repair.repair(folder / "Show.qxw", SHOW, folder / "New Mix.wav")
    out = folder / "Show - repaired.qxw"
    repair.save(result, out)
    return result, out


def test_cues_in_each_song_land_on_their_music_in_the_new_mix(folder):
    result, _ = repair_and_save(folder)
    found = {c.cue_id: c.outcome for c in result.cues}
    assert {k: o.outcome for k, o in found.items()} == {k: o for k, (o, _) in EXPECTED.items()}
    for cue_id, (_, start) in EXPECTED.items():
        if start is not None:
            assert abs(found[cue_id].start_ms - start) <= TOLERANCE_MS, (cue_id, found[cue_id])


def test_a_cue_in_the_silence_between_songs_is_flagged_from_the_preceding_song_end(folder):
    result, out = repair_and_save(folder)
    between = next(c for c in result.cues if c.cue_id == "4:3")
    assert between.outcome.outcome is Outcome.FLAGGED
    assert "between two songs" in between.outcome.reason
    written = [i.start_ms for i in load_show_file(out).show(SHOW).items if i.function_id == 3]
    assert any(abs(start - 18000.0) <= TOLERANCE_MS for start in written), written


def test_the_repaired_show_has_one_audio_cue_for_the_new_mix_where_the_first_song_started(folder):
    _, out = repair_and_save(folder)
    (audio,) = load_show_file(out).show(SHOW).audio_cues
    assert audio.path.resolve() == (folder / "New Mix.wav").resolve()
    assert (audio.start_ms, audio.duration_ms) == (2000.0, 35000.0)
    assert all(i.function_id not in (0, 2) for i in load_show_file(out).show(SHOW).items)


def test_the_old_mix_is_what_the_timeline_plays_not_each_whole_file(folder):
    # Song A's file runs 2 s past its 20 s Audio Cue, and the New Mix plays the whole file. The
    # timeline never played those 2 s, so the Old Mix is A's 20 s, 3 s of silence and B's 20 s,
    # and at most its 40 s of music is found: 40 of 43 s (less a little at the edit). Had the
    # extra 2 s been stitched into the silence, they would be found too: 42 of 43 s.
    a = np.concatenate([sf.read(str(folder / "Song A.wav"), dtype="float32")[0],
                        music(2.0, RATE, seed=23)])
    b = sf.read(str(folder / "Song B.wav"), dtype="float32")[0]
    write_wav(folder / "Song A.wav", a)
    write_wav(folder / "New Mix.wav", np.concatenate([a, b]))
    result = repair.repair(folder / "Show.qxw", SHOW, folder / "New Mix.wav")
    assert 100 * 37 / 43 <= result.coverage_percent <= 100 * 41 / 43
