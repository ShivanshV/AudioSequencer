"""The window, headless: it builds, is styled from the design tokens for the system light or dark
scheme, and Repair saves the repaired copy straight away (D-055). The look itself is still checked
by hand (SPEC "Testing")."""
import os
import shutil
import sys
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QThread  # noqa: E402
from PySide6.QtGui import QColor, QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QTextEdit, QWidget  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent.parent / "repair"))
from test_repair_single_audio_cue import (  # noqa: E402,F401  (fixtures)
    folder, new_mix, old_music, show_path)

from test_repair_flagged_and_save_safety import CROSSING, add_to_lights  # noqa: E402

import audiosequencer.tokens as tokens  # noqa: E402
from audiosequencer.gui import theme  # noqa: E402
from audiosequencer.gui.app import MainWindow, reveal_command  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "showformat" / "fixtures"


def app() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _qt_app():
    app()


class FakeDesktop:
    """Stands in for the platform: records what would have been opened or revealed."""

    def __init__(self):
        self.opened, self.revealed = [], []

    def open_file(self, path: Path) -> None:
        self.opened.append(path)

    def reveal(self, path: Path) -> None:
        self.revealed.append(path)


def palette(dark: bool) -> QPalette:
    window, text = (QColor("#1e1e1e"), QColor("#f0f0f0")) if dark else \
        (QColor("#f0f0f0"), QColor("#101010"))
    p = QPalette()
    for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
        p.setColor(role, window)
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText):
        p.setColor(role, text)
    return p


def wait_for_repair(window: MainWindow, seconds: float = 120.0) -> None:
    deadline = time.monotonic() + seconds
    while window._busy():
        assert time.monotonic() < deadline, "Repair did not finish"
        app().processEvents()
        time.sleep(0.01)
    app().processEvents()


def test_main_window_builds_and_closes():
    window = MainWindow()
    window.show()
    app().processEvents()
    assert window.close()


def assert_follows_palette(window: MainWindow, scheme: str) -> None:
    """Colours come from one app-wide stylesheet built from the design tokens for the system's
    scheme (M5, D-084). No widget sets its own colours (the low-match warning is in the app's
    warning style, #30), and no rich text carries colour (the old summary's ``color: #222`` was
    unreadable on a dark base)."""
    p = tokens.palette(scheme)
    assert app().styleSheet() == theme.stylesheet(p)
    assert window.styleSheet() == ""
    for w in window.findChildren(QWidget):
        assert "color" not in w.styleSheet() and "background" not in w.styleSheet(), w
        if isinstance(w, QTextEdit):
            assert "color" not in w.toHtml().lower(), w
        if isinstance(w, QLabel):
            assert "color" not in w.text().lower(), w.text()
    assert window._lead.palette().color(QPalette.ColorRole.WindowText) == QColor(p.text)


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def system_scheme(request):
    """A system palette in light or dark; offscreen Qt reports no colour scheme, so the theme
    reads it off the palette."""
    original = app().palette()
    app().setPalette(palette(request.param))
    yield "dark" if request.param else "light"
    app().setPalette(original)


def test_text_and_backgrounds_follow_the_system_palette(system_scheme):
    window = MainWindow()
    window.show()
    app().processEvents()
    assert_follows_palette(window, system_scheme)
    window.close()


def test_repair_saves_the_copy_beside_the_new_mix_and_offers_the_report_and_the_folder(
        folder, monkeypatch, system_scheme):
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda *a, **k: pytest.fail("Repair must not ask where to save"))
    desktop = FakeDesktop()
    window = MainWindow(desktop=desktop)
    window.choose_show_file(show_path(folder))
    window.choose_new_mix(new_mix(folder))
    assert not window._open_report_button.isVisible() or not window._open_report_button.isEnabled()
    window._repair_button.click()
    wait_for_repair(window)

    saved = folder / "new mix" / "Show (repaired).qxw"
    report = folder / "new mix" / "Show (repaired) - report.html"
    assert saved.is_file() and report.is_file()
    assert window.screen_name() == "result"
    assert saved.name in window._result.saved.text()
    # EXPECTED_LIGHTS: the Chaser at 27 s is cut
    assert {k: v.text() for k, v in window._result.counts.items()} == {"Moved": "3", "Cut": "1", "Flagged": "0"}
    assert window._open_report_button.isEnabled() and window._reveal_button.isEnabled()
    window._open_report_button.click()
    window._reveal_button.click()
    assert desktop.opened == [report] and desktop.revealed == [saved]
    assert_follows_palette(window, system_scheme)

    window._result.again_button.click()
    window.choose_new_mix(new_mix(folder))
    window._repair_button.click()  # a second Repair never overwrites the first copy
    wait_for_repair(window)
    assert (folder / "new mix" / "Show (repaired 2).qxw").is_file()
    window.close()


def test_a_repair_with_flagged_cues_shows_the_count_without_extra_instructions(folder):
    add_to_lights(folder, CROSSING)
    window = MainWindow(desktop=FakeDesktop())
    window.choose_show_file(show_path(folder))
    window.choose_new_mix(new_mix(folder))
    window._repair_button.click()
    wait_for_repair(window)

    assert window._result.counts["Flagged"].text() == "1"
    shown = " ".join(label.text() for label in window._result.findChildren(QLabel))
    assert "unmute" not in shown.lower() and "Flagged Track" not in shown
    window.close()


def test_the_stage_line_names_each_stage_in_order_on_the_ui_thread(folder):
    window = MainWindow(desktop=FakeDesktop())
    window.choose_show_file(show_path(folder))
    window.choose_new_mix(new_mix(folder))
    # Record the stage line from the label's side, so the window's own stage slot is what runs
    # (a slot overridden in a Python subclass is called on the emitting thread by PySide6).
    texts, threads = [], []
    label = window._stage_line.name

    def recording_set_text(text: str) -> None:
        texts.append(text)
        threads.append(QThread.currentThread() == QApplication.instance().thread())
        QLabel.setText(label, text)

    label.setText = recording_set_text
    window._repair_button.click()
    wait_for_repair(window)

    stages = [t for t in texts if t != "Starting…"]
    assert stages == ["Reading the show…", "Loading the music…", "Matching old to new…",
                      "Placing Cues…", "Saving…"]
    assert all(threads), "the stage line was set off the UI thread"
    assert not any("%" in t for t in texts)
    assert window.screen_name() == "result"
    window.close()


def test_choosing_another_show_drops_the_result(tmp_path):
    shutil.copy(FIXTURES / "two_shows.qxw", tmp_path / "two_shows.qxw")
    for rel in ("Song A.wav", "music/Finale.mp3", "mix.wav"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(b"")
    window = MainWindow(desktop=FakeDesktop())
    window.choose_show_file(tmp_path / "two_shows.qxw")
    window.choose_new_mix(tmp_path / "mix.wav")
    window._saved = object()  # stands in for a finished, saved Repair of the first Show
    window._update_controls()
    assert window._open_report_button.isEnabled() and window.screen_name() == "result"
    window._picker.setCurrentIndex(1)
    app().processEvents()
    assert window._saved is None
    assert not window._open_report_button.isEnabled() and window.screen_name() == "inputs"
    window.close()


@pytest.mark.parametrize("platform, expected", [
    ("darwin", ["open", "-R", "/a b/Show (repaired).qxw"]),
    ("win32", ["explorer", "/select,/a b/Show (repaired).qxw"]),
    ("linux", None)])
def test_reveal_selects_the_file_in_finder_or_explorer(platform, expected):
    assert reveal_command(Path("/a b/Show (repaired).qxw"), platform) == expected
