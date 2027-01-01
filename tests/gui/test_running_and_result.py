"""The Running and Result screens (M5 #30): named stages while the inputs are locked, the result in
place of the inputs with large outcome counts and the warnings in one notice (no yellow banner),
Open report and Show in Finder or Explorer, "Repair another" keeping the show file and Show, refusals
inline above Repair, and only something unexpected in a dialog with no exception text.

The Repair seam is replaced by stand-ins here so each state can be held and inspected; the real
Repair runs in test_window_smoke.py. How it looks is checked by hand against the mockup (D-049).
"""
import os
import shutil
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QWidget  # noqa: E402

import audiosequencer.repair as repair  # noqa: E402
from audiosequencer.gui.app import UNEXPECTED, MainWindow  # noqa: E402
from audiosequencer.gui.screens import WARNINGS_MAX_HEIGHT  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "showformat" / "fixtures"
LOW = "Only 12% of the old music was found in the New Mix. Is this the right New Mix?"
OVERLAP = '"Strobe Hit 4" (Track 2, 2:41.300) and "Blackout" (Track 2, 2:41.420) overlap after the repair.'


def app() -> QApplication:
    return QApplication.instance() or QApplication([])


class FakeDesktop:
    def __init__(self):
        self.opened, self.revealed = [], []

    def open_file(self, path: Path) -> None:
        self.opened.append(path)

    def reveal(self, path: Path) -> None:
        self.revealed.append(path)


@pytest.fixture
def dialogs(monkeypatch):
    """Every dialog the window opens, as (title, message); none is expected unless a test says."""
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, message, *a, **k: shown.append((title, message)))
    return shown


@pytest.fixture
def files(tmp_path):
    shutil.copy(FIXTURES / "two_shows.qxw", tmp_path / "FFNight.qxw")
    (tmp_path / "Song A.wav").write_bytes(b"")
    (tmp_path / "mix.wav").write_bytes(b"")
    (tmp_path / "newer mix.wav").write_bytes(b"")
    return tmp_path


@pytest.fixture
def window(files, dialogs):
    app()
    w = MainWindow(desktop=FakeDesktop())
    w.show()
    w.choose_show_file(files / "FFNight.qxw")
    w.choose_new_mix(files / "mix.wav")
    app().processEvents()
    yield w
    release_all()
    wait_until_idle(w)
    w.close()


_gates: list[threading.Event] = []


def release_all() -> None:
    for gate in _gates:
        gate.set()
    _gates.clear()


def wait_until_idle(window: MainWindow, seconds: float = 10.0) -> None:
    deadline = time.monotonic() + seconds
    while window._busy():
        assert time.monotonic() < deadline, "Repair did not finish"
        app().processEvents()
        time.sleep(0.005)
    app().processEvents()


def pump_until(condition, seconds: float = 5.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        app().processEvents()
        time.sleep(0.005)


def fake_result(tmp: Path, *, counts=(3, 1, 0), warnings=(), save_warnings=()):
    result = SimpleNamespace(show_name="Opening & Intro", counts=repair.OutcomeCounts(*counts),
                             warnings=tuple(warnings))
    saved = repair.SaveResult(tmp / "FFNight (repaired).qxw", tuple(save_warnings),
                              tmp / "FFNight (repaired) - report.html")
    return result, saved


def stand_in(monkeypatch, *, result=None, refuse=None, refuse_save=None, crash=None, hold_at=None):
    """Replace the Repair seam: tell the stages, optionally stop at one until released, then
    return ``result``, refuse, or fail unexpectedly."""
    gate = threading.Event()
    _gates.append(gate)

    def fake_repair(show_path, show_id, new_mix_path, on_stage=None):
        for stage in list(repair.Stage)[:4]:
            on_stage(stage)
            if stage is hold_at:
                gate.wait(10)
        if refuse:
            raise repair.RepairFailed(refuse)
        if crash:
            raise crash
        return result[0]

    def fake_save(res, on_stage=None):
        on_stage(repair.Stage.SAVING)
        if hold_at is repair.Stage.SAVING:
            gate.wait(10)
        if refuse_save:
            raise repair.SaveFailed(refuse_save)
        return result[1]

    monkeypatch.setattr(repair, "repair", fake_repair)
    monkeypatch.setattr(repair, "save_repaired", fake_save)
    return gate


def visible_texts(widget: QWidget) -> list[str]:
    return [label.text() for label in widget.findChildren(QLabel) if label.isVisibleTo(widget) and label.text()]


# Running ---------------------------------------------------------------------------------------

def test_while_running_the_stage_name_takes_the_repair_buttons_place(window, files, monkeypatch):
    gate = stand_in(monkeypatch, result=fake_result(files), hold_at=repair.Stage.MATCHING)
    window._repair_button.click()
    pump_until(lambda: window._stage_line.name.text() == "Matching old to new…")
    assert window.screen_name() == "running"
    assert window._stage_line.isVisible() and not window._repair_button.isVisible()
    assert window._stage_line.count.text() == "Stage 3 of 5"
    assert not any("%" in t for t in visible_texts(window))
    assert not [b for b in window.findChildren(QWidget) if getattr(b, "text", None) and
                callable(b.text) and b.isVisible() and b.text() == "Cancel"]
    gate.set()
    wait_until_idle(window)
    assert window.screen_name() == "result"


def test_while_running_the_inputs_stay_in_view_but_locked(window, files, monkeypatch):
    gate = stand_in(monkeypatch, result=fake_result(files), hold_at=repair.Stage.LOADING_THE_MUSIC)
    window._repair_button.click()
    pump_until(lambda: window._stage_line.name.text() == "Loading the music…")
    for w in (window._show_zone, window._mix_zone, window._picker):
        assert w.isVisible() and not w.isEnabled(), w
    window.choose_new_mix(files / "newer mix.wav")  # a drop that arrives anyway changes nothing
    assert window._new_mix_path == files / "mix.wav"
    gate.set()
    wait_until_idle(window)


def test_the_saving_stage_is_named_too(window, files, monkeypatch):
    gate = stand_in(monkeypatch, result=fake_result(files), hold_at=repair.Stage.SAVING)
    window._repair_button.click()
    pump_until(lambda: window._stage_line.name.text() == "Saving…")
    assert window._stage_line.count.text() == "Stage 5 of 5"
    gate.set()
    wait_until_idle(window)


# Result ----------------------------------------------------------------------------------------

def test_the_result_replaces_the_inputs_with_large_coloured_counts(window, files, monkeypatch, dialogs):
    stand_in(monkeypatch, result=fake_result(files, counts=(50, 29, 6)))
    window._repair_button.click()
    wait_until_idle(window)
    screen = window._result
    assert window.screen_name() == "result"
    assert screen.isVisible() and not window._show_zone.isVisible() and not window._repair_button.isVisible()
    assert {k: v.text() for k, v in screen.counts.items()} == {"Moved": "50", "Cut": "29", "Flagged": "6"}
    sizes = {screen.counts[k].font().pixelSize() for k in screen.counts}
    assert sizes == {56}
    colours = {screen.counts[k].palette().color(screen.counts[k].foregroundRole()).name() for k in screen.counts}
    assert len(colours) == 3  # one colour per outcome
    assert screen.show_name.text() == "Opening & Intro"
    assert "FFNight (repaired).qxw" in screen.saved.text()
    assert not screen.warnings.isVisibleTo(screen)  # a clean Repair has no notice
    assert window._open_report_button.isVisible() and window._reveal_button.isVisible()
    assert window._open_report_button.hasFocus()
    assert dialogs == []


def test_open_report_and_show_in_finder_open_the_saved_files(window, files, monkeypatch):
    result = fake_result(files)
    stand_in(monkeypatch, result=result)
    window._repair_button.click()
    wait_until_idle(window)
    window._open_report_button.click()
    window._reveal_button.click()
    assert window._desktop.opened == [result[1].report_path]
    assert window._desktop.revealed == [result[1].path]


def test_warnings_show_in_one_notice_with_low_match_first_and_no_yellow_banner(window, files, monkeypatch):
    warnings = (repair.RepairWarning(repair.WarningKind.OVERLAP, OVERLAP),
                repair.RepairWarning(repair.WarningKind.LOW_MATCH, LOW))
    stand_in(monkeypatch, result=fake_result(files, warnings=warnings))
    window._repair_button.click()
    wait_until_idle(window)
    notice = window._result.warnings
    assert notice.isVisible()
    assert notice.messages() == [LOW, OVERLAP]
    assert not hasattr(window, "_banner")
    for w in window.findChildren(QWidget):  # every colour from the app stylesheet
        assert "#ffe08a" not in w.styleSheet().lower() and w.styleSheet() == "", w
    assert not notice.overflows() and notice.height() < WARNINGS_MAX_HEIGHT


def test_a_long_list_of_warnings_scrolls_inside_the_notice_and_fades(window, files, monkeypatch):
    warnings = [repair.RepairWarning(repair.WarningKind.OVERLAP, f"{OVERLAP} ({i})") for i in range(9)]
    stand_in(monkeypatch, result=fake_result(files, warnings=warnings[:8], save_warnings=warnings[8:]))
    window._repair_button.click()
    wait_until_idle(window)
    app().processEvents()
    notice = window._result.warnings
    assert len(notice.messages()) == 9  # save warnings included
    assert notice.overflows() and notice.height() == WARNINGS_MAX_HEIGHT
    assert notice.verticalScrollBar().maximum() > 0
    assert notice._fade.isVisible()
    buttons = window._open_report_button.mapTo(window, window._open_report_button.rect().bottomLeft())
    assert buttons.y() < window.height()  # the buttons stay on a 560 px window


def test_repair_another_keeps_the_show_file_and_show_and_clears_only_the_new_mix(window, files, monkeypatch):
    stand_in(monkeypatch, result=fake_result(files))
    window._picker.setCurrentIndex(0)
    window._repair_button.click()
    wait_until_idle(window)
    window._result.again_button.click()
    assert window.screen_name() == "inputs"
    assert window._show_path == files / "FFNight.qxw" and window._show_zone.state == "filled"
    assert window._picker.currentText().startswith("Opening & Intro")
    assert window._new_mix_path is None and window._mix_zone.state == "empty"
    assert window._why.text() == "Add the New Mix to repair."
    assert not window._repair_button.isEnabled()
    window.choose_new_mix(files / "newer mix.wav")  # one drop away from the next Repair
    assert window._repair_button.isEnabled()


# Problems --------------------------------------------------------------------------------------

@pytest.mark.parametrize("where", ["repair", "save"])
def test_a_refusal_shows_inline_above_repair_not_in_a_dialog(window, files, monkeypatch, dialogs, where):
    message = "The New Mix could not be read. Your original files were not changed."
    stand_in(monkeypatch, result=fake_result(files),
             **({"refuse": message} if where == "repair" else {"refuse_save": message}))
    window._repair_button.click()
    wait_until_idle(window)
    assert dialogs == []
    assert window.screen_name() == "inputs"
    problem = window._problem
    assert problem.isVisible() and problem.message.text() == message
    assert "did not go ahead" in problem.title.text()
    assert problem.y() + problem.height() <= window._actions.y()  # above the Repair button
    assert window._repair_button.isEnabled()  # fix the input and try again
    window.choose_new_mix(files / "newer mix.wav")  # changing an input clears it
    assert not problem.isVisible()


def test_only_something_unexpected_opens_a_dialog_without_its_exception_text(window, files, monkeypatch, dialogs):
    stand_in(monkeypatch, result=fake_result(files), crash=KeyError("secret internal detail at line 42"))
    window._repair_button.click()
    wait_until_idle(window)
    assert dialogs == [("The repair did not go ahead", UNEXPECTED)]
    assert UNEXPECTED == "Something unexpected went wrong. Your original files were not changed."
    shown = " ".join(visible_texts(window) + [t for d in dialogs for t in d])
    assert "secret" not in shown and "KeyError" not in shown and "line 42" not in shown
    assert window.screen_name() == "inputs" and not window._problem.isVisible()


def test_closing_the_window_during_a_repair_ends_the_app_without_a_crash(window, files, monkeypatch):
    """D-075: closing stops the Repair. Qt would abort on the still-running thread (a crash
    report on macOS), so the app ends the process itself; when idle it exits normally."""
    import audiosequencer.gui.app as gui_app
    exits, abandoned = [], []
    monkeypatch.setattr(gui_app.os, "_exit", exits.append)
    monkeypatch.setattr(repair, "abandon_saves", lambda: abandoned.append(True))
    gui_app.leave_if_busy(window, 0)
    assert exits == [] and abandoned == []
    gate = stand_in(monkeypatch, result=fake_result(files), hold_at=repair.Stage.MATCHING)
    window._repair_button.click()
    pump_until(lambda: window._stage_line.name.text() == "Matching old to new…")
    window.close()
    gui_app.leave_if_busy(window, 0)
    assert abandoned == [True]  # a save in progress leaves nothing behind
    assert exits == [0]
    gate.set()
    wait_until_idle(window)
