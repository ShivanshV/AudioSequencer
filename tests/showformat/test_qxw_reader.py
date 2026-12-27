"""Show format seam: reading a QLC+ .qxw into format-free Shows, Cues, Audio Cues and refusals."""
import shutil
from pathlib import Path

import pytest

from audiosequencer.showformat import (
    BeatTimedShow, NoAudioCue, OldMixAudioMissing, OverlappingAudioCues, ShowFileUnreadable,
    load_show_file)

FIXTURES = Path(__file__).parent / "fixtures"


def copy_fixture(name: str, tmp_path: Path, audio: tuple[str, ...] = ()) -> Path:
    """Copy a fixture into ``tmp_path`` and create the (empty) audio files it should find."""
    target = tmp_path / name
    shutil.copy(FIXTURES / name, target)
    for rel in audio:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(b"")
    return target


def test_multi_show_file_lists_every_show(tmp_path):
    path = copy_fixture("two_shows.qxw", tmp_path, audio=("Song A.wav", "music/Finale.mp3"))
    shows = load_show_file(path).shows
    assert [s.name for s in shows] == ["Opening & Intro", "Finale"]


def test_cues_have_show_times_in_ms_and_unique_ids(tmp_path):
    path = copy_fixture("two_shows.qxw", tmp_path, audio=("Song A.wav", "music/Finale.mp3"))
    show = load_show_file(path).shows[0]
    assert sorted((c.start_ms, c.duration_ms) for c in show.cues) == [
        (5000.0, 2500.0), (28960.0, 112.0), (29217.0, 113.0)]
    assert len({c.id for c in show.cues}) == 3


def test_audio_cues_have_times_and_paths_resolved_beside_the_show_file(tmp_path):
    path = copy_fixture("two_shows.qxw", tmp_path, audio=("Song A.wav", "music/Finale.mp3"))
    opening, finale = load_show_file(path).shows
    assert [(a.start_ms, a.duration_ms, a.path) for a in opening.audio_cues] == [
        (1000.0, 60000.0, tmp_path / "Song A.wav")]
    # Duration 0 on the timeline means "the function's own length" (QLC+ ShowFunction::duration).
    assert [(a.start_ms, a.duration_ms, a.path) for a in finale.audio_cues] == [
        (0.0, 30000.0, tmp_path / "music" / "Finale.mp3")]
    assert [(c.start_ms, c.duration_ms) for c in finale.cues] == [(12000.0, 3000.0)]


def refusal_of(path: Path):
    """The one Show's refusal, after checking ``raise_if_refused`` raises that same refusal."""
    (show,) = load_show_file(path).shows
    if show.refusal is not None:
        with pytest.raises(type(show.refusal)):
            show.raise_if_refused()
    return show.refusal


def test_show_without_an_audio_cue_is_refused(tmp_path):
    refusal = refusal_of(copy_fixture("no_audio_cue.qxw", tmp_path, audio=("a.wav", "b.wav")))
    assert isinstance(refusal, NoAudioCue)
    assert refusal.message == ('The Show "No Music" has no Audio Cue, so there is no music to '
                               "repair it against. Add the song to its timeline in QLC+ first.")


def test_overlapping_audio_cues_are_refused(tmp_path):
    refusal = refusal_of(copy_fixture("overlapping_audio_cues.qxw", tmp_path, audio=("a.wav", "b.wav")))
    assert isinstance(refusal, OverlappingAudioCues)
    assert refusal.message == ('The Show "Overlap" has Audio Cues that overlap: "b.wav" starts at '
                               '0:59.000, before "a.wav" ends at 1:00.000. Move them apart in QLC+ '
                               "so the music plays one song at a time, then try again.")


def test_audio_cues_in_sequence_are_not_refused_and_come_in_timeline_order(tmp_path):
    (show,) = load_show_file(copy_fixture("stitched_audio_cues.qxw", tmp_path,
                                          audio=("a.wav", "b.wav"))).shows
    assert show.refusal is None
    assert [(a.start_ms, a.path.name) for a in show.audio_cues] == [(0.0, "a.wav"), (65000.0, "b.wav")]


def test_missing_old_mix_audio_is_refused_naming_the_path_looked_for(tmp_path):
    path = copy_fixture("two_shows.qxw", tmp_path, audio=("Song A.wav",))
    opening, finale = load_show_file(path).shows
    assert opening.refusal is None
    assert isinstance(finale.refusal, OldMixAudioMissing)
    looked_for = tmp_path / "music" / "Finale.mp3"
    assert finale.refusal.message == (
        f'The music for the Show "Finale" is missing. Its Audio Cue "Finale.mp3" plays '
        f"{looked_for}, and no file is there. Put the file back, or fix the Audio Cue in QLC+.")


def test_beat_timed_show_is_refused(tmp_path):
    # QLC+ 5.3.1 show.cpp: TimeDivision Type is "Time" or BPM_4_4 / BPM_3_4 / BPM_2_4.
    refusal = refusal_of(copy_fixture("beat_timed.qxw", tmp_path, audio=("a.wav", "b.wav")))
    assert isinstance(refusal, BeatTimedShow)
    assert refusal.message == ('The Show "In Beats" is timed in beats (4/4), which this version '
                               "can't repair yet: only Shows timed in minutes and seconds "
                               "are supported.")


def test_existing_flagged_track_is_reported_not_refused_and_its_cues_are_cues(tmp_path):
    (show,) = load_show_file(copy_fixture("prior_flagged_track.qxw", tmp_path,
                                          audio=("a.wav", "b.wav"))).shows
    assert show.refusal is None
    assert show.has_flagged_track
    assert sorted(c.start_ms for c in show.cues) == [1000.0, 7000.0]  # D-048


def test_show_without_flagged_track_reports_none(tmp_path):
    path = copy_fixture("two_shows.qxw", tmp_path, audio=("Song A.wav", "music/Finale.mp3"))
    assert [s.has_flagged_track for s in load_show_file(path).shows] == [False, False]


@pytest.mark.parametrize("content", [b"", b"just some text", b"\xff\xfe not utf-8"])
def test_file_that_is_not_a_show_file_is_refused(tmp_path, content):
    path = tmp_path / "broken.qxw"
    path.write_bytes(content)
    with pytest.raises(ShowFileUnreadable) as caught:
        load_show_file(path)
    assert "broken.qxw" in caught.value.message


def test_missing_show_file_is_refused_naming_it(tmp_path):
    with pytest.raises(ShowFileUnreadable) as caught:
        load_show_file(tmp_path / "gone.qxw")
    assert str(tmp_path / "gone.qxw") in caught.value.message


def test_text_ranges_locate_each_element_for_in_place_edits(tmp_path):
    # ADR 0001: the writer (#9) splices edits into the original text at these ranges.
    path = copy_fixture("two_shows.qxw", tmp_path, audio=("Song A.wav", "music/Finale.mp3"))
    show_file = load_show_file(path)
    text = show_file.text
    assert text == path.read_bytes().decode("utf-8")
    opening = show_file.show(1)
    locked = next(i for i in opening.items if i.locked)
    assert text[locked.tag.start:locked.tag.end] == (
        '<ShowFunction ID="4" StartTime="5000" Duration="2500" Color="#646464" Locked="1"/>')
    assert [i.locked for i in opening.items] == [False, False, True, False]
    empty = opening.tracks[-1]
    assert (empty.id, empty.name, empty.muted, empty.items) == (7, "Empty", True, ())
    assert text[empty.element.start:empty.element.end] == '<Track ID="7" Name="Empty" isMute="1"/>'
    assert text[opening.element.start:opening.element.end].startswith('<Function ID="1" Type="Show"')
    assert text[opening.element.start:opening.element.end].endswith("</Function>")
    assert show_file.max_function_id == 5


def test_windows_line_endings_are_kept_in_the_text(tmp_path):
    path = tmp_path / "crlf.qxw"
    path.write_bytes((FIXTURES / "stitched_audio_cues.qxw").read_bytes().replace(b"\n", b"\r\n"))
    for name in ("a.wav", "b.wav"):
        (tmp_path / name).write_bytes(b"")
    show_file = load_show_file(path)
    assert show_file.text.count("\r\n") == (FIXTURES / "stitched_audio_cues.qxw").read_text().count("\n")
    assert show_file.shows[0].refusal is None


def test_virtual_console_function_references_do_not_hide_engine_functions(tmp_path):
    # QLC+ saves a VC button's function as <Function ID="n"/> and a slider's playback as
    # <Function>n</Function>, both outside <Engine>. Neither is a function definition.
    text = (FIXTURES / "two_shows.qxw").read_text()
    vc = ('  <Button Caption="Go" ID="0">\n   <Function ID="1"/>\n  </Button>\n'
          '  <Button Caption="Music" ID="1">\n   <Function ID="5"/>\n  </Button>\n'
          '  <Slider Caption="S" ID="2">\n   <Playback>\n    <Function>0</Function>\n'
          '   </Playback>\n  </Slider>\n')
    text = text.replace(" <VirtualConsole>\n", " <VirtualConsole>\n" + vc, 1)
    path = tmp_path / "vc.qxw"
    path.write_text(text)
    for rel in ("Song A.wav", "music/Finale.mp3"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(b"")
    show_file = load_show_file(path)
    assert [s.name for s in show_file.shows] == ["Opening & Intro", "Finale"]
    assert [(a.start_ms, a.path.name) for a in show_file.show(1).audio_cues] == [(1000.0, "Song A.wav")]
    assert [a.path.name for a in show_file.show(2).audio_cues] == ["Finale.mp3"]
    assert all(s.refusal is None for s in show_file.shows)
    assert show_file.max_function_id == 5
