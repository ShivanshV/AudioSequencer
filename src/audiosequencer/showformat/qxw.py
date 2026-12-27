"""QLC+ .qxw reader.

The file is scanned as text, never re-serialised (ADR 0001): every parsed element keeps its
character range in ``ShowFile.text`` so the writer can splice edits in place and pass every
other byte through. QLC+ timeline times are integer milliseconds; they become float ms here and
nothing outside this module sees QLC+ units or XML.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

from audiosequencer.engine import Cue
from audiosequencer.refusals import Refusal

_FUNCTION_OPEN = re.compile(r"<Function\b([^>]*?)(/?)>")
_FUNCTION_CLOSE = "</Function>"
_ENGINE_OPEN = re.compile(r"<Engine\b[^>]*>")
_ENGINE_CLOSE = "</Engine>"
_TRACK_OPEN = re.compile(r"<Track\b([^>]*?)(/?)>")
_TRACK_CLOSE = "</Track>"
_SHOW_FUNCTION = re.compile(r"<ShowFunction\b([^>]*?)/?>")
_TIME_DIVISION = re.compile(r"<TimeDivision\b([^>]*?)/?>")
_SPEED = re.compile(r"<Speed\b([^>]*?)/?>")
_SOURCE = re.compile(r"<Source>(.*?)</Source>", re.S)
_ATTR = re.compile(r'([\w:]+)="([^"]*)"')

FLAGGED_TRACK_PREFIX = "FLAGGED"
"""Track names starting with this mark a Flagged Track written by this tool (D-037, D-048)."""


class ShowFileUnreadable(Refusal):
    """The show file is missing, not UTF-8, or not a QLC+ workspace."""


class NoAudioCue(Refusal):
    """The Show has no Audio Cue, so there is no Old Mix (D-024)."""


class OverlappingAudioCues(Refusal):
    """Two Audio Cues overlap in time, so the Old Mix is ambiguous (D-024, D-029)."""


class OldMixAudioMissing(Refusal):
    """An Audio Cue's file is not where the show file says (D-024)."""


class BeatTimedShow(Refusal):
    """The Show is timed in beats, not supported in the MVP (D-046)."""


class UnresolvedReference(Refusal):
    """A timeline item names a function that is not in the file; QLC+ would silently drop it."""


@dataclass(frozen=True)
class TextRange:
    """Half-open character range ``[start, end)`` into ``ShowFile.text``."""

    start: int
    end: int


@dataclass(frozen=True)
class TimelineItem:
    """One ``<ShowFunction>`` on a Track: a Cue or an Audio Cue.

    ``function_type`` and ``function_name`` are None when ``function_id`` names no function in the
    file (QLC+ drops such items on load). ``tag`` is the range of the whole ``<ShowFunction .../>`` tag.
    """

    cue_id: str
    track_id: int
    function_id: int
    function_type: str | None
    start_ms: float
    duration_ms: float
    locked: bool
    tag: TextRange
    function_name: str | None = None


@dataclass(frozen=True)
class Track:
    """One Track of a Show. ``element`` covers ``<Track ...>`` through ``</Track>`` (or ``/>``)."""

    id: int
    name: str
    muted: bool
    items: tuple[TimelineItem, ...]
    element: TextRange

    @property
    def is_flagged(self) -> bool:
        return self.name.startswith(FLAGGED_TRACK_PREFIX)


@dataclass(frozen=True)
class AudioCue:
    """An Audio Cue in Show time, with its audio file resolved against the show file's folder."""

    cue_id: str
    function_id: int
    name: str
    start_ms: float
    duration_ms: float
    path: Path

    @property
    def end_ms(self) -> float:
        return self.start_ms + self.duration_ms


@dataclass(frozen=True)
class Show:
    """A QLC+ Show function. ``refusal`` is set when the Show cannot be repaired."""

    function_id: int
    name: str
    tracks: tuple[Track, ...]
    audio_cues: tuple[AudioCue, ...]
    element: TextRange
    refusal: Refusal | None

    @property
    def items(self) -> tuple[TimelineItem, ...]:
        return tuple(i for t in self.tracks for i in t.items)

    @property
    def cues(self) -> tuple[Cue, ...]:
        """Every lighting Cue (not Audio Cues, not dangling items), in file order."""
        return tuple(Cue(i.cue_id, i.start_ms, i.duration_ms) for i in self.items
                     if i.function_type not in (None, "Audio"))

    @property
    def has_flagged_track(self) -> bool:
        """True when an earlier repair left a Flagged Track (D-048): a warning, not a refusal."""
        return any(t.is_flagged for t in self.tracks)

    def raise_if_refused(self) -> None:
        if self.refusal is not None:
            raise self.refusal


@dataclass(frozen=True)
class _Function:
    id: int
    type: str
    name: str
    duration_ms: float
    source: str | None
    element: TextRange


@dataclass(frozen=True)
class ShowFile:
    """A loaded .qxw. ``text`` is the file decoded exactly (no newline translation)."""

    path: Path
    text: str
    shows: tuple[Show, ...]
    max_function_id: int

    def show(self, function_id: int) -> Show:
        for s in self.shows:
            if s.function_id == function_id:
                return s
        raise KeyError(function_id)


def load_show_file(path: str | Path) -> ShowFile:
    """Read a .qxw and list its Shows; raise ``ShowFileUnreadable`` if it is not one."""
    path = Path(path)
    try:
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        raise ShowFileUnreadable(f"The show file was not found: {path}") from None
    except (OSError, UnicodeDecodeError):
        raise ShowFileUnreadable(f"The show file could not be read: {path}") from None
    return parse_show_text(text, path)


def parse_show_text(text: str, path: str | Path) -> ShowFile:
    """Parse .qxw ``text`` as if read from ``path`` (audio paths resolve against its folder)."""
    path = Path(path)
    if "<Workspace" not in text:
        raise ShowFileUnreadable(f"This is not a QLC+ show file (.qxw): {path.name}")
    functions = _functions(text)
    shows = tuple(_show(text, f, functions, path.parent) for f in functions.values()
                  if f.type == "Show")
    return ShowFile(path=path, text=text, shows=shows,
                    max_function_id=max(functions, default=-1))


def _attrs(text: str) -> dict[str, str]:
    return {k: html.unescape(v) for k, v in _ATTR.findall(text)}


def _int(value: str | None) -> int:
    try:
        return int(value) if value is not None else 0
    except ValueError:
        return 0


def _element_end(text: str, open_match: re.Match, close_tag: str) -> int:
    """End offset of an element whose open tag is ``open_match`` (group 2 = "/" if empty)."""
    if open_match.group(2):
        return open_match.end()
    close = text.find(close_tag, open_match.end())
    return len(text) if close < 0 else close + len(close_tag)


def _engine_range(text: str) -> tuple[int, int]:
    """Where function definitions live: inside ``<Engine>``. The Virtual Console also writes
    ``<Function ID="n"/>`` and ``<Function>n</Function>`` as references, outside it."""
    m = _ENGINE_OPEN.search(text)
    if m is None:
        return 0, len(text)
    close = text.find(_ENGINE_CLOSE, m.end())
    return m.end(), len(text) if close < 0 else close


def _functions(text: str) -> dict[int, _Function]:
    found = {}
    start, stop = _engine_range(text)
    for m in _FUNCTION_OPEN.finditer(text, start, stop):
        attrs = _attrs(m.group(1))
        if "Type" not in attrs:
            continue  # a reference to a function, not a definition
        end = _element_end(text, m, _FUNCTION_CLOSE)
        body = text[m.end():end]
        speed = _SPEED.search(body)
        source = _SOURCE.search(body)
        fid = _int(attrs.get("ID"))
        found[fid] = _Function(
            id=fid, type=attrs.get("Type", ""), name=attrs.get("Name", ""),
            duration_ms=float(_int(_attrs(speed.group(1)).get("Duration"))) if speed else 0.0,
            source=html.unescape(source.group(1).strip()) if source else None,
            element=TextRange(m.start(), end))
    return found


def _show(text: str, show_fn: _Function, functions: dict[int, _Function], folder: Path) -> Show:
    start, end = show_fn.element.start, show_fn.element.end
    tracks = []
    for m in _TRACK_OPEN.finditer(text, start, end):
        attrs = _attrs(m.group(1))
        track_end = _element_end(text, m, _TRACK_CLOSE)
        track_id = _int(attrs.get("ID"))
        items = []
        for n, sf in enumerate(_SHOW_FUNCTION.finditer(text, m.end(), track_end)):
            a = _attrs(sf.group(1))
            fn = functions.get(_int(a.get("ID")))
            duration = float(_int(a.get("Duration")))
            if duration == 0 and fn is not None:
                duration = fn.duration_ms
            items.append(TimelineItem(
                cue_id=f"{track_id}:{n}", track_id=track_id, function_id=_int(a.get("ID")),
                function_type=fn.type if fn else None, start_ms=float(_int(a.get("StartTime"))),
                duration_ms=duration, locked="Locked" in a, tag=TextRange(sf.start(), sf.end()),
                function_name=fn.name if fn else None))
        tracks.append(Track(id=track_id, name=attrs.get("Name", ""),
                            muted=attrs.get("isMute") == "1", items=tuple(items),
                            element=TextRange(m.start(), track_end)))
    audio = []
    for item in (i for t in tracks for i in t.items if i.function_type == "Audio"):
        fn = functions[item.function_id]
        audio.append(AudioCue(cue_id=item.cue_id, function_id=item.function_id, name=fn.name,
                              start_ms=item.start_ms, duration_ms=item.duration_ms,
                              path=folder / Path(fn.source or "")))
    audio.sort(key=lambda a: a.start_ms)
    return Show(function_id=show_fn.id, name=show_fn.name, tracks=tuple(tracks),
                audio_cues=tuple(audio), element=show_fn.element,
                refusal=_refusal(show_fn.name, _time_division(text, show_fn.element), audio))


def _time_division(text: str, show: TextRange) -> str:
    """The Show's TimeDivision Type; QLC+ defaults to "Time" when absent (show.cpp)."""
    m = _TIME_DIVISION.search(text, show.start, show.end)
    return _attrs(m.group(1)).get("Type", "Time") if m else "Time"


def _refusal(name: str, time_division: str, audio: list[AudioCue]) -> Refusal | None:
    if time_division != "Time":
        meter = time_division.removeprefix("BPM_").replace("_", "/")
        return BeatTimedShow(f'The Show "{name}" is timed in beats ({meter}), which this version '
                             "can't repair yet: only Shows timed in minutes and seconds are "
                             "supported.")
    if not audio:
        return NoAudioCue(f'The Show "{name}" has no Audio Cue, so there is no music to repair it '
                          "against. Add the song to its timeline in QLC+ first.")
    for before, after in zip(audio, audio[1:]):
        if after.start_ms < before.end_ms:
            return OverlappingAudioCues(
                f'The Show "{name}" has Audio Cues that overlap: "{after.name}" starts at '
                f'{_clock(after.start_ms)}, before "{before.name}" ends at '
                f"{_clock(before.end_ms)}. Move them apart in QLC+ so the music plays one song "
                "at a time, then try again.")
    for cue in audio:
        if not cue.path.is_file():
            return OldMixAudioMissing(
                f'The music for the Show "{name}" is missing. Its Audio Cue "{cue.name}" plays '
                f"{cue.path}, and no file is there. Put the file back, or fix the Audio Cue in "
                "QLC+.")
    return None


def _clock(ms: float) -> str:
    """Show time as m:ss.mmm, the way a designer reads a timeline."""
    minutes, rest = divmod(round(ms), 60_000)
    return f"{minutes}:{rest // 1000:02d}.{rest % 1000:03d}"
