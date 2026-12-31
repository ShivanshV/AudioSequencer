"""The parts of the Running and Result screens (M5 #30, D-063, D-065, D-066, D-087).

- ``StageLine``: while a Repair runs, the stage's name in place of the Repair button, with one tick
  per stage. Names and counts only, never a percentage (D-065).
- ``ProblemNotice``: a refused Repair or save, inline above the Repair button (D-066).
- ``WarningsNotice``: the Result screen's warnings in one soft-tinted area with no border; taller
  than about 170 px it scrolls and its bottom edge fades out (D-087).
- ``ResultScreen``: the result, in place of the inputs: the Show, the saved copy, large Moved, Cut
  and Flagged counts coloured by outcome, the warnings, Open report and Show in Finder or Explorer,
  and a quiet "Repair another".

Plain text in, signals out: these widgets know nothing of Repair, timing or any file format. Text
colours and grounds come from the app stylesheet (gui/theme.py); what paints itself (icons, ticks,
the fade) reads the current token palette and repaints when the stylesheet is rebuilt.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import audiosequencer.tokens as tokens
from audiosequencer.gui import icons, theme

WARNINGS_MAX_HEIGHT = 168   # about 170 px (D-087), as in the mockup
FADE_HEIGHT = 26
REVEAL_LABEL = {"darwin": "Show in Finder", "win32": "Show in Explorer"}
SAFE_LINE = "Your original show file and music were not changed."


class _Icon(QLabel):
    """A bundled icon in a token colour, redrawn when the stylesheet (the scheme) changes."""

    def __init__(self, name: str, tone: str, size: int = 16, parent=None):
        super().__init__(parent)
        self._name, self._tone, self._size = name, tone, size
        self.setFixedSize(size, size)
        self._draw()

    def _draw(self) -> None:
        colour = getattr(theme.current_palette(), self._tone)
        self.setPixmap(icons.pixmap(self._name, colour, self._size, self.devicePixelRatioF()))

    def changeEvent(self, event):  # noqa: N802 (Qt override)
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange:
            self._draw()


# Running ---------------------------------------------------------------------------------------

class StageTicks(QWidget):
    """One short square tick per stage: done ones solid, the running one shimmering, the rest
    a hairline colour (like the mockup's tape marks)."""

    TICK, HEIGHT, GAP = 18, 6, 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._total, self._current = 0, -1
        self._shimmer = QVariantAnimation(self)
        self._shimmer.setDuration(1200)
        self._shimmer.setStartValue(0.0)
        self._shimmer.setEndValue(1.0)
        self._shimmer.setLoopCount(-1)
        self._shimmer.valueChanged.connect(self.update)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_progress(self, current: int, total: int) -> None:
        """``current`` is the running stage's index, or -1 before the first one starts."""
        self._current, self._total = current, total
        self.updateGeometry()
        if 0 <= current < total and self.isVisible():
            if self._shimmer.state() != QVariantAnimation.State.Running:
                self._shimmer.start()
        else:
            self._shimmer.stop()
        self.update()

    def sizeHint(self) -> QSize:  # noqa: D102 (Qt override)
        n = max(self._total, 1)
        return QSize(n * self.TICK + (n - 1) * self.GAP, self.HEIGHT)

    def showEvent(self, event):  # noqa: N802 (Qt override)
        super().showEvent(event)
        self.set_progress(self._current, self._total)

    def hideEvent(self, event):  # noqa: N802 (Qt override)
        super().hideEvent(event)
        self._shimmer.stop()

    def paintEvent(self, event):  # noqa: N802 (Qt override)
        p = theme.current_palette()
        painter = QPainter(self)
        y = (self.height() - self.HEIGHT) / 2
        for i in range(self._total):
            rect = QRectF(i * (self.TICK + self.GAP), y, self.TICK, self.HEIGHT)
            if i < self._current:
                painter.fillRect(rect, QColor(p.text))
            elif i == self._current:
                t = float(self._shimmer.currentValue() or 0.0)
                gradient = QLinearGradient(rect.left() - self.TICK + t * 2 * self.TICK, 0,
                                           rect.left() + t * 2 * self.TICK, 0)
                gradient.setColorAt(0.0, QColor(p.line))
                gradient.setColorAt(0.5, QColor(p.text))
                gradient.setColorAt(1.0, QColor(p.line))
                painter.fillRect(rect, gradient)
            else:
                painter.fillRect(rect, QColor(p.line))

    def changeEvent(self, event):  # noqa: N802 (Qt override)
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange:
            self.update()


class StageLine(QWidget):
    """While a Repair runs: ticks, "Matching old to new…" and "Stage 3 of 5". Before the first
    stage is told it reads "Starting…"."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ticks = StageTicks()
        self.name = QLabel()
        self.name.setObjectName("stageName")
        self.count = QLabel()
        self.count.setObjectName("stageCount")
        self.count.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addWidget(self.ticks)
        row.addWidget(self.name)
        row.addWidget(self.count, stretch=1)
        self.starting(0)

    def starting(self, total: int) -> None:
        self.ticks.set_progress(-1, total)
        self.name.setText("Starting…")
        self.count.setText("")

    def show_stage(self, name: str, index: int, total: int) -> None:
        self.ticks.set_progress(index, total)
        self.name.setText(f"{name}…")
        self.count.setText(f"Stage {index + 1} of {total}")

    def stop(self) -> None:
        self.ticks.set_progress(-1, 0)


# Problems --------------------------------------------------------------------------------------

class ProblemNotice(QFrame):
    """A refused Repair or save, shown in the window above the Repair button (D-066)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("problem")
        self.title = QLabel()
        self.title.setObjectName("problemTitle")
        self.title.setWordWrap(True)
        self.message = QLabel()
        self.message.setObjectName("problemMessage")
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(self.title)
        text.addWidget(self.message)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 13, 11)
        row.setSpacing(10)
        row.addWidget(_Icon("refused", "error"), alignment=Qt.AlignmentFlag.AlignTop)
        row.addLayout(text, stretch=1)

    def tell(self, title: str, message: str) -> None:
        self.title.setText(title)
        self.message.setText(message)


class _Fade(QWidget):
    """The warnings' bottom edge fading out into the floor when the list overflows (D-087)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):  # noqa: N802 (Qt override)
        ground = QColor(theme.current_palette().warning_bg)
        clear = QColor(ground)
        clear.setAlpha(0)
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.0, clear)
        gradient.setColorAt(1.0, ground)
        shape = QPainterPath()  # keep the notice's rounded bottom corners
        r = tokens.RADIUS_PX
        shape.addRoundedRect(QRectF(0, -r, self.width(), self.height() + r), r, r)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillPath(shape, gradient)


class WarningsNotice(QScrollArea):
    """Every warning of a Repair, one per row, the low-match warning first and in bold."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("warnings")
        self.setAccessibleName("Warnings")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # reachable to scroll from the keyboard
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._body = QWidget()
        self._body.setObjectName("warningsBody")
        self._rows = QVBoxLayout(self._body)
        self._rows.setSpacing(0)
        self.setWidget(self._body)
        self.viewport().setAutoFillBackground(False)
        self._body.setAutoFillBackground(False)
        self._fade = _Fade(self)
        self._fade.hide()
        self._texts: list[QLabel] = []

    def set_warnings(self, low_match: list[str], others: list[str]) -> None:
        while self._rows.count():
            item = self._rows.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self._texts = []
        for i, (message, low) in enumerate([(m, True) for m in low_match] + [(m, False) for m in others]):
            if i:
                rule = QFrame()
                rule.setProperty("role", "warningRule")
                rule.setFixedHeight(1)
                self._rows.addWidget(rule)
            self._rows.addWidget(self._row(message, low))
        self.verticalScrollBar().setValue(0)
        self._fit()

    def messages(self) -> list[str]:
        return [label.text() for label in self._texts]

    def overflows(self) -> bool:
        return self._natural_height() > WARNINGS_MAX_HEIGHT

    def _row(self, message: str, low_match: bool) -> QWidget:
        row = QWidget()
        text = QLabel(message)
        text.setProperty("role", "warningText")
        text.setProperty("lowMatch", low_match)
        text.setWordWrap(True)
        text.setTextFormat(Qt.TextFormat.PlainText)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._texts.append(text)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 9, 0, 9)
        layout.setSpacing(10)
        layout.addWidget(_Icon("warning", "warning"), alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(text, stretch=1)
        return row

    def _natural_height(self) -> int:
        self._rows.setContentsMargins(13, 2, 13, 2)
        width = max(self.viewport().width(), 1) if self.width() > 0 else 480
        return self._rows.totalHeightForWidth(width) if self._rows.hasHeightForWidth() \
            else self._body.sizeHint().height()

    def _fit(self) -> None:
        natural = self._natural_height()
        overflow = natural > WARNINGS_MAX_HEIGHT
        # Room under the last warning so it can scroll clear of the fade.
        self._rows.setContentsMargins(13, 2, 13 + (8 if overflow else 0), 22 if overflow else 2)
        height = min(natural, WARNINGS_MAX_HEIGHT)
        if self.height() != height:
            self.setFixedHeight(height)
        self._fade.setVisible(overflow)
        self._place_fade()

    def _place_fade(self) -> None:
        self._fade.setGeometry(0, self.height() - FADE_HEIGHT, self.viewport().width(), FADE_HEIGHT)
        self._fade.raise_()

    def resizeEvent(self, event):  # noqa: N802 (Qt override)
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self._fit()
        else:
            self._place_fade()

    def changeEvent(self, event):  # noqa: N802 (Qt override)
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange:
            self._fade.update()


# Result ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ResultView:
    """What the Result screen shows, already in words and numbers (made by the window from the
    Repair's result, which this module never sees)."""

    show_name: str
    saved_name: str
    moved: int
    cut: int
    flagged: int
    low_match: tuple[str, ...]
    warnings: tuple[str, ...]


class ResultScreen(QWidget):
    """The result, in place of the inputs (D-063)."""

    open_report = Signal()
    reveal = Signal()
    repair_another = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.show_name = QLabel()
        self.show_name.setObjectName("showName")
        self.show_name.setWordWrap(True)
        self.show_name.setTextFormat(Qt.TextFormat.PlainText)
        _tight(self.show_name, 98)
        self.saved = QLabel()
        self.saved.setObjectName("savedLine")
        self.saved.setWordWrap(True)
        self.saved.setTextFormat(Qt.TextFormat.RichText)
        saved_row = QHBoxLayout()
        saved_row.setSpacing(6)
        saved_row.addWidget(_Icon("check", "moved"), alignment=Qt.AlignmentFlag.AlignTop)
        saved_row.addWidget(self.saved, stretch=1)

        self.counts: dict[str, QLabel] = {}
        counts = QHBoxLayout()
        counts.setSpacing(48)
        for outcome in ("Moved", "Cut", "Flagged"):
            number = QLabel("0")
            number.setObjectName(f"count{outcome}")
            number.setProperty("role", "count")
            _tight(number, 96.5)
            word = QLabel(outcome)
            word.setProperty("role", "countLabel")
            cell = QVBoxLayout()
            cell.setSpacing(2)
            cell.addWidget(number)
            cell.addWidget(word)
            counts.addLayout(cell)
            self.counts[outcome] = number
        counts.addStretch(1)

        self.warnings = WarningsNotice()
        self.open_report_button = QPushButton("Open report")
        self.open_report_button.setProperty("primary", True)
        self.open_report_button.clicked.connect(self.open_report)
        self.reveal_button = QPushButton(REVEAL_LABEL.get(sys.platform, "Show in folder"))
        self.reveal_button.clicked.connect(self.reveal)
        self.again_button = QPushButton("Repair another")
        self.again_button.setObjectName("repairAnother")
        self.again_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.again_button.setToolTip("Back to the inputs, with the same show file and Show")
        self.again_button.clicked.connect(self.repair_another)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addWidget(self.open_report_button)
        buttons.addWidget(self.reveal_button)
        buttons.addStretch(1)
        buttons.addWidget(self.again_button)
        self.safe = QLabel(SAFE_LINE)
        self.safe.setObjectName("safe")
        self.safe.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addSpacing(6)
        layout.addWidget(self.show_name)
        layout.addSpacing(4)
        layout.addLayout(saved_row)
        layout.addSpacing(26)
        layout.addLayout(counts)
        layout.addSpacing(22)
        layout.addWidget(self.warnings)
        self._warnings_gap = 24
        layout.addSpacing(self._warnings_gap)
        layout.addLayout(buttons)
        layout.addSpacing(16)
        layout.addWidget(self.safe)
        layout.addStretch(1)

    def show_result(self, view: ResultView) -> None:
        self.show_name.setText(view.show_name)
        self.saved.setText(f"Repaired and saved as <b>{_escape(view.saved_name)}</b> next to the New Mix.")
        for outcome, n in (("Moved", view.moved), ("Cut", view.cut), ("Flagged", view.flagged)):
            self.counts[outcome].setText(str(n))
        self.warnings.set_warnings(list(view.low_match), list(view.warnings))
        self.warnings.setVisible(bool(view.low_match or view.warnings))


def _tight(label: QLabel, percent: float) -> None:
    """Large type set a little tighter, as in the mockup (letter spacing is not a stylesheet
    property, so it goes on the font; the stylesheet's size and weight merge on top)."""
    font = label.font()
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, percent)
    label.setFont(font)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
