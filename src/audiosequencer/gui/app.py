"""The main window: drop or open the show and the New Mix, pick a Show, Repair. Repair saves the
repaired copy straight away beside the New Mix, then shows the counts and warnings with buttons
to open the report and to show the file in Finder or Explorer (D-055).

Thin by design (SPEC "Modules" 4, ADR 0002): every decision, naming the saved copy included, is
made by the Repair seam, the only part of the package imported here besides the design tokens.
Matching runs on a worker thread so the window stays live. Colours come from one app-wide
stylesheet built from the design tokens for the system light or dark appearance (gui/theme.py);
the only colour still set by hand is the low-match banner's, until the Result screen's redesign.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QEvent, QObject, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QPainter
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from audiosequencer.gui import icons, theme
from audiosequencer.gui.dropzone import DropZone, ZoneSpec


class _LazyRepair:
    """The Repair seam, imported on first use (the first file chosen): it brings in numpy and the
    engine, which the window does not need to open, so the new look costs no start-up time
    (SPEC story 11, D-059)."""

    def __getattr__(self, name: str):
        import audiosequencer.repair as module
        return getattr(module, name)


repair = _LazyRepair()

WINDOW_SIZE = (640, 560)
MINIMUM_SIZE = (560, 480)
COLUMN_WIDTH = 480
LEAD = "Fix a show's timing after its music was re-edited."
SHOW_ZONE = ZoneSpec(
    title="Show file", types="QLC+ workspace (.qxw)", icon="show-file",
    dialog_title="Open the show file", file_filter="QLC+ show (*.qxw);;All files (*)",
    extensions=(".qxw",), wrong_type="Not a QLC+ show file")
MIX_ZONE = ZoneSpec(
    title="New Mix", types="WAV, MP3, FLAC or OGG", icon="new-mix",
    dialog_title="Open the New Mix", file_filter="Audio (*.wav *.mp3 *.flac *.ogg);;All files (*)",
    extensions=(".wav", ".mp3", ".flac", ".ogg"), wrong_type="Not a WAV, MP3, FLAC or OGG file")
UNEXPECTED = "Something unexpected went wrong. Your original files were not changed."
REVEAL_LABEL = {"darwin": "Show in Finder", "win32": "Show in Explorer"}


def reveal_command(path: Path, platform: str) -> list[str] | None:
    """The command that shows ``path`` selected in the file manager, or None where there is none
    (Linux: the folder is opened instead)."""
    if platform == "darwin":
        return ["open", "-R", str(path)]
    if platform == "win32":
        return ["explorer", f"/select,{path}"]
    return None


def why_not_ready(has_show_file: bool, choice: repair.ShowChoice | None, has_new_mix: bool) -> str:
    """The line beside a disabled Repair button saying what is still missing ("" when ready)."""
    if not has_show_file:
        return ("Add a show file to repair." if has_new_mix
                else "Add a show file and the New Mix to repair.")
    if choice is None or choice.refusal is not None:
        return "Choose a Show that can be repaired."
    return "" if has_new_mix else "Add the New Mix to repair."


class Desktop(Protocol):
    def open_file(self, path: Path) -> None: ...
    def reveal(self, path: Path) -> None: ...


class SystemDesktop:
    """Opens files with their default app and shows them in Finder or Explorer."""

    def open_file(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def reveal(self, path: Path) -> None:
        command = reveal_command(path, sys.platform)
        if command is None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
        else:
            subprocess.Popen(command)  # noqa: S603  (fixed program, our own path)


class RepairWorker(QObject):
    """Runs one Repair and saves the repaired copy (D-055) off the UI thread; reports back
    ``(RepairResult, SaveResult)`` or a plain-language message. ``stage`` tells each
    ``repair.Stage`` as it starts; it is emitted on the worker thread (D-065)."""

    done = Signal(object)
    failed = Signal(str)
    stage = Signal(object)

    def __init__(self, show_path: Path, show_id: int, new_mix_path: Path):
        super().__init__()
        self._args = (show_path, show_id, new_mix_path)

    @Slot()
    def run(self) -> None:
        try:
            result = repair.repair(*self._args, on_stage=self.stage.emit)
            self.done.emit((result, repair.save_repaired(result, on_stage=self.stage.emit)))
        except repair.Refusal as refusal:
            self.failed.emit(refusal.message)
        except Exception:  # noqa: BLE001  (never show exception text, SPEC "Contracts")
            self.failed.emit(UNEXPECTED)


class ShowPicker(QComboBox):
    """The Show picker, styled by the app stylesheet, with the bundled chevron drawn on top
    (a stylesheet image would need a file per colour scheme)."""

    def paintEvent(self, event):  # noqa: N802 (Qt override)
        super().paintEvent(event)
        p = theme.current_palette()
        chevron = icons.pixmap("chevron", p.muted, 14, self.devicePixelRatioF())
        painter = QPainter(self)
        if not self.isEnabled():
            painter.setOpacity(0.6)
        painter.drawPixmap(self.width() - 14 - 12, (self.height() - 14) // 2, chevron)


class MainWindow(QMainWindow):
    def __init__(self, desktop: Desktop | None = None):
        super().__init__()
        self._theme = theme.install(QApplication.instance())
        self._desktop = desktop or SystemDesktop()
        self.setWindowTitle("AudioSequencer")
        self.resize(*WINDOW_SIZE)
        self.setMinimumSize(*MINIMUM_SIZE)
        self._show_path: Path | None = None
        self._new_mix_path: Path | None = None
        self._shows: tuple[repair.ShowChoice, ...] = ()
        self._saved: repair.SaveResult | None = None
        self._thread: QThread | None = None
        self._worker: RepairWorker | None = None

        self._lead = QLabel(LEAD)
        self._lead.setObjectName("lead")
        self._lead.setWordWrap(True)
        self._show_zone = DropZone(SHOW_ZONE)
        self._mix_zone = DropZone(MIX_ZONE)
        self._show_zone.chosen.connect(self.choose_show_file)
        self._mix_zone.chosen.connect(self.choose_new_mix)

        picker_label = QLabel("Show")
        picker_label.setObjectName("fieldLabel")
        self._picker = ShowPicker()
        self._picker.setObjectName("picker")
        self._picker.setPlaceholderText("Choose a show file first")
        self._picker.setEnabled(False)
        self._picker.currentIndexChanged.connect(self._show_changed)
        picker_label.setBuddy(self._picker)
        self._picker_note = QLabel()
        self._picker_note.setObjectName("pickerNote")
        self._picker_note.setWordWrap(True)

        self._repair_button = QPushButton("Repair")
        self._repair_button.setProperty("primary", True)
        self._repair_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._repair_button.clicked.connect(self._start_repair)
        self._why = QLabel()
        self._why.setObjectName("why")
        self._why.setWordWrap(True)
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)  # busy: stages are named, never measured
        self._progress.setVisible(False)
        self._status = QLabel()
        self._status.setWordWrap(True)

        # The Running and Result screens are redesigned in #30; until then they sit under the
        # inputs as before, shown only once there is something in them.
        self._banner = QLabel()
        self._banner.setWordWrap(True)
        self._banner.setStyleSheet("background: #ffe08a; color: #222; font-weight: bold; "
                                   "font-size: 15px; padding: 10px; border: 2px solid #c98a00;")
        self._banner.setVisible(False)
        self._result_view = QLabel()
        self._result_view.setTextFormat(Qt.TextFormat.PlainText)
        self._result_view.setWordWrap(True)
        self._result_view.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._result_view.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._open_report_button = QPushButton("Open report")
        self._open_report_button.clicked.connect(self._open_report)
        self._reveal_button = QPushButton(REVEAL_LABEL.get(sys.platform, "Show in folder"))
        self._reveal_button.clicked.connect(self._reveal)

        zones = QHBoxLayout()
        zones.setSpacing(14)
        zones.addWidget(self._show_zone)
        zones.addWidget(self._mix_zone)
        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addWidget(self._repair_button, alignment=Qt.AlignmentFlag.AlignLeft)
        actions.addWidget(self._why, stretch=1)
        actions.addWidget(self._progress, stretch=1)
        result_buttons = QHBoxLayout()
        result_buttons.addWidget(self._open_report_button)
        result_buttons.addWidget(self._reveal_button)
        result_buttons.addStretch(1)
        self._result_row = QWidget()
        self._result_row.setLayout(result_buttons)
        result_buttons.setContentsMargins(0, 0, 0, 0)

        column = QWidget()
        column.setObjectName("column")
        column.setMaximumWidth(COLUMN_WIDTH)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 36, 0, 24)
        layout.setSpacing(0)
        layout.addWidget(self._lead)
        layout.addSpacing(22)
        layout.addLayout(zones)
        layout.addSpacing(22)
        layout.addWidget(picker_label)
        layout.addSpacing(6)
        layout.addWidget(self._picker)
        layout.addSpacing(6)
        layout.addWidget(self._picker_note)
        layout.addSpacing(18)
        layout.addLayout(actions)
        for widget in (self._status, self._banner, self._result_view, self._result_row):
            layout.addSpacing(12)
            layout.addWidget(widget)
        layout.addStretch(1)

        centred = QWidget()
        centred.setObjectName("column")
        row = QHBoxLayout(centred)
        row.setContentsMargins(32, 0, 32, 0)
        row.addStretch(1)
        row.addWidget(column, stretch=100)
        row.addStretch(1)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        scroll.setWidget(centred)
        self.setCentralWidget(scroll)
        self._update_controls()

    def event(self, event):  # noqa: D102  (Qt override)
        if event.type() == QEvent.Type.ApplicationPaletteChange and hasattr(self, "_theme"):
            self._theme.refresh()  # platforms that report the scheme only through the palette
        return super().event(event)

    # Choosing inputs ------------------------------------------------------------------------

    @Slot(Path)
    def choose_show_file(self, path: Path) -> None:
        try:
            loaded = repair.load(path)
        except repair.Refusal as refusal:
            # Shown on the card, where the problem was caused (D-066). The card no longer shows the
            # earlier file, so its Shows go too.
            self._show_path, self._shows = None, ()
            self._show_zone.show_refusal(Path(path), refusal.message)
            self._fill_picker()
            self._clear_result()
            self._update_controls()
            return
        self._show_path, self._shows = loaded.path, loaded.shows
        self._show_zone.show_file(loaded.path)
        self._fill_picker()
        self._clear_result()
        self._update_controls()

    def _fill_picker(self) -> None:
        self._picker.blockSignals(True)
        self._picker.clear()
        for choice in self._shows:
            cues = "1 Cue" if choice.cue_count == 1 else f"{choice.cue_count} Cues"
            label = f"{choice.name} · {cues}"
            if choice.refusal is not None:
                label += " · cannot be repaired"
            self._picker.addItem(label, choice.function_id)
            if choice.refusal is not None:
                self._picker.setItemData(self._picker.count() - 1, choice.refusal.message,
                                         Qt.ItemDataRole.ToolTipRole)
        first_ok = next((i for i, c in enumerate(self._shows) if c.refusal is None), 0)
        self._picker.setCurrentIndex(first_ok if self._shows else -1)
        self._picker.blockSignals(False)

    @Slot(Path)
    def choose_new_mix(self, path: Path) -> None:
        self._new_mix_path = path
        self._mix_zone.show_file(path)
        self._clear_result()
        self._update_controls()

    @Slot(int)
    def _show_changed(self, _index: int) -> None:
        """A Repair belongs to one Show: choosing another drops its result from the window."""
        self._clear_result()
        self._update_controls()

    def _chosen_show(self) -> repair.ShowChoice | None:
        index = self._picker.currentIndex()
        return self._shows[index] if 0 <= index < len(self._shows) else None

    def _busy(self) -> bool:
        return self._thread is not None

    def _update_controls(self) -> None:
        choice = self._chosen_show()
        busy = self._busy()
        self._picker.setEnabled(bool(self._shows) and not busy)
        if choice is not None and choice.refusal is not None:
            self._picker_note.setText(f"This Show cannot be repaired: {choice.refusal.message}")
        else:
            self._picker_note.setText("")
        self._picker_note.setVisible(bool(self._picker_note.text()))
        ready = (choice is not None and choice.refusal is None and self._new_mix_path is not None)
        self._repair_button.setEnabled(ready and not busy)
        self._show_zone.setEnabled(not busy)
        self._mix_zone.setEnabled(not busy)
        self._why.setText("" if busy else why_not_ready(
            self._show_path is not None, choice, self._new_mix_path is not None))
        self._why.setVisible(bool(self._why.text()))
        has_result = self._saved is not None
        self._open_report_button.setEnabled(has_result and not busy)
        self._reveal_button.setEnabled(has_result and not busy)
        self._result_row.setVisible(has_result)
        self._result_view.setVisible(bool(self._result_view.text()))
        self._status.setVisible(bool(self._status.text()))

    # Repair ---------------------------------------------------------------------------------

    def _start_repair(self) -> None:
        choice = self._chosen_show()
        if choice is None or self._show_path is None or self._new_mix_path is None:
            return
        self._clear_result()
        self._status.setText("Starting…")
        self._progress.setVisible(True)
        self._thread = QThread(self)
        self._worker = RepairWorker(self._show_path, choice.function_id, self._new_mix_path)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        # The worker lives on the thread, so this queued connection brings each stage to the
        # UI thread. Keep it a method defined here: a lambda, or an override in a Python subclass,
        # would run on the worker thread (PySide6).
        self._worker.stage.connect(self._show_stage)
        self._worker.done.connect(self._repaired)
        self._worker.failed.connect(self._repair_failed)
        self._worker.done.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._repair_finished)
        self._update_controls()
        self._thread.start()

    @Slot(object)
    def _show_stage(self, stage: repair.Stage) -> None:
        self._status.setText(f"{stage.value}…")  # a name only: no invented percentages

    @Slot(object)
    def _repaired(self, done: tuple[repair.RepairResult, repair.SaveResult]) -> None:
        result, saved = done
        self._saved = saved
        self._status.setText(f"Repair done. Open {saved.path.name} in QLC+ to check it; the "
                             "report shows where the program may have gone wrong.")
        low = [w.message for w in result.warnings if w.kind is repair.WarningKind.LOW_MATCH]
        self._banner.setText("\n".join(low))
        self._banner.setVisible(bool(low))
        counts = result.counts
        lines = [f"Saved {saved.path.name}", f"in {saved.path.parent}",
                 f"Report: {saved.report_path.name}", "",
                 f"{counts.moved} Moved, {counts.cut} Cut, {counts.flagged} Flagged."]
        others = [w.message for w in (*result.warnings, *saved.warnings)
                  if w.kind is not repair.WarningKind.LOW_MATCH]
        if others:
            lines += ["", "Warnings:", *(f"• {m}" for m in others)]
        self._result_view.setText("\n".join(lines))

    @Slot(str)
    def _repair_failed(self, message: str) -> None:
        self._status.setText("The repair did not go ahead. Nothing was saved.")
        self._tell("The repair did not go ahead", message)

    @Slot()
    def _repair_finished(self) -> None:
        self._progress.setVisible(False)
        if self._worker is not None:
            self._worker.deleteLater()
        if self._thread is not None:
            self._thread.deleteLater()
        self._thread = self._worker = None
        self._update_controls()

    def _clear_result(self) -> None:
        self._saved = None
        self._banner.setVisible(False)
        self._result_view.clear()
        self._status.setText("")

    # After the save -------------------------------------------------------------------------

    def _open_report(self) -> None:
        if self._saved is not None:
            self._desktop.open_file(self._saved.report_path)

    def _reveal(self) -> None:
        if self._saved is not None:
            self._desktop.reveal(self._saved.path)

    def _tell(self, title: str, message: str) -> None:
        QMessageBox.warning(self, title, message)


def _plain_excepthook(exc_type, exc, tb) -> None:
    """Never show a stack trace: anything unexpected becomes one plain sentence (story 51)."""
    sys.__excepthook__(exc_type, exc, tb)  # still logged to the terminal for a maintainer
    if QApplication.instance() is not None:
        QMessageBox.warning(None, "AudioSequencer", UNEXPECTED)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("AudioSequencer")
    app.setWindowIcon(icons.app_icon())  # the builds also carry it as .icns / .ico (#31)
    sys.excepthook = _plain_excepthook
    window = MainWindow()
    window.show()
    return app.exec()
