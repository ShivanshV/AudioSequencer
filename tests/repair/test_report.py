"""Repair seam, the HTML report: Save writes ``<name> - report.html`` beside the repaired show.

The Report is a to-do list first and a record second (D-068): header, headline, warnings notice,
"To check" cards, "To program" Gaps, then the Music Map, Every Cue and Cut Cues folded away.

Uses the single-Audio-Cue fixtures: the New Mix is the Old Mix with Old Mix 20-30 s cut out, and
the Audio Cue starts at 2 s, so Show time = Old Mix time + 2 s = New Mix time + 2 s before the edit.
That late start is what catches a Report mixing up New Mix time and Show time (D-079).
"""
from __future__ import annotations

import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pytest
from synth import speed_up

from test_repair_single_audio_cue import (  # noqa: F401  (fixtures)
    MAIN_SHOW, RATE, folder, music, new_mix, old_music, repair_and_save, show_path, write_wav)

from audiosequencer import repair

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
        "track", "wbr"}
RECORDS = {"card", "gap"}  # a "To check" card, a "To program" entry
FIELDS = {"cue", "track", "time", "why", "also", "from", "to", "length"}


class _Page(HTMLParser):
    """The report as a reader sees it: visible text, tables by id, the folded sections, the
    cards and Gaps with their fields, the warnings in the notice, and every resource link."""

    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.tables: dict[str, list[list[str]]] = {}
        self.links: list[str] = []
        self.ids: dict[str, str] = {}               # element id -> tag
        self.hrefs: dict[str, str] = {}             # element id -> its href
        self.sections: dict[str, list[str]] = {}    # folded section summary -> table ids in it
        self.open_details = 0                       # folded sections open by default
        self.records: dict[str, list[dict[str, str]]] = {k: [] for k in RECORDS}
        self.warnings: list[str] = []
        self.headline = ""
        self._stack: list[tuple[str, set[str], str | None]] = []
        self._table: str | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._summary: list[str] | None = None
        self._details: list[str] = []
        self._record: dict[str, str] | None = None
        self._field: tuple[str, list[str]] | None = None
        self._warning: list[str] | None = None
        self._head: list[str] | None = None
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        for name in ("src", "href", "action", "data"):
            if attrs.get(name):
                self.links.append(attrs[name])
        if attrs.get("id"):
            self.ids[attrs["id"]] = tag
            if attrs.get("href"):
                self.hrefs[attrs["id"]] = attrs["href"]
        if tag in VOID:
            return
        self._stack.append((tag, classes, attrs.get("id")))
        if tag in ("style", "script", "title"):
            self._skip += 1
        if tag == "details":
            self._details.append("")
            self.open_details += "open" in attrs
        elif tag == "summary":
            self._summary = []
        elif tag == "table":
            self._table = attrs.get("id")
            self.tables[self._table] = []
            if self._details:
                self.sections[self._details[-1]].append(self._table)
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        if classes & RECORDS and self._record is None:
            self._record = {}
            self.records[next(iter(classes & RECORDS))].append(self._record)
        elif self._record is not None and classes & FIELDS and self._field is None:
            self._field = (next(iter(classes & FIELDS)), [])
        if attrs.get("id") == "headline":
            self._head = []
        if self._stack[-2:-1] and self._stack[-2][2] == "warnings" and tag == "p":
            self._warning = []

    def handle_endtag(self, tag):
        if tag in VOID or not self._stack:
            return
        open_tag, classes, element_id = self._stack.pop()
        assert open_tag == tag, (open_tag, tag)
        if tag in ("style", "script", "title"):
            self._skip -= 1
        elif tag == "summary" and self._summary is not None:
            summary = " ".join("".join(self._summary).split())
            self._details[-1] = summary
            self.sections[summary] = []
            self._summary = None
        elif tag == "details":
            self._details.pop()
        elif tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.tables[self._table].append(self._row)
            self._row = None
        elif tag == "table":
            self._table = None
        if self._field is not None and classes & FIELDS and self._field[0] in classes:
            self._record[self._field[0]] = " ".join("".join(self._field[1]).split())
            self._field = None
        elif self._record is not None and classes & RECORDS:
            self._record = None
        if element_id == "headline":
            self.headline = " ".join("".join(self._head).split())
            self._head = None
        if tag == "p" and self._warning is not None:
            self.warnings.append(" ".join("".join(self._warning).split()))
            self._warning = None

    def handle_data(self, data):
        if self._skip:
            return
        self.text.append(data)
        for sink in (self._cell, self._summary, self._head, self._warning,
                     self._field[1] if self._field else None):
            if sink is not None:
                sink.append(data)

    @property
    def visible(self) -> str:
        return " ".join(" ".join(self.text).split())

    @property
    def cards(self) -> list[dict[str, str]]:
        return self.records["card"]

    @property
    def gaps(self) -> list[dict[str, str]]:
        return self.records["gap"]


def read_report(path: Path) -> tuple[str, _Page]:
    html = path.read_text(encoding="utf-8")
    page = _Page()
    page.feed(html)
    page.close()
    return html, page


def report_of(out: Path) -> tuple[str, _Page]:
    return read_report(out.parent / f"{out.stem} - report.html")


def body_rows(page: _Page, table: str) -> list[list[str]]:
    return page.tables[table][1:]  # first row is the header


def seconds(clock: str) -> float:
    minutes, secs = re.fullmatch(r"(\d+):(\d\d\.\d{3})", clock).groups()
    return 60 * int(minutes) + float(secs)


def whole_seconds(clock: str) -> int:
    minutes, secs = re.fullmatch(r"(\d+):(\d\d)", clock).groups()
    return 60 * int(minutes) + int(secs)


def span(cell: str) -> tuple[float, float]:
    start, end = cell.split(" to ")
    return seconds(start), seconds(end)


# "Flicker" at Show 21.4-22.4 s (old 19.4-20.4 s) crosses the edit at Show 22 s, so it is Flagged,
# with its proposed time where it was: Show 21.4 s, which is New Mix 19.4 s.
CROSSING = '    <ShowFunction ID="3" StartTime="21400" Duration="1000" Color="#646464"/>\n'


def add_to_lights(folder: Path, line: str) -> None:
    text = show_path(folder).read_text(encoding="utf-8")
    before = '    <ShowFunction ID="4" StartTime="500"'
    show_path(folder).write_text(text.replace(before, line + before, 1), encoding="utf-8")


def insert_new_music(folder: Path, old_music: np.ndarray) -> None:
    """8 s of music the Old Mix never had, at New Mix 20 s (Show 22 s), in place of old 20-30 s."""
    write_wav(new_mix(folder), np.concatenate(
        [old_music[:20 * RATE], music(8.0, RATE, seed=7), old_music[30 * RATE:]]))


# ---- the file itself -------------------------------------------------------------------------

def test_save_writes_a_self_contained_report_beside_the_repaired_show(folder):
    result, out = repair_and_save(folder, "Show - repaired.qxw")
    saved = repair.save(result, out)
    report = out.parent / "Show - repaired - report.html"
    assert report.is_file()
    assert saved.report_path == report
    html, page = report_of(out)
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert all(link.startswith("#") for link in page.links)  # only links within the page
    assert re.search(r"<[^>]+\son[a-z]+\s*=", html, re.IGNORECASE) is None  # no event handlers
    assert "<script" not in html.lower()
    assert "@import" not in html and "url(" not in html.replace("url(#", "")
    assert "prefers-color-scheme: dark" in html and "@media print" in html


def test_header_names_the_show_the_repaired_copy_and_when_it_was_repaired(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    out = new_mix(folder).parent / "Show (repaired 2).qxw"
    repair.save(result, out, now=datetime(2026, 12, 30, 22, 41))
    _, page = report_of(out)
    header = page.visible.split(page.headline)[0]
    assert "Main" in header and "from Show.qxw" in header
    assert "Show (repaired 2).qxw" in header
    assert "30 Dec 2026" in header and "22:41" in header


def test_header_shows_the_app_icon_inline_with_no_outside_reference(folder):
    """The app icon (D-072) is drawn inline in the header, from the same SVG as the builds' .icns
    and .ico, so the Report stays one self-contained file (D-040)."""
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    header = re.search(r"<header>(.*?)</header>", html, re.DOTALL).group(1)
    svg = re.search(r"<svg\b[^>]*>.*?</svg>", header, re.DOTALL)
    assert svg is not None and header.index("<svg") < header.index("<h1>")
    icon = svg.group(0)
    source = (Path(repair.__file__).parent.parent / "app-icon.svg").read_text(encoding="utf-8")
    shapes = re.findall(r"<(?:rect|path)\b[^>]*>", source)
    assert shapes and re.findall(r"<(?:rect|path)\b[^>]*>", icon) == shapes
    assert 'aria-hidden="true"' in icon and 'width="36"' in icon
    assert re.search(r"https?:|href|src=|<image|<use|url\(", icon) is None


def test_save_repaired_dates_the_report_with_the_time_given(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    saved = repair.save_repaired(result, now=datetime(2027, 1, 2, 9, 5))
    _, page = read_report(saved.report_path)
    assert "2 Jan 2027" in page.visible and "09:05" in page.visible
    assert "Show (repaired).qxw" in page.visible


def test_report_keeps_coverage_the_new_mix_length_and_the_files_it_came_from(folder):
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    assert f"{result.coverage_percent:.0f}% of the old music was found in the New Mix" in page.visible
    assert "Song & Co (v2).wav" in page.visible and "0:50 long" in page.visible
    assert "Show.qxw" in page.visible
    assert "Show times" in page.visible and "QLC+ timeline" in page.visible


# ---- the headline ----------------------------------------------------------------------------

def test_headline_states_the_counts_and_reads_clean_when_there_is_nothing_to_do(folder):
    # 4 Cues: 3 Moved, the Chase at old 25 s Cut, none Flagged; no new music.
    result, out = repair_and_save(folder)
    assert result.counts == repair.OutcomeCounts(moved=3, cut=1, flagged=0)
    _, page = report_of(out)
    assert page.headline == ("3 of 4 Cues moved cleanly. 1 was Cut because its music is gone. "
                             "Nothing to check. No new music to program.")


def test_headline_asks_to_check_flagged_cues_and_program_the_new_music(folder, old_music):
    add_to_lights(folder, CROSSING)
    insert_new_music(folder, old_music)
    result, out = repair_and_save(folder)
    counts, gaps = result.counts, len(result.gaps)
    assert counts.flagged == 1 and gaps >= 1  # the engine may split the new music in two
    _, page = report_of(out)
    assert page.headline.startswith(f"{counts.moved} of 5 Cues moved cleanly. ")
    assert "Check 1 Flagged Cue on the Flagged Track in QLC+." in page.headline
    total = round(sum(g.new.duration_ms for g in result.gaps) / 1000)
    assert 7 <= total <= 8
    assert page.headline.endswith(
        f"1 stretch of new music ({total} s) has no Cues yet." if gaps == 1 else
        f"{gaps} stretches of new music ({total} s) have no Cues yet.")


@pytest.mark.parametrize("gap_seconds, wording", [
    ((30.0,), "1 stretch of new music (30 s) has no Cues yet."),
    ((4.0, 12.6), "2 stretches of new music (17 s) have no Cues yet."),
    ((150.0, 116.0), "2 stretches of new music (about 4 min) have no Cues yet."),
    ((59.7,), "1 stretch of new music (about 1 min) has no Cues yet."),
])
def test_headline_sums_gap_time_to_whole_minutes_or_seconds_under_a_minute(
        folder, gap_seconds, wording):
    from audiosequencer.engine import Gap, Span
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    start, gaps = 0.0, []
    for length in gap_seconds:
        gaps.append(Gap(Span(start * 1000, (start + length) * 1000)))
        start += length + 10
    html = repair.render_report(_with(result, gaps=tuple(gaps)))
    page = _Page()
    page.feed(html)
    assert page.headline.endswith(wording)


def test_headline_leaves_out_cut_when_nothing_was_cut(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    kept = tuple(c for c in result.cues if c.outcome.outcome is not repair_outcome("CUT"))
    page = _Page()
    page.feed(repair.render_report(_with(result, cues=kept)))
    assert page.headline == "3 of 3 Cues moved cleanly. Nothing to check. No new music to program."


def repair_outcome(name: str):
    from audiosequencer.engine import Outcome
    return Outcome[name]


def _with(result, **changes):
    from dataclasses import replace
    return replace(result, **changes)


# ---- To check --------------------------------------------------------------------------------

def test_one_to_check_card_per_flagged_cue_with_name_track_show_time_and_reason(folder):
    add_to_lights(folder, CROSSING)
    result, out = repair_and_save(folder)
    (flagged,) = [c for c in result.cues if c.outcome.outcome is repair_outcome("FLAGGED")]
    _, page = report_of(out)
    (card,) = page.cards
    assert card["cue"] == "Flicker" and card["track"] == "Lights"
    assert card["time"] == "0:21"  # Show time 21.4 s; New Mix time would read 0:19 (D-079)
    assert card["why"] == flagged.outcome.reason and card["why"]


def test_a_clean_repair_has_no_to_check_cards(folder):
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    assert page.cards == []
    assert "Nothing to check" in page.visible


def test_to_check_cards_are_in_show_time_order_and_link_to_their_timeline_markers(folder):
    # D-085: card j links to the empty anchor f<j>; marker m<j> on the timeline is highlighted
    # while card j is hovered or targeted, and card j while marker m<j> is hovered: CSS only.
    add_to_lights(folder, CROSSING)
    add_to_lights(folder, CROSSING.replace('StartTime="21400"', 'StartTime="21300"').replace(
        'ID="3"', 'ID="4"'))
    _, out = repair_and_save(folder)
    html, page = report_of(out)
    assert [c["cue"] for c in page.cards] == ["Chase", "Flicker"]  # 0:21.3 before 0:21.4
    style = re.search(r"<style>(.*?)</style>", html, re.DOTALL).group(1)
    for j in (1, 2):
        assert page.hrefs[f"c{j}"] == f"#f{j}" and f"f{j}" in page.ids
        assert re.search(rf"#c{j}:hover[^{{]*\)\s*#m{j}\b", style), j
        assert re.search(rf"#m{j}:hover[^{{]*\)\s*#c{j}\b", style), j
    assert "c3" not in page.ids


def test_a_flagged_cue_on_repeated_music_says_where_else_it_plays(folder, old_music):
    # Old 20-40 s plays twice: old 20.03 s is new 20.03 s (clean) and new 40.03 s, 30 ms after the
    # edit at new 40 s, so the Cue at Show 22.03 s is Flagged with an extra place at Show 42.03 s.
    write_wav(new_mix(folder), np.concatenate([old_music[:40 * RATE], old_music[20 * RATE:]]))
    add_to_lights(folder, CROSSING.replace('StartTime="21400"', 'StartTime="22030"'))
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    card = next(c for c in page.cards if c["time"] == "0:22")
    assert card["also"] == "Also at 0:42."


# ---- To program ------------------------------------------------------------------------------

def test_to_program_lists_each_gap_in_show_time_with_its_length(folder, old_music):
    insert_new_music(folder, old_music)
    result, out = repair_and_save(folder)
    assert result.new_mix_start_ms == 2000.0
    _, page = report_of(out)
    assert len(page.gaps) == len(result.gaps) >= 1  # the engine may split the new music in two
    first, last = page.gaps[0], page.gaps[-1]
    # New Mix 20-28 s is Show 22-30 s: the Audio Cue starts at 2 s (D-079).
    assert abs(whole_seconds(first["from"]) - 22) <= 1 and abs(whole_seconds(last["to"]) - 30) <= 1
    for gap, engine in zip(page.gaps, result.gaps):
        assert gap["length"] == f"{round(engine.new.duration_ms / 1000)} s"


def test_no_gaps_says_there_is_no_new_music_to_program(folder):
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    assert page.gaps == []
    assert "No new music" in page.visible


# ---- the record, folded away -----------------------------------------------------------------

def test_music_map_every_cue_and_cut_cues_are_folded_away_with_their_counts(folder):
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    assert page.sections == {"Music Map 2": ["music-map"], "Every Cue 4": ["cues"],
                             "Cut Cues 1": ["cut"]}
    assert page.open_details == 0
    assert len(body_rows(page, "cues")) == len(result.cues)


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


def test_report_shows_which_old_music_went_where_at_what_speed(folder):
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    header, *rows = page.tables["music-map"]
    assert header == ["#", "Old music", "New music", "Speed", "Match"]
    sections = [(r[0], span(r[1]), span(r[2]), r[3], r[4]) for r in rows]
    assert len(sections) == 2
    (n1, old1, new1, speed1, match1), (n2, old2, new2, speed2, match2) = sections
    assert (n1, n2) == ("1", "2")
    assert abs(old1[0]) <= 0.05 and abs(old1[1] - 20) <= 0.05 and abs(new1[1] - 20) <= 0.05
    assert abs(old2[0] - 30) <= 0.05 and abs(new2[0] - 20) <= 0.05 and abs(new2[1] - 50) <= 0.05
    assert speed1 == speed2 == "Same speed"
    assert match1 == match2 == "Sure"


@pytest.mark.parametrize("ratio, wording", [(1.05, "5.0% faster"), (0.95, "5.0% slower")])
def test_report_words_a_speed_change_as_percent_faster_or_slower(folder, old_music, ratio, wording):
    # Old Mix 30-60 s now plays at ``ratio`` times its old speed (pitch not kept).
    write_wav(new_mix(folder), np.concatenate(
        [old_music[:30 * RATE], speed_up(old_music[30 * RATE:], ratio, keep_pitch=False)]))
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    speeds = [r[3] for r in body_rows(page, "music-map")]
    assert speeds[0] == "Same speed"
    assert wording in speeds


def test_report_notes_every_place_repeated_music_now_plays(folder, old_music):
    # Old Mix 38-44 s plays twice: New Mix 38-44 s and again at 44-50 s (D-036).
    write_wav(new_mix(folder), np.concatenate([old_music[:44 * RATE], old_music[38 * RATE:]]))
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    repeated = next(r for r in body_rows(page, "cues") if r[3] == "0:42.000")
    first, also = repeated[4].split(", also at ")
    assert abs(seconds(first) - 42) <= 0.05 and abs(seconds(also) - 48) <= 0.05


# ---- warnings --------------------------------------------------------------------------------

def test_report_carries_the_low_match_warning(folder):
    write_wav(new_mix(folder), music(50.0, RATE, seed=99))  # a different song
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    (low,) = [w for w in result.warnings if w.kind is repair.WarningKind.LOW_MATCH]
    assert page.warnings == [low.message]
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
    (overlap,) = page.warnings
    assert "overlap" in overlap and '"Flicker"' in overlap and '"Chase"' in overlap


def test_every_warning_appears_in_the_notice_including_those_only_save_knows(folder):
    write_wav(new_mix(folder), music(50.0, RATE, seed=99))  # low match
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    saved = repair.save(result, folder / "show" / "Show - repaired.qxw")  # not beside the New Mix
    _, page = read_report(saved.report_path)
    expected = [w.message for w in (*result.warnings, *saved.warnings)]
    assert len(expected) >= 2
    assert page.warnings == expected


def test_no_warnings_means_no_notice(folder):
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    assert "warnings" not in page.ids and page.warnings == []


# ---- plain language --------------------------------------------------------------------------

TECHNICAL = re.compile(r"None|Outcome\.|Traceback|Error|Span\(|Segment|ratio|confidence|\bms\b|"
                       r"cue_id|\d\.\d{4,}")


def test_report_is_in_plain_language(folder):
    write_wav(new_mix(folder), music(50.0, RATE, seed=99))  # a different song: Flagged and Cut
    result, out = repair_and_save(folder)
    _, page = report_of(out)
    assert "Song & Co (v2).wav" in page.visible  # names shown as written, not as markup
    assert "Show.qxw" in page.visible
    assert TECHNICAL.search(page.visible) is None, TECHNICAL.search(page.visible)
    for row in body_rows(page, "cues"):
        if row[2] != "Moved":
            assert row[5], row  # every Cut or Flagged Cue says why
    for table in ("cues", "cut", "music-map"):  # the folded tables keep millisecond times
        for row in body_rows(page, table):
            for cell in row:
                assert re.search(r"\b\d+:\d\d\b(?!\.\d{3})", cell) is None, cell
