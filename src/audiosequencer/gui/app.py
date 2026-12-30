"""The main window: drop or open the show and the New Mix, pick a Show, Repair. Repair saves the
repaired copy straight away beside the New Mix, then shows the counts and warnings with buttons
to open the report and to show the file in Finder or Explorer (D-055).

Thin by design (SPEC "Modules" 4, ADR 0002): every decision, naming the saved copy included, is
made by the Repair seam, the only part of the package imported here. Matching runs on a worker
thread so the window stays live. No colour is set by hand except on the low-match banner, so text
and backgrounds follow the system light or dark appearance.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QProgressBar, QPushButton, QVBoxLayout, QWidget)

import audiosequencer.repair as repair

SHOW_FILTER = "QLC+ show (*.qxw);;All files (*)"
AUDIO_FILTER = "Audio (*.wav *.mp3 *.flac *.ogg);;All files (*)"
HINT = "Choose a show file, a Show that can be repaired, and the New Mix."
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


class DropZone(QFrame):
    """A box that takes one dropped file, with an Open button for the same job."""

    chosen = Signal(Path)

    def __init__(self, title: str, dialog_title: str, file_filter: str, parent=None):
        super().__init__(parent)
        self._dialog_title, self._filter = dialog_title, file_filter
        self.setAcceptDrops(True)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumHeight(90)
        self._title = QLabel(title)
        font = self._title.font()
        font.setBold(True)
        self._title.setFont(font)
        self._file = QLabel("Drop a file here, or click Open.")
        self._file.setWordWrap(True)
        open_button = QPushButton("Open…")
        open_button.clicked.connect(self._open)
        layout = QVBoxLayout(self)
        layout.addWidget(self._title)
        layout.addWidget(self._file)
        layout.addWidget(open_button, alignment=Qt.AlignmentFlag.AlignLeft)

    def show_file(self, path: Path) -> None:
        self._file.setText(f"{path.name}\n{path.parent}")

    def _open(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, self._dialog_title, "", self._filter)
        if name:
            self.chosen.emit(Path(name))

    def dragEnterEvent(self, event):  # noqa: N802 (Qt override)
        if _dropped_file(event) is not None:
            event.acceptProposedAction()

    def dropEvent(self, event):  # noqa: N802 (Qt override)
        path = _dropped_file(event)
        if path is not None:
            event.acceptProposedAction()
            self.chosen.emit(path)


def _dropped_file(event) -> Path | None:
    urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
    local = [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]
    return local[0] if len(local) == 1 and local[0].is_file() else None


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


class MainWindow(QMainWindow):
    def __init__(self, desktop: Desktop | None = None):
        super().__init__()
        self._desktop = desktop or SystemDesktop()
        self.setWindowTitle("AudioSequencer: repair a show for a new mix")
        self.resize(900, 700)
        self._show_path: Path | None = None
        self._new_mix_path: Path | None = None
        self._shows: tuple[repair.ShowChoice, ...] = ()
        self._saved: repair.SaveResult | None = None
        self._thread: QThread | None = None
        self._worker: RepairWorker | None = None

        self._show_zone = DropZone("1. Show file (.qxw)", "Open the show file", SHOW_FILTER)
        self._mix_zone = DropZone("2. New Mix (audio)", "Open the New Mix", AUDIO_FILTER)
        self._show_zone.chosen.connect(self.choose_show_file)
        self._mix_zone.chosen.connect(self.choose_new_mix)

        self._picker = QComboBox()
        self._picker.setEnabled(False)
        self._picker.currentIndexChanged.connect(self._show_changed)
        self._picker_note = QLabel()
        self._picker_note.setWordWrap(True)

        self._repair_button = QPushButton("Repair")
        self._repair_button.clicked.connect(self._start_repair)
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)  # busy: stages are named, never measured
        self._progress.setVisible(False)
        self._status = QLabel()
        self._status.setWordWrap(True)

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
        zones.addWidget(self._show_zone)
        zones.addWidget(self._mix_zone)
        picker_row = QHBoxLayout()
        picker_row.addWidget(QLabel("3. Show to repair:"))
        picker_row.addWidget(self._picker, stretch=1)
        repair_row = QHBoxLayout()
        repair_row.addWidget(self._repair_button)
        repair_row.addWidget(self._progress, stretch=1)
        layout = QVBoxLayout()
        layout.addLayout(zones)
        layout.addLayout(picker_row)
        layout.addWidget(self._picker_note)
        layout.addLayout(repair_row)
        layout.addWidget(self._status)
        layout.addWidget(self._banner)
        layout.addWidget(self._result_view, stretch=1)
        result_buttons = QHBoxLayout()
        result_buttons.addStretch(1)
        result_buttons.addWidget(self._open_report_button)
        result_buttons.addWidget(self._reveal_button)
        layout.addLayout(result_buttons)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)
        self._update_controls()

    # Choosing inputs ------------------------------------------------------------------------

    @Slot(Path)
    def choose_show_file(self, path: Path) -> None:
        try:
            loaded = repair.load(path)
        except repair.Refusal as refusal:
            self._tell("The show file could not be used", refusal.message)
            return
        self._show_path, self._shows = loaded.path, loaded.shows
        self._show_zone.show_file(loaded.path)
        self._picker.blockSignals(True)
        self._picker.clear()
        for choice in self._shows:
            cues = "1 Cue" if choice.cue_count == 1 else f"{choice.cue_count} Cues"
            label = f"{choice.name} ({cues})"
            if choice.refusal is not None:
                label += " (cannot be repaired)"
            self._picker.addItem(label, choice.function_id)
        first_ok = next((i for i, c in enumerate(self._shows) if c.refusal is None), 0)
        self._picker.setCurrentIndex(first_ok)
        self._picker.blockSignals(False)
        self._clear_result()
        self._update_controls()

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
        if not self._shows:
            self._picker_note.setText("Load a show file to list its Shows.")
        elif choice is not None and choice.refusal is not None:
            self._picker_note.setText(f"This Show cannot be repaired: {choice.refusal.message}")
        else:
            self._picker_note.setText("")
        ready = (choice is not None and choice.refusal is None and self._new_mix_path is not None)
        self._repair_button.setEnabled(ready and not busy)
        self._show_zone.setEnabled(not busy)
        self._mix_zone.setEnabled(not busy)
        self._open_report_button.setEnabled(self._saved is not None and not busy)
        self._reveal_button.setEnabled(self._saved is not None and not busy)
        if not busy and self._saved is None:
            if not ready and self._status.text() in ("", HINT):
                self._status.setText(HINT)
            elif ready and self._status.text() == HINT:
                self._status.setText("")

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
    sys.excepthook = _plain_excepthook
    window = MainWindow()
    window.show()
    return app.exec()
