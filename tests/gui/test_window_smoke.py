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
