"""Repair seam, the HTML report: Save writes ``<name> - report.html`` beside the repaired show.

Uses the single-Audio-Cue fixtures: the New Mix is the Old Mix with Old Mix 20-30 s cut out, and
Show time = Old Mix time + 2 s.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pytest
from synth import speed_up

from test_repair_single_audio_cue import (  # noqa: F401  (fixtures)
    MAIN_SHOW, RATE, folder, music, new_mix, old_music, repair_and_save, show_path, write_wav)

from audiosequencer import repair


class _Page(HTMLParser):
    """The report as a reader sees it: visible text, tables by id, and every resource link."""

    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.tables: dict[str, list[list[str]]] = {}
        self.links: list[str] = []
        self._table: str | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for name in ("src", "href", "action", "data"):
            if attrs.get(name):
                self.links.append(attrs[name])
        if tag in ("style", "script"):
            self._skip += 1
        if tag == "table":
            self._table = attrs.get("id")
            self.tables[self._table] = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._skip -= 1
        elif tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.tables[self._table].append(self._row)
            self._row = None
        elif tag == "table":
            self._table = None

    def handle_data(self, data):
        if self._skip:
            return
        self.text.append(data)
        if self._cell is not None:
            self._cell.append(data)

    @property
    def visible(self) -> str:
        return " ".join(" ".join(self.text).split())


def report_of(out: Path) -> tuple[str, _Page]:
    html = (out.parent / f"{out.stem} - report.html").read_text(encoding="utf-8")
    page = _Page()
    page.feed(html)
    page.close()
    return html, page


def body_rows(page: _Page, table: str) -> list[list[str]]:
    return page.tables[table][1:]  # first row is the header


def seconds(clock: str) -> float:
    minutes, secs = re.fullmatch(r"(\d+):(\d\d\.\d{3})", clock).groups()
    return 60 * int(minutes) + float(secs)


def test_save_writes_a_self_contained_report_beside_the_repaired_show(folder):
    result, out = repair_and_save(folder, "Show - repaired.qxw")
    saved = repair.save(result, out)
    report = out.parent / "Show - repaired - report.html"
    assert report.is_file()
    assert saved.report_path == report
    html, page = report_of(out)
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert page.links == []  # no images, stylesheets, scripts or links to fetch
    assert "@import" not in html and "url(" not in html


def test_report_lists_every_cue_with_outcome_old_and_new_time_and_reason(folder):
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    header, *rows = page.tables["cues"]
    assert header == ["Cue", "Track", "Outcome", "Old time", "New time", "Why"]
    by_old = {r[3]: r for r in rows}
    assert len(rows) == 4 == len(by_old)
    assert by_old["0:00.500"][:3] == ["Chase", "Lights", "Moved"]
    assert by_old["0:00.500"][4] == "0:00.500"  # before the Audio Cue: stays put (D-035)
    assert by_old["0:07.000"][:3] == ["Flicker", "Lights", "Moved"]
    assert abs(seconds(by_old["0:07.000"][4]) - 7.0) <= 0.05
    assert abs(seconds(by_old["0:42.000"][4]) - 32.0) <= 0.05  # 10 s earlier
    cut = by_old["0:27.000"]
    assert cut[:3] == ["Chase", "Lights", "Cut"]
    assert cut[4] == "" and cut[5]  # no new time, and a reason


def test_report_lists_cut_cues_with_their_original_times(folder):
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    assert body_rows(page, "cut") == [["Chase", "Lights", "0:27.000"]]


def span(cell: str) -> tuple[float, float]:
    start, end = cell.split(" to ")
    return seconds(start), seconds(end)


def test_report_shows_which_old_music_went_where_at_what_speed(folder):
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    header, *rows = page.tables["music-map"]
    assert header == ["Old music", "New music", "Speed", "Match"]
    sections = [(span(r[0]), span(r[1]), r[2], r[3]) for r in rows]
    assert len(sections) == 2
    (old1, new1, speed1, match1), (old2, new2, speed2, match2) = sections
    assert abs(old1[0]) <= 0.05 and abs(old1[1] - 20) <= 0.05 and abs(new1[1] - 20) <= 0.05
    assert abs(old2[0] - 30) <= 0.05 and abs(new2[0] - 20) <= 0.05 and abs(new2[1] - 50) <= 0.05
    assert speed1 == speed2 == "Same speed"
    assert match1 == match2 == "Sure"
    assert "gaps" not in page.tables
    assert "No new music" in page.visible


@pytest.mark.parametrize("ratio, wording", [(1.05, "5.0% faster"), (0.95, "5.0% slower")])
def test_report_words_a_speed_change_as_percent_faster_or_slower(folder, old_music, ratio, wording):
    # Old Mix 30-60 s now plays at ``ratio`` times its old speed (pitch not kept).
    write_wav(new_mix(folder), np.concatenate(
        [old_music[:30 * RATE], speed_up(old_music[30 * RATE:], ratio, keep_pitch=False)]))
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    speeds = [r[2] for r in body_rows(page, "music-map")]
    assert speeds[0] == "Same speed"
    assert wording in speeds


def test_report_lists_new_music_as_gaps_with_times(folder, old_music):
    # 8 s of music the Old Mix never had, inserted at 20 s in place of Old Mix 20-30 s.
    write_wav(new_mix(folder), np.concatenate(
        [old_music[:20 * RATE], music(8.0, RATE, seed=7), old_music[30 * RATE:]]))
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    header, *rows = page.tables["gaps"]
    assert header == ["From", "To", "Length"]
    gaps = [span(f"{r[0]} to {r[1]}") for r in rows]
    assert abs(gaps[0][0] - 20) <= 0.05 and abs(gaps[-1][1] - 28) <= 0.05
    assert all(r[2].endswith(" s") for r in rows)


def test_report_carries_the_low_match_warning(folder):
    write_wav(new_mix(folder), music(50.0, RATE, seed=99))  # a different song
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    (low,) = [w for w in result.warnings if w.kind is repair.WarningKind.LOW_MATCH]
    assert body_rows(page, "warnings") == [[low.message]]
    assert "right New Mix" in page.visible


def test_report_carries_overlap_warnings(folder):
    text = show_path(folder).read_text(encoding="utf-8").replace(
        '<Track ID="7" Name="Empty" isMute="1"/>',
        '<Track ID="7" Name="Extra" isMute="0">\n'
        '    <ShowFunction ID="3" StartTime="1500" Duration="26000" Color="#646464"/>\n'
        '    <ShowFunction ID="4" StartTime="37000" Duration="1000" Color="#646464"/>\n'
        '   </Track>')
    show_path(folder).write_text(text, encoding="utf-8")
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    (overlap,) = body_rows(page, "warnings")
    assert "overlap" in overlap[0] and '"Flicker"' in overlap[0] and '"Chase"' in overlap[0]


def test_report_notes_every_place_repeated_music_now_plays(folder, old_music):
    # Old Mix 38-44 s plays twice: New Mix 38-44 s and again at 44-50 s (D-036).
    write_wav(new_mix(folder), np.concatenate([old_music[:44 * RATE], old_music[38 * RATE:]]))
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    repeated = next(r for r in body_rows(page, "cues") if r[3] == "0:42.000")
    first, also = repeated[4].split(", also at ")
    assert abs(seconds(first) - 42) <= 0.05 and abs(seconds(also) - 48) <= 0.05


TECHNICAL = re.compile(r"None|Outcome\.|Traceback|Error|Span\(|Segment|ratio|confidence|\bms\b|"
                       r"cue_id|\b\d+:\d+\b(?!\.\d{3})|\d\.\d{4,}")


def test_report_is_in_plain_language(folder):
    write_wav(new_mix(folder), music(50.0, RATE, seed=99))  # a different song: Flagged and Cut
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    assert "Song & Co (v2).wav" in page.visible  # names shown as written, not as markup
    assert '"Main"' in page.visible and "Show.qxw" in page.visible
    assert TECHNICAL.search(page.visible) is None, TECHNICAL.search(page.visible)
    for row in body_rows(page, "cues"):
        if row[2] != "Moved":
            assert row[5], row  # every Cut or Flagged Cue says why
