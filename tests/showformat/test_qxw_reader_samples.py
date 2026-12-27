"""The reader on the user's real QLC+ files (read in place, never modified)."""
from audiosequencer.showformat import OldMixAudioMissing, load_show_file


def test_ffnight_reads_one_repairable_show(samples_dir):
    (show,) = load_show_file(samples_dir / "FFNight.qxw").shows
    assert (show.function_id, show.name, show.refusal, show.has_flagged_track) == (
        1, "RaftaarV8", None, False)
    assert len(show.cues) == 85
    assert [(a.start_ms, a.duration_ms, a.path) for a in show.audio_cues] == [
        (0.0, 542725.0, samples_dir / "Raftaar Jhalak Backdrop.wav")]
    assert min(c.start_ms for c in show.cues) == 5610.0


def test_legends_finale_names_its_missing_mp3(samples_dir):
    (show,) = load_show_file(samples_dir / "Legends Finale.qxw").shows
    assert len(show.cues) == 125
    assert isinstance(show.refusal, OldMixAudioMissing)
    assert str(samples_dir / "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).mp3") in show.refusal.message
