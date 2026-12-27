"""The build script's file names match the README's Download section (D-056)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "build", Path(__file__).resolve().parents[2] / "packaging" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def test_macos_download_is_an_arm64_dmg():
    assert build.archive_name("darwin", "v0.1.0") == "AudioSequencer-v0.1.0-macos-arm64.dmg"


def test_windows_download_is_a_zip():
    assert build.archive_name("win32", "v0.1.0") == "AudioSequencer-v0.1.0-windows-x64.zip"
