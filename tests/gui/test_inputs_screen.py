"""The Inputs screen (M5 #28): title and one explanatory line, drop zone cards that react while a
file is dragged over them and open a file dialog from a click anywhere, load refusals on the card,
the Show picker, and the token stylesheet following the system colour scheme. How it looks is
still checked by hand against the mockup (D-049)."""
import os
import re
import shutil
import warnings
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton, QApplication, QFileDialog, QLabel, QMessageBox)

import audiosequencer.repair as repair  # noqa: E402
import audiosequencer.tokens as tokens  # noqa: E402
from audiosequencer.gui import icons, theme  # noqa: E402
from audiosequencer.gui.app import LEAD, MIX_ZONE, SHOW_ZONE, MainWindow  # noqa: E402
from audiosequencer.gui.dropzone import TRANSITION_MS, DropZone, drag_verdict  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "showformat" / "fixtures"


def app() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(monkeypatch):
    app()
    monkeypatch.setattr(QMessageBox, "warning",
                        lambda *a, **k: pytest.fail("problems on the Inputs screen are shown in the window"))
    w = MainWindow()
    w.show()
    app().processEvents()
    yield w
    w.close()


@pytest.fixture
def files(tmp_path):
    """A show file with one Show that can be repaired and one whose music is missing, plus other files."""
    shutil.copy(FIXTURES / "two_shows.qxw", tmp_path / "FFNight.qxw")
    (tmp_path / "Song A.wav").write_bytes(b"")  # music/Finale.mp3 stays missing
    (tmp_path / "mix.wav").write_bytes(b"")
    (tmp_path / "notes.txt").write_text("not a show")
    (tmp_path / "broken.qxw").write_text("not a QLC+ workspace")
    return tmp_path


def mime(*paths: Path) -> QMimeData:
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    return data


def drag_enter(zone: DropZone, *paths: Path) -> QDragEnterEvent:
    data = mime(*paths)  # the event does not own its data: keep it alive
    with warnings.catch_warnings():  # PySide6 6.12 warns this constructor is deprecated
        warnings.simplefilter("ignore", DeprecationWarning)
        event = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction, data,
                                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    zone.dragEnterEvent(event)
    event.data = data
    return event


def drop(zone: DropZone, *paths: Path) -> QDropEvent:
    data = mime(*paths)  # the event does not own its data: keep it alive
    event = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, data,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    zone.dropEvent(event)
    event.data = data
    return event


# Title, line and layout --------------------------------------------------------------------------

def test_title_and_the_one_explanatory_line(window):
    assert window.windowTitle() == "AudioSequencer"
    assert window._lead.text() == LEAD == "Fix a show's timing after its music was re-edited."
    assert window._lead.isVisible()


def test_no_numbered_labels(window):
    texts = [w.text() for w in window.findChildren(QLabel) + window.findChildren(QAbstractButton)]
    texts += window._show_zone.texts() + window._mix_zone.texts()
    assert not [t for t in texts if re.match(r"\s*\d+[.)]", t)]


def test_compact_window_with_a_minimum_size(window):
    assert (window.width(), window.height()) == (640, 560)
    assert 0 < window.minimumWidth() <= 640 and 0 < window.minimumHeight() <= 560


def test_each_card_names_its_file_and_the_accepted_types(window):
    assert window._show_zone.texts() == ["Show file", "QLC+ workspace (.qxw)", "Drop here or click to choose"]
    assert window._mix_zone.texts() == ["New Mix", "WAV, MP3, FLAC or OGG", "Drop here or click to choose"]


def test_repair_is_the_main_action_sized_to_its_text(window, files):
    window.choose_show_file(files / "FFNight.qxw")
    window.choose_new_mix(files / "mix.wav")
    app().processEvents()
    button = window._repair_button
    assert button.isEnabled() and button.property("primary") is True
    assert button.width() < window._picker.width() / 3
    assert button.x() == window._picker.x()  # starts the column's left edge, not centred


def test_a_line_beside_a_disabled_repair_says_what_is_missing(window, files):
    assert window._why.text() == "Add a show file and the New Mix to repair."
    window.choose_show_file(files / "FFNight.qxw")
    assert window._why.text() == "Add the New Mix to repair."
    window.choose_new_mix(files / "mix.wav")
    assert not window._why.isVisible()


# Dragging --------------------------------------------------------------------------------------

def test_a_suitable_file_lights_the_card_and_says_drop_to_use(window, files):
    zone = window._show_zone
    assert drag_enter(zone, files / "FFNight.qxw").isAccepted()
    assert zone.state == "valid"
    assert "Drop to use" in zone.texts()


@pytest.mark.parametrize("zone_name, dragged, reason", [
    ("_show_zone", ["notes.txt"], "Not a QLC+ show file"),
    ("_mix_zone", ["notes.txt"], "Not a WAV, MP3, FLAC or OGG file"),
    ("_mix_zone", ["FFNight.qxw"], "Not a WAV, MP3, FLAC or OGG file"),
    ("_show_zone", ["FFNight.qxw", "broken.qxw"], "Drop one file at a time"),
])
def test_a_wrong_file_turns_the_card_red_with_the_reason_before_release(window, files, zone_name, dragged, reason):
    zone = getattr(window, zone_name)
    drag_enter(zone, *(files / d for d in dragged))
    assert zone.state == "invalid"
    assert reason in zone.texts()


def test_leaving_the_card_puts_it_back(window, files):
    zone = window._show_zone
    drag_enter(zone, files / "notes.txt")
    zone.dragLeaveEvent(None)
    assert zone.state == "empty"
    window.choose_show_file(files / "FFNight.qxw")
    drag_enter(zone, files / "notes.txt")
    zone.dragLeaveEvent(None)
    assert zone.state == "filled" and zone.texts()[0] == "FFNight.qxw"


def test_dropping_a_suitable_file_uses_it_and_a_wrong_one_is_refused(window, files):
    zone = window._show_zone
    drag_enter(zone, files / "notes.txt")
    assert not drop(zone, files / "notes.txt").isAccepted()
    assert zone.state == "empty" and window._show_path is None
    drag_enter(zone, files / "FFNight.qxw")
    assert drop(zone, files / "FFNight.qxw").isAccepted()
    assert zone.state == "filled" and window._show_path == files / "FFNight.qxw"


def test_the_drag_check_uses_the_accepted_types(files):
    assert drag_verdict([files / "FFNight.qxw"], SHOW_ZONE) is None
    (files / "LOUD.QXW").write_text("")
    assert drag_verdict([files / "LOUD.QXW"], SHOW_ZONE) is None  # any letter case
    assert drag_verdict([files / "missing.qxw"], SHOW_ZONE) == "This file could not be found"
    assert drag_verdict([files / "mix.wav"], MIX_ZONE) is None
    assert drag_verdict([files], MIX_ZONE) == "Drop a file, not a folder"
    assert drag_verdict([], MIX_ZONE) == MIX_ZONE.wrong_type


def test_state_changes_fade_over_about_150_ms(window, files):
    assert TRANSITION_MS == 150
    zone = window._show_zone
    drag_enter(zone, files / "FFNight.qxw")
    assert zone._fade.duration() == 150 and zone._fade.state() == zone._fade.State.Running


# Choosing by click ------------------------------------------------------------------------------

@pytest.mark.parametrize("where", ["corner", "title"])
def test_a_click_anywhere_on_the_card_opens_the_file_dialog(window, files, monkeypatch, where):
    asked = []

    def fake_dialog(parent, title, folder, file_filter):
        asked.append((title, file_filter))
        return str(files / "mix.wav"), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", fake_dialog)
    zone = window._mix_zone
    point = QPoint(4, 4) if where == "corner" else zone._title.geometry().center()
    assert zone.childAt(point) is None  # the text lets the click through to the card
    QTest.mouseClick(zone, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert asked == [("Open the New Mix", MIX_ZONE.file_filter)]
    assert window._new_mix_path == files / "mix.wav"


def test_an_accepted_file_shows_a_check_its_name_and_its_folder(window, files):
    window.choose_new_mix(files / "mix.wav")
    zone = window._mix_zone
    assert zone.state == "filled" and not zone._mark.isHidden()
    assert zone.texts()[0] == "mix.wav"
    assert zone.texts()[1].endswith(files.name)


# Load refusals and the picker -------------------------------------------------------------------

def test_a_show_file_that_cannot_be_used_shows_its_message_on_its_card(window, files):
    with pytest.raises(repair.Refusal) as refused:
        repair.load(files / "broken.qxw")
    window.choose_show_file(files / "FFNight.qxw")
    window.choose_show_file(files / "broken.qxw")
    zone = window._show_zone
    assert zone.state == "refused"
    assert refused.value.message in zone.texts()
    assert zone.texts()[0] == "broken.qxw"
    assert window._picker.count() == 0 and not window._picker.isEnabled()
    assert not window._repair_button.isEnabled()


def test_the_picker_lists_cue_counts_and_why_a_show_cannot_be_repaired(window, files):
    window.choose_show_file(files / "FFNight.qxw")
    picker = window._picker
    items = [picker.itemText(i) for i in range(picker.count())]
    assert items[0] == "Opening & Intro · 3 Cues"
    assert items[1].startswith("Finale · 1 Cue") and "cannot be repaired" in items[1]
    reason = picker.itemData(1, Qt.ItemDataRole.ToolTipRole)
    assert "Finale" in reason
    assert picker.currentIndex() == 0 and not window._picker_note.isVisible()
    picker.setCurrentIndex(1)
    assert window._picker_note.isVisible() and reason in window._picker_note.text()
    assert not window._repair_button.isEnabled()


def test_the_picker_says_to_choose_a_show_file_first(window):
    assert window._picker.placeholderText() == "Choose a show file first"
    assert not window._picker.isEnabled()


# Styling ---------------------------------------------------------------------------------------

def test_the_stylesheet_is_rebuilt_when_the_system_switches_scheme(window):
    hints = app().styleHints()
    try:
        hints.colorSchemeChanged.emit(Qt.ColorScheme.Dark)
        app().processEvents()
        assert app().styleSheet() == theme.stylesheet(tokens.DARK)
        assert window._lead.palette().color(window._lead.foregroundRole()) == QColor(tokens.DARK.text)
        assert window._show_zone._to.border.rgb() == QColor(tokens.DARK.muted).rgb()  # card repainted
        hints.colorSchemeChanged.emit(Qt.ColorScheme.Light)
        app().processEvents()
        assert app().styleSheet() == theme.stylesheet(tokens.LIGHT)
        assert window._lead.palette().color(window._lead.foregroundRole()) == QColor(tokens.LIGHT.text)
    finally:
        theme.install(app())


def test_the_stylesheet_names_no_font_family():
    for p in (tokens.LIGHT, tokens.DARK):
        assert "font-family" not in theme.stylesheet(p)


def test_the_bundled_icons_load():
    for name in icons.NAMES:
        assert not icons.pixmap(name, "#123456", 22, 2.0).isNull(), name
