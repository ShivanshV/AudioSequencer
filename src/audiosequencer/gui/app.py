"""The main window, in three states (SPEC M5 "GUI"):

- **Inputs:** drop or open the show and the New Mix, pick a Show, Repair. A refused Repair or save
  shows inline above the Repair button (D-066).
- **Running:** the inputs stay in view but locked, and the running stage's name takes the Repair
  button's place (D-065). No percentages and no Cancel (D-075).
- **Result:** in place of the inputs, the counts and warnings, Open report and Show in Finder or
  Explorer, and a quiet "Repair another" that keeps the show file and Show and clears the New Mix
  (D-063, D-074). Repair saves the repaired copy straight away beside the New Mix (D-055).

Only something unexpected opens a dialog, with one plain sentence and no exception text.

Thin by design (SPEC "Modules" 4, ADR 0002): every decision, naming the saved copy included, is
made by the Repair seam, the only part of the package imported here besides the design tokens.
Matching runs on a worker thread so the window stays live. Colours come from one app-wide
stylesheet built from the design tokens for the system light or dark appearance (gui/theme.py).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QEvent, QObject, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QPainter
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from audiosequencer.gui import icons, theme
from audiosequencer.gui.dropzone import DropZone, ZoneSpec
from audiosequencer.gui.screens import ProblemNotice, ResultScreen, ResultView, StageLine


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
NOT_DONE = "The repair did not go ahead"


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
    ``(RepairResult, SaveResult)``, a refusal's plain-language message, or that something
    unexpected went wrong (never its text). ``stage`` tells each ``repair.Stage`` as it starts;
    it is emitted on the worker thread (D-065)."""

    done = Signal(object)
    refused = Signal(str)
    crashed = Signal()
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
            self.refused.emit(refusal.message)
        except Exception:  # noqa: BLE001  (never show exception text, SPEC "Contracts")
            self.crashed.emit()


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

        # Inputs ---------------------------------------------------------------------------------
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

        self._problem = ProblemNotice()
        self._problem.setVisible(False)
        self._repair_button = QPushButton("Repair")
        self._repair_button.setProperty("primary", True)
        self._repair_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._repair_button.clicked.connect(self._start_repair)
        self._why = QLabel()
        self._why.setObjectName("why")
        self._why.setWordWrap(True)
        self._stage_line = StageLine()

        zones = QHBoxLayout()
        zones.setSpacing(14)
        zones.addWidget(self._show_zone)
        zones.addWidget(self._mix_zone)
        idle = QWidget()
        idle_row = QHBoxLayout(idle)
        idle_row.setContentsMargins(0, 0, 0, 0)
        idle_row.setSpacing(10)
        idle_row.addWidget(self._repair_button, alignment=Qt.AlignmentFlag.AlignLeft)
        idle_row.addWidget(self._why, stretch=1)
        # The stage line takes the Repair button's place while a Repair runs, at the same height.
        self._actions = QStackedWidget()
        self._actions.addWidget(idle)
        self._actions.addWidget(self._stage_line)
        self._actions.setFixedHeight(max(34, self._repair_button.sizeHint().height()))

        inputs = QWidget()
        layout = QVBoxLayout(inputs)
        layout.setContentsMargins(0, 0, 0, 0)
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
        layout.addWidget(self._problem)
        self._problem_gap = layout.count()
        layout.addSpacing(14)
        layout.addWidget(self._actions)
        layout.addStretch(1)
        self._inputs_layout = layout

        # The Result screen is built on first use (_result), so it costs no start-up time.
        self._result_screen: ResultScreen | None = None
        self._screens = QStackedWidget()
        self._screens.addWidget(inputs)
        self._inputs_screen = inputs

        column = QWidget()
        column.setObjectName("column")
        column.setMaximumWidth(COLUMN_WIDTH)
        outer = QVBoxLayout(column)
        outer.setContentsMargins(0, 36, 0, 24)
        outer.setSpacing(0)
        outer.addWidget(self._screens)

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

    # Which screen ------------------------------------------------------------------------------

    def screen_name(self) -> str:
        """"inputs", "running" or "result" (SPEC M5 "GUI")."""
        if self._result_screen is not None and self._screens.currentWidget() is self._result_screen:
            return "result"
        return "running" if self._busy() else "inputs"

    @property
    def _result(self) -> ResultScreen:
        if self._result_screen is None:
            screen = ResultScreen()
            screen.open_report.connect(self._open_report)
            screen.reveal.connect(self._reveal)
            screen.repair_another.connect(self.repair_another)
            self._screens.addWidget(screen)
            self._result_screen = screen
        return self._result_screen

    @property
    def _open_report_button(self) -> QPushButton:
        return self._result.open_report_button

    @property
    def _reveal_button(self) -> QPushButton:
        return self._result.reveal_button

    # Choosing inputs ------------------------------------------------------------------------

    @Slot(Path)
    def choose_show_file(self, path: Path) -> None:
        if self._busy():
            return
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
        if self._busy():
            return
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
        self._actions.setCurrentWidget(self._stage_line if busy else self._actions.widget(0))
        self._why.setText("" if busy else why_not_ready(
            self._show_path is not None, choice, self._new_mix_path is not None))
        self._why.setVisible(bool(self._why.text()))
        self._set_problem_visible(not self._problem.isHidden() and not busy)
        has_result = self._saved is not None
        if self._result_screen is not None:
            self._open_report_button.setEnabled(has_result)
            self._reveal_button.setEnabled(has_result)
        self._screens.setCurrentWidget(self._result if has_result else self._inputs_screen)

    def _set_problem_visible(self, visible: bool) -> None:
        self._problem.setVisible(visible)
        gap = self._inputs_layout.itemAt(self._problem_gap).spacerItem()
        gap.changeSize(0, 14 if visible else 0)
        self._inputs_layout.invalidate()

    # Repair ---------------------------------------------------------------------------------

    def _start_repair(self) -> None:
        choice = self._chosen_show()
        if self._busy() or choice is None or self._show_path is None or self._new_mix_path is None:
            return
        self._clear_result()
        self._stage_line.starting(len(repair.Stage))
        self._thread = QThread(self)
        self._worker = RepairWorker(self._show_path, choice.function_id, self._new_mix_path)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        # The worker lives on the thread, so this queued connection brings each stage to the
        # UI thread. Keep it a method defined here: a lambda, or an override in a Python subclass,
        # would run on the worker thread (PySide6).
        self._worker.stage.connect(self._show_stage)
        self._worker.done.connect(self._repaired)
        self._worker.refused.connect(self._repair_refused)
        self._worker.crashed.connect(self._repair_crashed)
        for signal in (self._worker.done, self._worker.refused, self._worker.crashed):
            signal.connect(self._thread.quit)
        self._thread.finished.connect(self._repair_finished)
        self._update_controls()
        self._thread.start()

    @Slot(object)
    def _show_stage(self, stage: repair.Stage) -> None:
        stages = list(repair.Stage)
        self._stage_line.show_stage(stage.value, stages.index(stage), len(stages))

    @Slot(object)
    def _repaired(self, done: tuple[repair.RepairResult, repair.SaveResult]) -> None:
        result, saved = done
        self._saved = saved
        counts = result.counts
        every = (*result.warnings, *saved.warnings)
        low = repair.WarningKind.LOW_MATCH
        self._result.show_result(ResultView(
            show_name=result.show_name, saved_name=saved.path.name,
            moved=counts.moved, cut=counts.cut, flagged=counts.flagged,
            low_match=tuple(w.message for w in every if w.kind is low),
            warnings=tuple(w.message for w in every if w.kind is not low)))

    @Slot(str)
    def _repair_refused(self, message: str) -> None:
        """A refused Repair or save: inline above the Repair button, so the input can be fixed
        and Repair tried again without dismissing anything (D-066)."""
        self._problem.tell(f"{NOT_DONE}. Nothing was saved.", message)
        self._set_problem_visible(True)

    @Slot()
    def _repair_crashed(self) -> None:
        self._tell(NOT_DONE, UNEXPECTED)

    @Slot()
    def _repair_finished(self) -> None:
        self._stage_line.stop()
        if self._worker is not None:
            self._worker.deleteLater()
        if self._thread is not None:
            self._thread.deleteLater()
        self._thread = self._worker = None
        self._update_controls()
        if self._saved is not None:
            self._open_report_button.setFocus()

    def _clear_result(self) -> None:
        self._saved = None
        self._set_problem_visible(False)

    # After the save -------------------------------------------------------------------------

    @Slot()
    def repair_another(self) -> None:
        """Back to the inputs with the show file and Show still chosen; only the New Mix is
        cleared, so repairing against a newer mix is one drop away (D-074)."""
        self._new_mix_path = None
        self._mix_zone.clear()
        self._clear_result()
        self._update_controls()
        self._mix_zone.setFocus()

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
    code = app.exec()
    leave_if_busy(window, code)
    return code


def leave_if_busy(window: MainWindow, code: int) -> None:
    """Closing the window during a Repair stops it (D-075): end the process at once rather than
    let Qt abort on a still-running thread, which shows a crash report. A Repair writes nothing
    until its last stage, and a save still in progress is taken back first, so closing never
    leaves a half-made copy or report (and the save never overwrites anything, D-032)."""
    if window._busy():
        repair.abandon_saves()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
