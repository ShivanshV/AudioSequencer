"""The window icon (M5 #31, D-072): set on the app at start-up from the app icon drawing, so the
taskbar (Windows) and the Dock while running (macOS) show it. The look in the Dock and taskbar of
the built app is still checked by hand."""
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from audiosequencer.gui import app as gui_app  # noqa: E402
from audiosequencer.gui import icons  # noqa: E402


@pytest.fixture
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
    for widget in app.topLevelWidgets():
        widget.close()
        widget.deleteLater()


def test_main_sets_a_non_null_window_icon(qapp, monkeypatch):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)  # main replaces it; restored after
    QTimer.singleShot(0, qapp.quit)  # let main() start its event loop, then return
    assert gui_app.main() == 0
    icon = qapp.windowIcon()
    assert not icon.isNull()
    assert {s.width() for s in icon.availableSizes()} >= {16, 32, 256}
    assert not icon.pixmap(256).isNull()


@pytest.mark.parametrize("macos", [False, True])
def test_app_icon_draws_at_every_size_the_builds_use(qapp, macos):
    for size in (16, 32, 64, 256, 1024):
        image = icons.app_icon_pixmap(size, macos=macos).toImage()
        assert (image.width(), image.height()) == (size, size)
        centre = image.pixelColor(size // 2, size // 2)
        assert centre.alpha() == 255  # the stage-black square, not a blank image
        corner = image.pixelColor(0, 0)
        assert corner.alpha() == 0  # rounded corners (and the macOS margin) stay transparent
