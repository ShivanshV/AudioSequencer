"""Repair seam, single Audio Cue: show file + Show + New Mix -> Repair Result and saved .qxw.

Fixtures are a small hand-written .qxw and synthetic audio with a known edit: the New Mix is the
Old Mix with 20-30 s cut out, so Old Mix time t >= 30 s is at t - 10 s in the New Mix.
The Show's Audio Cue starts at 2 s, so Show time = Old Mix time + 2 s.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from synth import music

from audiosequencer import repair
from audiosequencer.engine import Outcome
from audiosequencer.refusals import Refusal
from audiosequencer.showformat import load_show_file

RATE = 22050
TOLERANCE_MS = 50.0
MAIN_SHOW = 1

SHOW_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE Workspace>
<Workspace xmlns="http://www.qlcplus.org/Workspace" CurrentWindow="SHOWMGR">
 <Creator>
  <Name>Q Light Controller Plus</Name>
  <Version>5.3.1</Version>
  <Author>Fixture</Author>
 </Creator>
 <Engine>
  <InputOutputMap>
   <BeatGenerator BeatType="Internal" BPM="120"/>
   <Universe Name="Universe 1" ID="0">
    <Output Plugin="DMX USB" Name="FT232R USB UART (S/N: BH00M4PI)" UID="" Line="0">
     <PluginParameters UniverseChannels="104"/>
    </Output>
   </Universe>
  </InputOutputMap>
  <Fixture>
   <Manufacturer>Generic</Manufacturer>
   <Model>Generic</Model>
   <Mode>2 Channel</Mode>
   <ID>0</ID>
   <Name>Dimmer</Name>
   <Universe>0</Universe>
   <Address>0</Address>
   <Channels>2</Channels>
  </Fixture>
  <Function ID="0" Type="Audio" Name="Older Song.mp3">
   <Speed FadeIn="0" FadeOut="0" Duration="61000"/>
   <RunOrder>SingleShot</RunOrder>
   <Source>Older Song.mp3</Source>
  </Function>
  <Function ID="1" Type="Show" Name="Main">
   <TimeDivision Type="Time" BPM="120"/>
   <Track ID="0" Name="Music" isMute="0">
    <ShowFunction ID="2" StartTime="2000" Duration="60000" Color="#608053"/>
   </Track>
   <Track ID="3" Name="Lights" isMute="0">
    <ShowFunction ID="3" StartTime="7000" Duration="1000" Color="#646464"/>
    <ShowFunction ID="4" StartTime="27000" Duration="1000" Color="#646464"/>
    <ShowFunction ID="3" StartTime="42000" Duration="2500" Color="#646464"/>
    <ShowFunction ID="4" StartTime="500" Duration="1000" Color="#646464"/>
   </Track>
   <Track ID="7" Name="Empty" isMute="1"/>
  </Function>
  <Function ID="2" Type="Audio" Name="{old_name}">
   <Speed FadeIn="0" FadeOut="0" Duration="60000"/>
   <RunOrder>SingleShot</RunOrder>
   <Source>{old_name}</Source>
  </Function>
  <Function ID="3" Type="Scene" Name="Flicker">
   <Speed FadeIn="0" FadeOut="0" Duration="0"/>
   <FixtureVal ID="0">0,255</FixtureVal>
  </Function>
  <Function ID="4" Type="Chaser" Name="Chase">
   <Speed FadeIn="0" FadeOut="0" Duration="4000"/>
   <Direction>Forward</Direction>
   <RunOrder>Loop</RunOrder>
   <SpeedModes FadeIn="PerStep" FadeOut="PerStep" Duration="PerStep"/>
   <Step Number="0" FadeIn="0" Hold="1000" FadeOut="0">3</Step>
  </Function>
  <Function ID="5" Type="Show" Name="Other">
   <TimeDivision Type="Time" BPM="120"/>
   <Track ID="0" Name="Track 1" isMute="0">
    <ShowFunction ID="2" StartTime="0" Duration="60000" Color="#608053"/>
    <ShowFunction ID="3" StartTime="9000" Duration="1000" Color="#646464"/>
   </Track>
  </Function>
 </Engine>
 <VirtualConsole>
  <Frame Caption="">
   <Appearance/>
  </Frame>
 </VirtualConsole>
</Workspace>
"""

# Lighting track after the repair, by start: (function id, new Show-time start). The Chaser at
# 27 s (Old Mix 25 s) is in the cut and leaves the timeline; the Cue at 0.5 s is before the
# Audio Cue and keeps its offset from it (D-035).
EXPECTED_LIGHTS = [(4, 500.0), (3, 7000.0), (3, 32000.0)]

def write_wav(path: Path, samples: np.ndarray) -> Path:
    sf.write(str(path), samples, RATE, subtype="PCM_16")
    return path


@pytest.fixture(scope="module")
def old_music() -> np.ndarray:
    return music(60.0, RATE, seed=5)


@pytest.fixture
def folder(tmp_path, old_music) -> Path:
    """Show and Old Mix in one folder, New Mix in another (like a fresh export)."""
    show_dir, mix_dir = tmp_path / "show", tmp_path / "new mix"
    show_dir.mkdir(), mix_dir.mkdir()
    write_wav(show_dir / "Song (v1).wav", old_music)
    # 20 trailing frames make the New Mix 50,000.907 ms long: written as 50001 (D-013).
    write_wav(mix_dir / "Song & Co (v2).wav",
              np.concatenate([old_music[:20 * RATE], old_music[30 * RATE:], np.zeros(20)]))
    (show_dir / "Show.qxw").write_text(SHOW_TEMPLATE.format(old_name="Song (v1).wav"),
                                       encoding="utf-8")
    return tmp_path


def show_path(folder: Path) -> Path:
    return folder / "show" / "Show.qxw"


def new_mix(folder: Path) -> Path:
    return folder / "new mix" / "Song & Co (v2).wav"


def repair_and_save(folder: Path, out_name: str = "Show - repaired.qxw"):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    out = new_mix(folder).parent / out_name
    repair.save(result, out)
    return result, out


def lights(path: Path) -> list[tuple[int, float, float]]:
    track = next(t for t in load_show_file(path).show(MAIN_SHOW).tracks if t.name == "Lights")
    return sorted(((i.function_id, i.start_ms, i.duration_ms) for i in track.items),
                  key=lambda x: x[1])


def test_moved_cues_are_written_at_their_new_times_and_cut_cues_removed(folder):
    _, out = repair_and_save(folder)
    written = lights(out)
    assert [f for f, _, _ in written] == [f for f, _ in EXPECTED_LIGHTS]
    for (_, start, _), (_, expected) in zip(written, EXPECTED_LIGHTS):
        assert abs(start - expected) <= TOLERANCE_MS, written


def test_one_new_audio_function_plays_the_new_mix_from_where_the_old_audio_cue_started(folder):
    _, out = repair_and_save(folder)
    show = load_show_file(out).show(MAIN_SHOW)
    assert len(show.audio_cues) == 1
    audio = show.audio_cues[0]
    assert audio.function_id == 6  # max function ID 5, plus one
    assert (audio.start_ms, audio.duration_ms) == (2000.0, 50001.0)
    assert audio.name == "Song & Co (v2).wav"
    assert audio.path.resolve() == new_mix(folder).resolve()
    text = out.read_text(encoding="utf-8")
    assert '<Source>Song &amp; Co (v2).wav</Source>' in text  # relative: saved beside it (D-020)
    assert 'Duration="50001"/>' in text


def test_old_audio_functions_are_kept_unused(folder):
    _, out = repair_and_save(folder)
    text = out.read_text(encoding="utf-8")
    assert '<Function ID="0" Type="Audio" Name="Older Song.mp3">' in text
    assert '<Function ID="2" Type="Audio" Name="Song (v1).wav">' in text
    assert all(i.function_id != 2 for i in load_show_file(out).show(MAIN_SHOW).items)


def test_new_mix_path_is_relative_to_where_the_repair_is_saved(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    out = folder / "elsewhere" / "deeper" / "Show - repaired.qxw"
    out.parent.mkdir(parents=True)
    repair.save(result, out)
    assert "<Source>../../new mix/Song &amp; Co (v2).wav</Source>" in out.read_text(encoding="utf-8")
    assert load_show_file(out).show(MAIN_SHOW).audio_cues[0].path.resolve() == new_mix(folder).resolve()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_everything_outside_the_timeline_and_the_added_audio_function_is_unchanged(folder):
    originals = [show_path(folder), folder / "show" / "Song (v1).wav", new_mix(folder)]
    before = {p: sha256(p) for p in originals}
    _, out = repair_and_save(folder)
    assert {p: sha256(p) for p in originals} == before

    original = show_path(folder).read_bytes().decode("utf-8")
    written = out.read_bytes().decode("utf-8")
    added = ('\n  <Function ID="6" Type="Audio" Name="Song &amp; Co (v2).wav">'
             '\n   <Speed FadeIn="0" FadeOut="0" Duration="50001"/>'
             "\n   <RunOrder>SingleShot</RunOrder>"
             "\n   <Source>Song &amp; Co (v2).wav</Source>"
             "\n  </Function>")
    assert written.count(added) == 1
    written = written.replace(added, "")
    first_track = original.index("<Track", original.index('<Function ID="1" Type="Show"'))
    last_track_end = original.index("/>", original.index('<Track ID="7"')) + 2
    assert written.startswith(original[:first_track])
    assert written.endswith(original[last_track_end:])
    assert ('<Output Plugin="DMX USB" Name="FT232R USB UART (S/N: BH00M4PI)" UID="" Line="0">\n'
            '     <PluginParameters UniverseChannels="104"/>') in written


def test_new_audio_function_goes_in_the_engine_when_the_virtual_console_references_functions(folder):
    # QLC+ writes a slider's playback function as <Function>n</Function> in the Virtual Console.
    vc = ('  <Slider Caption="S" ID="0">\n   <Playback>\n    <Function>1</Function>\n'
          '   </Playback>\n  </Slider>\n')
    text = show_path(folder).read_text(encoding="utf-8").replace(
        " </VirtualConsole>", vc + " </VirtualConsole>")
    show_path(folder).write_text(text, encoding="utf-8")
    _, out = repair_and_save(folder)
    written = out.read_text(encoding="utf-8")
    assert written.index('<Function ID="6" Type="Audio"') < written.index("</Engine>")
    assert written.endswith(text[text.index(" </Engine>"):])
    assert load_show_file(out).show(MAIN_SHOW).audio_cues[0].function_id == 6


def test_a_timeline_reference_that_does_not_resolve_is_refused_before_writing(folder):
    text = show_path(folder).read_text(encoding="utf-8").replace(
        '<ShowFunction ID="4" StartTime="500"', '<ShowFunction ID="9" StartTime="500"')
    show_path(folder).write_text(text, encoding="utf-8")
    with pytest.raises(Refusal) as refused:
        repair_and_save(folder)
    assert "QLC+" in refused.value.message and '"Lights"' in refused.value.message
    assert not (new_mix(folder).parent / "Show - repaired.qxw").exists()


def test_repair_result_reports_outcomes_music_map_gaps_and_coverage(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    assert result.show_name == "Main"
    outcomes = {c.cue_id: c.outcome.outcome for c in result.cues}
    assert outcomes == {"3:0": Outcome.MOVED, "3:1": Outcome.CUT, "3:2": Outcome.MOVED,
                        "3:3": Outcome.MOVED}
    cut = next(c for c in result.cues if c.cue_id == "3:1")
    assert (cut.function_name, cut.track_name, cut.start_ms) == ("Chase", "Lights", 27000.0)
    assert abs(result.coverage_percent - 100 * 50 / 60) <= 1.0  # 50 of 60 s kept
    assert result.gaps == ()
    assert len(result.music_map.segments) == 2
    assert result.warnings == ()


def test_only_the_part_of_the_file_the_audio_cue_plays_is_the_old_mix(folder):
    # The Audio Cue plays only the first 40 s of the 60 s file: the rest was never heard in the
    # Show, so it is not Old Mix music to find (D-029, as for stitched Audio Cues).
    text = show_path(folder).read_text(encoding="utf-8").replace(
        '<ShowFunction ID="2" StartTime="2000" Duration="60000"',
        '<ShowFunction ID="2" StartTime="2000" Duration="40000"')
    show_path(folder).write_text(text, encoding="utf-8")
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    assert all(s.old.end_ms <= 40000.0 + TOLERANCE_MS for s in result.music_map.segments)
    assert abs(result.coverage_percent - 100 * 30 / 40) <= 1.0  # 0-20 s and 30-40 s of 40 s


def test_a_cue_after_the_file_ends_but_inside_a_longer_audio_cue_follows_the_new_end(folder):
    # The Audio Cue is 70 s on the timeline but its file plays only 60 s, so the Old Mix ends
    # at 60 s. A Cue at Show 66 s (4 s after the music ends) keeps that offset from the New
    # Mix end, 50 s, so it lands at 2 + 50 + 4 = 56 s, Moved since the old ending survives (D-035).
    text = show_path(folder).read_text(encoding="utf-8").replace(
        '<ShowFunction ID="2" StartTime="2000" Duration="60000"',
        '<ShowFunction ID="2" StartTime="2000" Duration="70000"').replace(
        '<ShowFunction ID="4" StartTime="500" Duration="1000" Color="#646464"/>',
        '<ShowFunction ID="4" StartTime="500" Duration="1000" Color="#646464"/>\n'
        '    <ShowFunction ID="3" StartTime="66000" Duration="1000" Color="#646464"/>')
    show_path(folder).write_text(text, encoding="utf-8")
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    tail = next(c for c in result.cues if c.cue_id == "3:4").outcome
    assert tail.outcome is Outcome.MOVED, tail
    assert abs(tail.start_ms - 56000.0) <= TOLERANCE_MS


def test_low_match_warns_but_never_blocks_saving(folder):
    write_wav(new_mix(folder), music(50.0, RATE, seed=99))  # a different song
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    assert result.coverage_percent < 25
    (low,) = [w for w in result.warnings if w.kind is repair.WarningKind.LOW_MATCH]
    assert "right New Mix" in low.message
    out = new_mix(folder).parent / "Show - repaired.qxw"
    repair.save(result, out)
    assert len(load_show_file(out).show(MAIN_SHOW).audio_cues) == 1


def test_moved_cues_that_now_overlap_are_left_as_placed_and_warned_about(folder):
    # Pre-show "Flicker" runs 1.5-27.5 s and stays put (before the Audio Cue); "Chase" at
    # 37 s (Old Mix 35 s) moves 10 s earlier to 27 s, into it.
    text = show_path(folder).read_text(encoding="utf-8").replace(
        '<Track ID="7" Name="Empty" isMute="1"/>',
        '<Track ID="7" Name="Extra" isMute="0">\n'
        '    <ShowFunction ID="3" StartTime="1500" Duration="26000" Color="#646464"/>\n'
        '    <ShowFunction ID="4" StartTime="37000" Duration="1000" Color="#646464"/>\n'
        '   </Track>')
    show_path(folder).write_text(text, encoding="utf-8")
    result, out = repair_and_save(folder)
    (overlap,) = [w for w in result.warnings if w.kind is repair.WarningKind.OVERLAP]
    assert '"Flicker"' in overlap.message and '"Chase"' in overlap.message
    assert "0:01.500" in overlap.message and "0:27.000" in overlap.message
    extra = next(t for t in load_show_file(out).show(MAIN_SHOW).tracks if t.name == "Extra")
    assert abs(extra.items[1].start_ms - 27000) <= TOLERANCE_MS


def test_load_lists_every_show_with_any_refusal(folder):
    (folder / "show" / "Song (v1).wav").rename(folder / "show" / "moved away.wav")
    loaded = repair.load(show_path(folder))
    assert [(s.function_id, s.name, s.cue_count) for s in loaded.shows] == [
        (1, "Main", 4), (5, "Other", 1)]
    assert all("Song (v1).wav" in s.refusal.message for s in loaded.shows)


def test_load_refuses_a_file_that_is_not_a_show(tmp_path):
    (tmp_path / "notes.qxw").write_text("hello", encoding="utf-8")
    with pytest.raises(Refusal) as refused:
        repair.load(tmp_path / "notes.qxw")
    assert "not a QLC+ show file" in refused.value.message


def test_running_out_of_memory_is_refused_in_plain_language(folder, monkeypatch):
    # D-053: no show-length limit; a pair too long for this computer's memory gets a plain
    # message. numpy raises MemoryError when an array cannot be allocated.
    from audiosequencer.repair import service

    def out_of_memory(old, new):
        raise MemoryError("Unable to allocate 4.66 GiB for an array with shape (12000, 13000)")

    monkeypatch.setattr(service, "build_music_map", out_of_memory)
    with pytest.raises(Refusal) as refused:
        repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    message = refused.value.message
    assert "memory" in message and "Your original files were not changed." in message
    assert "GiB" not in message and "array" not in message


def no_audio_cue(folder):
    text = show_path(folder).read_text(encoding="utf-8").replace(
        '    <ShowFunction ID="2" StartTime="2000" Duration="60000" Color="#608053"/>\n', "")
    show_path(folder).write_text(text, encoding="utf-8")
    return show_path(folder), MAIN_SHOW, new_mix(folder)


def missing_old_mix(folder):
    (folder / "show" / "Song (v1).wav").unlink()
    return show_path(folder), MAIN_SHOW, new_mix(folder)


def unsupported_new_mix(folder):
    (folder / "new mix" / "Song.m4a").write_bytes(b"not really")
    return show_path(folder), MAIN_SHOW, folder / "new mix" / "Song.m4a"


def missing_new_mix(folder):
    return show_path(folder), MAIN_SHOW, folder / "new mix" / "gone.wav"


def unknown_show(folder):
    return show_path(folder), 42, new_mix(folder)


def corrupt_new_mix(folder):
    new_mix(folder).write_bytes(b"RIFF....WAVEjunk")
    return show_path(folder), MAIN_SHOW, new_mix(folder)


@pytest.mark.parametrize("case, says", [
    (no_audio_cue, "no Audio Cue"),
    (missing_old_mix, "Song (v1).wav"),
    (unsupported_new_mix, "convert to WAV or MP3"),
    (missing_new_mix, "gone.wav"),
    (unknown_show, "no longer in Show.qxw"),
    (corrupt_new_mix, "could not be read as audio"),
])
def test_refusals_surface_through_the_seam_in_plain_language(folder, case, says):
    with pytest.raises(Refusal) as refused:
        repair.repair(*case(folder))
    message = refused.value.message
    assert says in message
    assert "Traceback" not in message and "Error" not in message


def test_saving_where_it_cannot_be_written_is_refused_in_plain_language(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    with pytest.raises(Refusal) as refused:
        repair.save(result, folder / "no such folder" / "Show - repaired.qxw")
    assert "could not be saved" in refused.value.message


def test_relative_path_is_taken_as_given_not_through_links(folder):
    """A New Mix reached through a link (say, an alias into a shared drive) stays beside the show."""
    linked = folder / "linked"
    linked.mkdir()
    (linked / "Mix.wav").symlink_to(new_mix(folder))
    result = repair.repair(show_path(folder), MAIN_SHOW, linked / "Mix.wav")
    repair.save(result, linked / "Show - repaired.qxw")
    assert "<Source>Mix.wav</Source>" in (linked / "Show - repaired.qxw").read_text(encoding="utf-8")
