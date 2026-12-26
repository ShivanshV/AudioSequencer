"""Smoke test only: the window builds and closes headless. The GUI itself is checked by hand
(SPEC "Testing")."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication  # noqa: E402

from audiosequencer.gui.app import MainWindow  # noqa: E402


def test_main_window_builds_and_closes():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    app.processEvents()
    assert window.close()


def test_choosing_another_show_drops_the_repair_so_save_cannot_write_the_wrong_show(tmp_path):
    import shutil
    from pathlib import Path
    fixtures = Path(__file__).parent.parent / "showformat" / "fixtures"
    shutil.copy(fixtures / "two_shows.qxw", tmp_path / "two_shows.qxw")
    for rel in ("Song A.wav", "music/Finale.mp3", "mix.wav"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(b"")
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.choose_show_file(tmp_path / "two_shows.qxw")
    window.choose_new_mix(tmp_path / "mix.wav")
    window._result = object()  # stands in for a finished Repair of the first Show
    window._update_controls()
    assert window._save_button.isEnabled()
    window._picker.setCurrentIndex(1)
    app.processEvents()
    assert window._result is None
    assert not window._save_button.isEnabled()
    window.close()
