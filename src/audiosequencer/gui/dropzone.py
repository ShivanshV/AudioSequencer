"""A drop zone card: takes one file by drag and drop or by a click anywhere on the card (D-064).

States: ``empty`` (dashed outline, like a taped floor marking), ``valid`` and ``invalid`` while a
file is dragged over (judged on drag-enter from the file extension, before release), ``filled``
once a file is accepted, and ``refused`` when the file was taken but could not be used (D-066).
The card paints its own ground and border so state changes can fade over about 150 ms; text
colours come from the app stylesheet (gui/theme.py).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFileDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout

import audiosequencer.tokens as tokens
from audiosequencer.gui import icons, theme

TRANSITION_MS = 150
STATES = ("empty", "valid", "invalid", "filled", "refused")
RESTING = ("empty", "filled", "refused")


@dataclass(frozen=True)
class ZoneSpec:
    """What one card takes: its name, the types it accepts and how it says no."""

    title: str           # "Show file"
    types: str           # "QLC+ workspace (.qxw)"
    icon: str            # bundled icon name
    dialog_title: str
    file_filter: str
    extensions: tuple[str, ...]  # lower case, with the dot
    wrong_type: str      # "Not a QLC+ show file"


def drag_verdict(paths: list[Path], spec: ZoneSpec) -> str | None:
    """None when ``paths`` is one file the card takes, else the reason it does not."""
    if len(paths) > 1:
        return "Drop one file at a time"
    if not paths:
        return spec.wrong_type
    path = paths[0]
    if path.is_dir():
        return "Drop a file, not a folder"
    if path.suffix.lower() not in spec.extensions:
        return spec.wrong_type
    if not path.is_file():
        return "This file could not be found"
    return None


def dragged_paths(mime) -> list[Path]:
    """The local files in a drag; anything that is not a local file counts as one wrong item."""
    if not mime.hasUrls():
        return []
    return [Path(u.toLocalFile()) if u.isLocalFile() else Path(u.toString()) for u in mime.urls()]


def folder_text(folder: Path) -> str:
    """A folder as the card shows it: on macOS and Linux the home folder reads ``~``, as in the
    mockup; Windows shows the full path, as Explorer does."""
    if sys.platform == "win32":
        return str(folder)
    try:
        return str(Path("~") / folder.relative_to(Path.home()))
    except ValueError:
        return str(folder)


@dataclass(frozen=True)
class _Look:
    ground: QColor
    border: QColor
    width: float


def _look(state: str, p: tokens.Palette) -> _Look:
    if state == "valid":
        return _Look(QColor(p.accent_tint), QColor(p.accent_line), 2.0)
    if state in ("invalid", "refused"):
        return _Look(QColor(p.error_bg), QColor(p.error), 2.0 if state == "invalid" else 1.5)
    if state == "filled":
        return _Look(QColor(p.surface), QColor(p.line), 1.0)
    empty_ground = QColor(p.floor)
    empty_ground.setAlpha(0)
    dash = QColor(p.muted)
    dash.setAlphaF(0.65)
    return _Look(empty_ground, dash, 1.5)


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor.fromRgbF(*(x + (y - x) * t for x, y in zip(a.getRgbF(), b.getRgbF())))


class ElidedLabel(QLabel):
    """One line that ends in an ellipsis when it does not fit; the full text is its tooltip."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.set_full_text(text)

    def full_text(self) -> str:
        return self._full

    def set_full_text(self, text: str) -> None:
        self._full = text
        self.setToolTip(text if text else "")
        self._elide()

    def resizeEvent(self, event):  # noqa: N802 (Qt override)
        super().resizeEvent(event)
        self._elide()

    def changeEvent(self, event):  # noqa: N802 (Qt override)
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._elide()

    def _elide(self) -> None:
        width = self.width() if self.width() > 0 else 10_000
        QLabel.setText(self, self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, width))


class DropZone(QFrame):
    """One large card for one input file."""

    chosen = Signal(Path)

    def __init__(self, spec: ZoneSpec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMinimumHeight(172)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self._state = "empty"
        self._resting = "empty"
        self._path: Path | None = None
        self._refusal = ""
        self._drag_reason = ""
        self._from = self._to = _look("empty", theme.current_palette())
        self._fade = QVariantAnimation(self)
        self._fade.setDuration(TRANSITION_MS)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.valueChanged.connect(self.update)

        self._icon = QLabel()
        self._mark = QLabel()      # check or refused mark before the file name
        self._title = ElidedLabel()
        self._title.setProperty("role", "zoneTitle")
        self._sub = ElidedLabel()
        self._sub.setProperty("role", "zoneSub")
        self._status = QLabel()
        self._status.setProperty("role", "zoneStatus")
        self._status.setWordWrap(True)
        self._hint = QLabel("Drop here or click to choose")
        self._hint.setProperty("role", "zoneHint")
        for label in (self._icon, self._mark, self._title, self._sub, self._status, self._hint):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        title_row.addWidget(self._mark)
        title_row.addWidget(self._title, stretch=1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(3)
        layout.addWidget(self._icon, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        layout.addLayout(title_row)
        layout.addWidget(self._sub)
        layout.addWidget(self._status)
        layout.addSpacing(3)
        layout.addWidget(self._hint)
        self._show_state()

    # What the card shows ---------------------------------------------------------------------

    @property
    def state(self) -> str:
        return self._state

    @property
    def path(self) -> Path | None:
        return self._path

    def show_file(self, path: Path) -> None:
        """An accepted file: a check mark, its name and its folder."""
        self._path, self._refusal = path, ""
        self._rest("filled")

    def show_refusal(self, path: Path, message: str) -> None:
        """A file that was taken but cannot be used: its message, on this card (D-066)."""
        self._path, self._refusal = path, message
        self._rest("refused")

    def clear(self) -> None:
        self._path, self._refusal = None, ""
        self._rest("empty")

    def texts(self) -> list[str]:
        """Every line of text the card shows now, in order (for tests and checks)."""
        out = []
        for label in (self._title, self._sub, self._status, self._hint):
            if not label.isHidden():
                out.append(label.full_text() if isinstance(label, ElidedLabel) else label.text())
        return [t for t in out if t]

    def _rest(self, state: str) -> None:
        self._resting = state
        self._set_state(state)

    def _set_state(self, state: str) -> None:
        assert state in STATES, state
        if state == self._state:
            return
        self._from = self._current_look()
        self._state = state
        self._to = _look(state, theme.current_palette())
        self._show_state()
        self._fade.stop()
        self._fade.start()

    def _show_state(self) -> None:
        state, spec = self._state, self.spec
        filled = state == "filled" or (state == "refused" and self._path is not None)
        name = self._path.name if self._path is not None else ""
        self._title.set_full_text(name if filled else spec.title)
        self._mark.setVisible(state in ("filled", "refused") and self._path is not None)
        self._sub.set_full_text(folder_text(self._path.parent) if state == "filled" and self._path else
                                spec.types if state == "empty" else "")
        self._sub.setVisible(state in ("empty", "filled"))
        self._status.setText({"valid": "Drop to use", "invalid": self._drag_reason,
                              "refused": self._refusal}.get(state, ""))
        self._status.setVisible(state in ("valid", "invalid", "refused"))
        self._hint.setVisible(state == "empty")
        self.setProperty("state", state)
        for w in (self, self._title, self._sub, self._status, self._hint):
            w.style().unpolish(w)
            w.style().polish(w)
        self._paint_icons()
        self.update()

    def _paint_icons(self) -> None:
        p = theme.current_palette()
        ratio = self.devicePixelRatioF()
        tone = {"valid": p.accent_text, "invalid": p.error, "refused": p.error}.get(self._state, p.muted)
        self._icon.setPixmap(icons.pixmap(self.spec.icon, tone, 22, ratio))
        mark, colour = ("refused", p.error) if self._state == "refused" else ("check", p.moved)
        self._mark.setPixmap(icons.pixmap(mark, colour, 16, ratio))

    def _current_look(self) -> _Look:
        t = float(self._fade.currentValue() or 0.0) if self._fade.state() == QVariantAnimation.State.Running else 1.0
        return _Look(_mix(self._from.ground, self._to.ground, t), _mix(self._from.border, self._to.border, t),
                     self._from.width + (self._to.width - self._from.width) * t)

    # Painting ---------------------------------------------------------------------------------

    def paintEvent(self, event):  # noqa: N802 (Qt override)
        look = self._current_look()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        border = QColor(theme.current_palette().accent_line) if self.hasFocus() else look.border
        pen = QPen(border, look.width)
        if self._state == "empty" and not self.hasFocus():
            pen.setStyle(Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([3, 2.5])
        painter.setPen(pen)
        painter.setBrush(look.ground)
        inset = look.width / 2
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset),
                                tokens.RADIUS_PX, tokens.RADIUS_PX)

    def changeEvent(self, event):  # noqa: N802 (Qt override)
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange:  # the app stylesheet was rebuilt
            self._fade.stop()
            self._from = self._to = _look(self._state, theme.current_palette())
            self._paint_icons()
            self.update()
        elif event.type() == QEvent.Type.EnabledChange:
            # Locked while a Repair runs: the whole card fades back, text included.
            if self.isEnabled():
                self.setGraphicsEffect(None)
            else:
                faded = QGraphicsOpacityEffect(self)
                faded.setOpacity(0.5)
                self.setGraphicsEffect(faded)

    # Clicking ---------------------------------------------------------------------------------

    def mouseReleaseEvent(self, event):  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.open_dialog()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):  # noqa: N802 (Qt override)
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.open_dialog()
        else:
            super().keyPressEvent(event)

    def open_dialog(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, self.spec.dialog_title, "", self.spec.file_filter)
        if name:
            self.chosen.emit(Path(name))

    # Dragging ---------------------------------------------------------------------------------

    def dragEnterEvent(self, event):  # noqa: N802 (Qt override)
        reason = drag_verdict(dragged_paths(event.mimeData()), self.spec)
        # Accept the enter either way, so the card hears the leave and can say why before release.
        event.acceptProposedAction()
        self._drag_reason = reason or ""
        self._set_state("valid" if reason is None else "invalid")

    def dragMoveEvent(self, event):  # noqa: N802 (Qt override)
        if self._state == "valid":
            event.acceptProposedAction()
        else:
            event.ignore()  # the platform shows the no-drop cursor

    def dragLeaveEvent(self, event):  # noqa: N802 (Qt override)
        self._back_to_rest()

    def dropEvent(self, event):  # noqa: N802 (Qt override)
        paths = dragged_paths(event.mimeData())
        if drag_verdict(paths, self.spec) is None:
            event.acceptProposedAction()
            self._back_to_rest()
            self.chosen.emit(paths[0])
        else:
            event.ignore()
            self._back_to_rest()

    def _back_to_rest(self) -> None:
        self._set_state(self._resting)
