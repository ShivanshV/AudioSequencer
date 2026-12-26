"""QLC+ .qxw writer: text-level edits of one Show's timeline plus one added Audio function.

Nothing is re-serialised (D-012, ADR 0001). The writer splices replacements into the exact
character ranges the reader recorded, so every byte outside the edited ``<ShowFunction>`` tags and
the inserted Audio function passes through unchanged. Times arrive as float ms and leave as the
integer milliseconds QLC+ reads.
"""
from __future__ import annotations

import html
import re
from collections.abc import Mapping
from dataclasses import dataclass

from audiosequencer.showformat.qxw import ShowFile, TextRange, UnresolvedReference, parse_show_text


@dataclass(frozen=True)
class Placement:
    """Where a Cue goes in the repaired Show, in Show time (ms)."""

    start_ms: float
    duration_ms: float


@dataclass(frozen=True)
class NewAudio:
    """The New Mix as the repaired Show's single Audio Cue.

    ``source`` is written verbatim (unescaped) as the Audio function's ``<Source>``, normally a
    path relative to the saved show's folder (D-020). ``duration_ms`` is the decoded length (D-013).
    """

    name: str
    source: str
    start_ms: float
    duration_ms: float


def write_repaired_show(show_file: ShowFile, show_id: int,
                        placements: Mapping[str, Placement | None], audio: NewAudio) -> str:
    """The text of ``show_file`` with Show ``show_id`` repaired.

    ``placements`` maps a Cue id to its new placement, or to None to take it off the timeline
    (its function stays in the file, D-022). Cues not in ``placements`` are left as they are.
    The Show's Audio Cues are replaced by one Audio Cue for ``audio`` (D-025, D-029, D-030): the
    first old Audio Cue's tag is pointed at a new Audio function, the others are removed, and
    the old Audio functions are kept.
    """
    text = show_file.text
    show = show_file.show(show_id)
    new_id = show_file.max_function_id + 1
    edits: list[tuple[TextRange, str]] = []
    for item in show.items:
        if item.function_type == "Audio":
            if item.cue_id == show.audio_cues[0].cue_id:
                tag = _set_attr(text[item.tag.start:item.tag.end], "ID", str(new_id))
                edits.append((item.tag, _timed(tag, audio.start_ms, audio.duration_ms)))
            else:
                edits.append((_line_of(text, item.tag), ""))
        elif item.cue_id in placements:
            placement = placements[item.cue_id]
            if placement is None:
                edits.append((_line_of(text, item.tag), ""))
            else:
                tag = text[item.tag.start:item.tag.end]
                edits.append((item.tag, _timed(tag, placement.start_ms, placement.duration_ms)))
    end = _after_last_function(text)
    edits.append((TextRange(end, end), _audio_function(new_id, audio)))
    for where, replacement in sorted(edits, key=lambda e: e[0].start, reverse=True):
        text = text[:where.start] + replacement + text[where.end:]
    _check_references(text, show_file, show_id)
    return text


def _check_references(text: str, show_file: ShowFile, show_id: int) -> None:
    """Every item on the repaired timeline must name a function in the file (ADR 0001)."""
    show = parse_show_text(text, show_file.path).show(show_id)
    for track in show.tracks:
        for item in track.items:
            if item.function_type is None:
                raise UnresolvedReference(
                    f'The Show "{show.name}" has an item on its track "{track.name}" that refers '
                    f"to function {item.function_id}, which is not in the file. QLC+ would "
                    "silently drop it, so the repaired show was not written. Open the show in "
                    "QLC+, remove or fix that item, save, and try again.")


def _ms(value: float) -> int:
    """QLC+ reads timeline times with toUInt(): non-negative integer milliseconds."""
    return max(0, round(value))


def _timed(tag: str, start_ms: float, duration_ms: float) -> str:
    tag = _set_attr(tag, "StartTime", str(_ms(start_ms)))
    return _set_attr(tag, "Duration", str(max(1, _ms(duration_ms))))


def _set_attr(tag: str, name: str, value: str) -> str:
    pattern = re.compile(rf'(\s{name}=")[^"]*(")')
    if pattern.search(tag):
        return pattern.sub(lambda m: m.group(1) + value + m.group(2), tag, count=1)
    end = len(tag) - (2 if tag.endswith("/>") else 1)
    return f'{tag[:end]} {name}="{value}"{tag[end:]}'


def _line_of(text: str, tag: TextRange) -> TextRange:
    """The tag plus the newline and indentation before it, so removing it leaves no blank line."""
    newline = text.rfind("\n", 0, tag.start)
    if newline >= 0 and text[newline + 1:tag.start].strip() == "":
        return TextRange(newline, tag.end)
    return tag


def _after_last_function(text: str) -> int:
    """Insertion point for a new function: after the last ``</Function>`` (keeps ID order)."""
    close = text.rfind("</Function>")
    return close + len("</Function>")


def _audio_function(function_id: int, audio: NewAudio) -> str:
    name, source = html.escape(audio.name, quote=True), html.escape(audio.source, quote=True)
    return (f'\n  <Function ID="{function_id}" Type="Audio" Name="{name}">'
            f'\n   <Speed FadeIn="0" FadeOut="0" Duration="{max(1, _ms(audio.duration_ms))}"/>'
            "\n   <RunOrder>SingleShot</RunOrder>"
            f"\n   <Source>{source}</Source>"
            "\n  </Function>")
