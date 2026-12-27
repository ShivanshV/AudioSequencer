import numpy as np
import pytest

from audiosequencer.engine import ANALYSIS_RATE, load_audio
from audiosequencer.refusals import Refusal, UnsupportedAudioFormat
from synth import write_audio


@pytest.mark.parametrize("suffix", [".wav", ".mp3", ".flac", ".ogg"])
@pytest.mark.parametrize("rate", [44100, 48000])
def test_supported_formats_load_to_mono_with_exact_length(tmp_path, suffix, rate):
    seconds = 3.217
    path = write_audio(tmp_path / f"mix{suffix}", frames=round(seconds * rate), rate=rate, channels=2)

    audio = load_audio(path)

    assert audio.samples.ndim == 1
    assert audio.rate == ANALYSIS_RATE
    assert abs(audio.length_ms - seconds * 1000) < 1.0
    assert abs(len(audio.samples) / audio.rate * 1000 - audio.length_ms) < 1.0
    assert np.abs(audio.samples).max() > 0.1


@pytest.mark.parametrize("rate", [44100, 48000, 96000, 8000])
def test_resampling_matches_scipys_resample_poly(tmp_path, rate):
    """The engine resamples in numpy (no scipy in the app); scipy is the reference here."""
    from math import gcd

    import soundfile as sf
    from scipy.signal import resample_poly

    path = write_audio(tmp_path / "mix.wav", frames=round(1.3 * rate), rate=rate, channels=1)
    data, _ = sf.read(str(path), dtype="float32")
    g = gcd(ANALYSIS_RATE, rate)
    expected = resample_poly(data, ANALYSIS_RATE // g, rate // g)

    samples = load_audio(path).samples

    assert samples.shape == expected.shape
    assert np.max(np.abs(samples - expected)) < 1e-5


def test_extension_case_does_not_matter(tmp_path):
    path = write_audio(tmp_path / "MIX.WAV", frames=44100)
    assert abs(load_audio(path).length_ms - 1000) < 1.0


@pytest.mark.parametrize("name", ["mix.m4a", "mix.aac", "mix.aiff"])
def test_unsupported_formats_are_refused_with_conversion_advice(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(b"\x00" * 1024)

    with pytest.raises(UnsupportedAudioFormat) as err:
        load_audio(path)

    assert "convert to WAV or MP3" in err.value.message
    assert name in err.value.message


def test_missing_file_is_refused_naming_the_path(tmp_path):
    path = tmp_path / "gone.wav"
    with pytest.raises(Refusal) as err:
        load_audio(path)
    assert str(path) in err.value.message


def test_corrupt_file_is_refused_in_plain_language(tmp_path):
    path = tmp_path / "broken.mp3"
    path.write_bytes(b"not audio at all" * 64)
    with pytest.raises(Refusal) as err:
        load_audio(path)
    assert "broken.mp3" in err.value.message
    assert "Traceback" not in err.value.message


def test_real_sample_loads(samples_dir):
    wavs = sorted(samples_dir.glob("*.wav"))
    if not wavs:
        pytest.skip("no .wav in samples")
    audio = load_audio(wavs[0])
    assert audio.samples.ndim == 1 and audio.length_ms > 10_000
