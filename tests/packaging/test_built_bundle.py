"""The built app (M4, D-056): under 150 MB, one folder with Qt as separate libraries (ADR 0002),
and it runs and repairs a show with no Python environment. Skipped unless a build exists:
``python packaging/build.py`` makes one in ``dist/`` (or point AUDIOSEQ_BUILD at a bundle).
Opening on a clean machine after the one-time OS override is still checked by hand (SPEC M4).
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "repair"))
from test_repair_single_audio_cue import (  # noqa: E402,F401  (fixtures)
    EXPECTED_LIGHTS, folder, lights, new_mix, old_music, show_path)

REPO = Path(__file__).resolve().parents[2]
LIMIT_BYTES = 150 * 1024 * 1024
MAIN_SHOW = 1


def _default_bundle() -> Path:
    name = "AudioSequencer.app" if sys.platform == "darwin" else "AudioSequencer"
    return REPO / "dist" / name


@pytest.fixture(scope="module")
def bundle() -> Path:
    path = Path(os.environ.get("AUDIOSEQ_BUILD") or _default_bundle())
    if not path.exists():
        pytest.skip(f"no build at {path} (run python packaging/build.py)")
    return path


def executable(bundle: Path) -> Path:
    if bundle.suffix == ".app":
        return bundle / "Contents" / "MacOS" / "AudioSequencer"
    return bundle / ("AudioSequencer.exe" if sys.platform == "win32" else "AudioSequencer")


def size_of(path: Path) -> int:
    return sum(f.lstat().st_size for f in path.rglob("*") if f.is_file() and not f.is_symlink())


def clean_env() -> dict[str, str]:
    """No sign of the dev environment: no venv, no PYTHONPATH, no Python on PATH."""
    keep = ("HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "USERPROFILE", "LANG")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env["PATH"] = os.pathsep.join(["/usr/bin", "/bin"] if os.name != "nt"
                                  else [os.environ.get("SYSTEMROOT", r"C:\Windows") + r"\System32"])
    env["QT_QPA_PLATFORM"] = "offscreen"
    return env


def test_unpacked_build_is_under_150_mb(bundle):
    assert size_of(bundle) < LIMIT_BYTES, f"{size_of(bundle) / 2**20:.1f} MB"


def test_archive_is_under_150_mb_when_built():
    archives = [p for p in (REPO / "dist").glob("AudioSequencer-*") if p.suffix in (".dmg", ".zip")]
    if not archives:
        pytest.skip("no .dmg or .zip in dist/")
    for archive in archives:
        assert archive.stat().st_size < LIMIT_BYTES, archive.name


def test_qt_is_shipped_as_separate_libraries_not_linked_in(bundle):
    """One folder, not one file: QtCore is its own replaceable library (LGPL, ADR 0002)."""
    names = {p.name for p in bundle.rglob("*")}
    assert names & {"QtCore", "QtCore.framework", "Qt6Core.dll", "libQt6Core.so.6"}, sorted(names)[:50]


def test_unused_qt_modules_are_left_out(bundle):
    unused = ("QtWebEngine", "Qt3D", "QtQuick", "QtQml", "QtMultimedia", "QtPdf", "QtCharts",
              "QtDataVisualization", "QtBluetooth", "QtSql")
    shipped = sorted({p.name for p in bundle.rglob("*") if any(u in p.name for u in unused)})
    assert shipped == []


MIN_MACOS = (15, 0)  # README: first open via Open Anyway, macOS 15+ (D-056)


def minimum_macos(binary: Path) -> tuple[int, ...] | None:
    out = subprocess.run(["otool", "-arch", "arm64", "-l", str(binary)], capture_output=True,
                         text=True).stdout.split()
    for i, word in enumerate(out):
        if word == "minos":
            return tuple(int(p) for p in out[i + 1].split("."))
    return None


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS build only")
def test_every_library_runs_on_the_oldest_macos_the_readme_supports(bundle):
    """PySide6 wheels can need a newer macOS than their tag says (6.12: macOS 26)."""
    libraries = [p for p in bundle.rglob("*") if p.is_file() and not p.is_symlink()
                 and (p.suffix in (".so", ".dylib") or p.parent.name == "MacOS")]
    too_new = sorted(str(p.relative_to(bundle)) for p in libraries
                     if (minimum_macos(p) or (0,)) > MIN_MACOS)
    assert too_new == []


def test_built_app_repairs_a_show_without_python(bundle, folder):
    run = subprocess.run([str(executable(bundle)), "--repair", str(show_path(folder)), str(MAIN_SHOW),
                          str(new_mix(folder))], env=clean_env(), capture_output=True, text=True,
                         timeout=300)
    assert run.returncode == 0, run.stderr
    saved = new_mix(folder).parent / "Show (repaired).qxw"
    assert saved.is_file(), run.stdout
    report = new_mix(folder).parent / "Show (repaired) - report.html"
    assert "<header><svg" in report.read_text(encoding="utf-8")  # the app icon, read in the build
    written = lights(saved)
    assert [f for f, _, _ in written] == [f for f, _ in EXPECTED_LIGHTS]
    assert all(abs(s - e) <= 50.0 for (_, s, _), (_, e) in zip(written, EXPECTED_LIGHTS)), written


def test_built_app_opens_its_window_and_stays_open(bundle):
    proc = subprocess.Popen([str(executable(bundle))], env=clean_env(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        time.sleep(8)
        assert proc.poll() is None, proc.communicate()[1]
    finally:
        proc.kill()
        proc.wait()


def test_files_no_window_here_needs_are_left_out(bundle):
    """Software OpenGL (the window is drawn without OpenGL), Qt's own translations (the app is
    in English only) and scipy (the engine resamples with numpy) would put Windows over 150 MB."""
    shipped = sorted(str(p.relative_to(bundle)) for p in bundle.rglob("*")
                     if p.name == "opengl32sw.dll" or p.suffix == ".qm"
                     or p.name in ("scipy", "scipy.libs"))
    assert shipped == []


def test_the_window_icons_and_the_svg_plugin_are_shipped(bundle):
    """The window's SVG icons are read beside the gui package and drawn by Qt's SVG image plugin
    (M5 #28); the QtSvg Python module itself stays out."""
    names = {p.name for p in bundle.rglob("*")}
    icons = {p.name for p in bundle.rglob("*.svg") if p.parent.name == "icons"}
    assert {"check.svg", "chevron.svg", "new-mix.svg", "refused.svg", "show-file.svg"} <= icons
    assert names & {"libqsvg.dylib", "qsvg.dll", "libqsvg.so"}, "Qt's SVG image plugin is missing"


def test_the_app_icon_is_in_the_build(bundle):
    """The app icon drawing (window icon, Report header) is shipped; on macOS the bundle also
    carries the .icns that Finder and the Dock show (M5 #31). The Windows .exe icon resource and
    the look in the Dock and taskbar are checked by hand."""
    assert any(p.name == "app-icon.svg" and p.parent.name == "audiosequencer"
               for p in bundle.rglob("app-icon.svg"))
    if bundle.suffix == ".app":
        import plistlib
        plist = plistlib.loads((bundle / "Contents" / "Info.plist").read_bytes())
        icon = bundle / "Contents" / "Resources" / plist["CFBundleIconFile"]
        icon = icon if icon.suffix else icon.with_suffix(".icns")
        assert icon.is_file() and icon.read_bytes()[:4] == b"icns"
