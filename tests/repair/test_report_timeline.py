"""Repair seam, the Report's timeline picture (D-069, D-071, D-079, D-080, D-085, D-086).

Inline SVG at the top of the Report: the Old Mix strip above the New Mix strip, one numbered band
per Music Map segment, greyed old music that is not in the New Mix, hatched Gaps, a marker per
Flagged Cue, and segment selection by tape number. Checked on content (D-076): the picture's
elements, their hover titles and their links, never pixel positions.

Same fixtures as test_report.py: the Audio Cue starts at Show 2 s, so every time on the picture
reads 2 s later than the music file's own time (D-079). Old Mix 20-30 s is cut out of the New Mix.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from html.parser import HTMLParser

import numpy as np
import pytest
from synth import speed_up

from test_report import (  # noqa: F401  (fixtures)
    CROSSING, MAIN_SHOW, RATE, _Page, add_to_lights, body_rows, folder, insert_new_music, new_mix,
    old_music, repair_and_save, report_of, show_path, whole_seconds, write_wav)

from audiosequencer import repair

MSS = r"\d+:\d\d"


@dataclass
class Element:
    tag: str
    classes: set[str]
    attrs: dict[str, str]
    title: str = ""                 # its SVG <title>: the hover detail
    text: str = ""                  # its own text, for <text> elements
    parts: list["Element"] = field(default_factory=list)  # elements inside it


class _Picture(HTMLParser):
    """Every element inside the Report's timeline ``<figure class="map">``, in document order."""

    def __init__(self) -> None:
        super().__init__()
        self.elements: list[Element] = []
        self._open: list[Element] = []
        self._in_figure = 0
        self._title: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or "" for k, v in attrs}
        classes = set(attrs.get("class", "").split())
        if tag == "figure" and "map" in classes:
            self._in_figure += 1
            return
        if not self._in_figure:
            return
        if tag == "title":
            self._title = []
            return
        el = Element(tag, classes, attrs)
        self.elements.append(el)
        for parent in self._open:
            parent.parts.append(el)
        self._open.append(el)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self._in_figure and tag not in ("figure", "title"):
            self._open.pop()

    def handle_endtag(self, tag):
        if not self._in_figure:
            return
        if tag == "figure":
            self._in_figure -= 1
        elif tag == "title" and self._title is not None:
            if self._open:
                self._open[-1].title = " ".join("".join(self._title).split())
            self._title = None
        elif self._open and self._open[-1].tag == tag:
            self._open.pop()

    def handle_data(self, data):
        if self._title is not None:
            self._title.append(data)
        elif self._open:
            for el in self._open:
                el.text += data

    def having(self, cls: str) -> list[Element]:
        return [e for e in self.elements if cls in e.classes]

    def by_id(self, element_id: str) -> Element:
        (el,) = [e for e in self.elements if e.attrs.get("id") == element_id]
        return el


def picture_of(html: str) -> _Picture:
    picture = _Picture()
    picture.feed(html)
    picture.close()
    assert picture.elements, "the Report has no timeline picture"
    return picture


def times(title: str) -> list[int]:
    """The m:ss times in a hover title, as whole seconds, in order."""
    return [whole_seconds(t) for t in re.findall(MSS, title)]


def near(a: float, b: float, tolerance: float = 1) -> bool:
    return abs(a - b) <= tolerance


# ---- strips and bands ------------------------------------------------------------------------

def test_one_band_per_music_map_segment_titled_with_its_old_and_new_show_times(folder):
    result, out = repair_and_save(folder)
    html, _ = report_of(out)
    picture = picture_of(html)
    bands = picture.having("band")
    assert len(bands) == len(result.music_map.segments) == 2
    # Old 0-20 s -> new 0-20 s and old 30-60 s -> new 20-50 s, read 2 s later in Show time.
    (o1, o2, n1, n2), (o3, o4, n3, n4) = (times(b.title)[:4] for b in bands)
    assert near(o1, 2) and near(o2, 22) and near(n1, 2) and near(n2, 22)
    assert near(o3, 32) and near(o4, 62) and near(n3, 22) and near(n4, 52)
    assert bands[0].title.startswith("1:") and bands[1].title.startswith("2:")


def test_both_strips_are_ticked_in_show_time_from_where_the_audio_cue_starts(folder):
    # The Audio Cue starts at Show 0:02, so both strips start at 0:02, not 0:00 (D-079).
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    ticks = [t.text for t in picture_of(html).having("tick")]
    assert ticks.count("0:02") == 2  # the start of each strip
    assert "0:00" not in ticks
    assert "0:10" in ticks and "0:50" in ticks and "1:00" in ticks  # the Old Mix ends at 1:02
    labels = [t.text for t in picture_of(html).having("lab")]
    assert any(label.startswith("Old Mix") for label in labels)
    assert any(label.startswith("New Mix") and "Show time" in label for label in labels)


def test_repeated_music_gives_several_bands_leaving_one_old_span(folder, old_music):
    # Old 20-40 s plays twice: new 0-40 s is old 0-40 s, then new 40-80 s is old 20-60 s again.
    write_wav(new_mix(folder), np.concatenate([old_music[:40 * RATE], old_music[20 * RATE:]]))
    result, out = repair_and_save(folder)
    html, _ = report_of(out)
    bands = [times(b.title)[:4] for b in picture_of(html).having("band")]
    assert len(bands) == len(result.music_map.segments) >= 2
    # Some two bands leave overlapping old music (Show 22-42 s) for different new places.
    assert any(a[0] < b[1] - 5 and b[0] < a[1] - 5 and abs(a[2] - b[2]) > 5
               for n, a in enumerate(bands) for b in bands[n + 1:])


def test_old_music_with_no_band_is_greyed_with_its_show_times(folder):
    # Old 20-30 s is not in the New Mix: Show 22-32 s (D-071, story 34).
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    (removed,) = picture_of(html).having("removed")
    assert removed.title.startswith("Not in the New Mix")
    start, end = times(removed.title)
    assert near(start, 22) and near(end, 32)


def test_old_music_all_found_has_no_greyed_mark(folder, old_music):
    write_wav(new_mix(folder), old_music)
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    assert picture_of(html).having("removed") == []


def test_each_gap_is_hatched_on_the_new_mix_with_its_show_times(folder, old_music):
    # 8 s of new music at New Mix 20 s is Show 22-30 s.
    insert_new_music(folder, old_music)
    result, out = repair_and_save(folder)
    html, _ = report_of(out)
    marks = picture_of(html).having("gap-mark")
    assert len(marks) == len(result.gaps) >= 1
    assert all(m.attrs["fill"] == "url(#hatch)" and m.title.startswith("Gap") for m in marks)
    assert near(times(marks[0].title)[0], 22) and near(times(marks[-1].title)[1], 30)


@pytest.mark.parametrize("ratio, wording", [(1.04, "4% faster"), (0.95, "5% slower")])
def test_a_band_whose_speed_changed_is_labelled(folder, old_music, ratio, wording):
    write_wav(new_mix(folder), np.concatenate(
        [old_music[:30 * RATE], speed_up(old_music[30 * RATE:], ratio, keep_pitch=False)]))
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    picture = picture_of(html)
    assert [t.text for t in picture.having("speed")] == [wording]
    assert sum(wording in b.title for b in picture.having("band")) == 1


def test_same_speed_bands_carry_no_speed_label(folder):
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    assert picture_of(html).having("speed") == []


def test_an_unsure_segment_is_drawn_differently(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    first, second = result.music_map.segments
    unsure = replace(result, music_map=replace(
        result.music_map, segments=(first, replace(second, confidence=0.3))))
    picture = picture_of(repair.render_report(unsure))
    one, two = picture.having("band")
    assert "unsure" not in one.classes and "unsure" in two.classes
    assert "unsure" in two.title
    assert {"unsure"} <= {c for e in picture.having("seg") if "n2" in e.classes for c in e.classes}
    assert any("Unsure" in e.text for e in picture.elements if e.tag == "figcaption")


# ---- Flagged markers -------------------------------------------------------------------------

def test_one_marker_per_flagged_cue_at_its_proposed_show_time_linked_to_its_card(folder):
    # Flicker (proposed Show 21.4 s) and Chase (21.3 s): markers m1, m2 in card order (D-089).
    add_to_lights(folder, CROSSING)
    add_to_lights(folder, CROSSING.replace('StartTime="21400"', 'StartTime="21300"').replace(
        'ID="3"', 'ID="4"'))
    result, out = repair_and_save(folder)
    html, page = report_of(out)
    picture = picture_of(html)
    markers = picture.having("mk")
    assert len(markers) == result.counts.flagged == len(page.cards) == 2
    for j, (marker, card) in enumerate(zip(markers, page.cards), start=1):
        assert marker.attrs["id"] == f"m{j}" and marker.attrs["href"] == f"#f{j}"
        assert {"guide", "tri"} <= {c for part in marker.parts for c in part.classes}
        assert card["cue"] in marker.title and "Flagged" in marker.title
        assert times(marker.title) == [21]  # Show time; New Mix time would read 0:19 (D-079)


def test_a_clean_repair_has_no_flagged_markers(folder):
    _, out = repair_and_save(folder)
    html, _ = report_of(out)
    assert picture_of(html).having("mk") == []


def test_the_to_check_hint_says_how_to_find_a_card_on_the_picture(folder):
    add_to_lights(folder, CROSSING)
    _, out = repair_and_save(folder)
    _, page = report_of(out)
    assert "find it on the picture" in page.visible


# ---- selecting a segment ---------------------------------------------------------------------

def test_tape_numbers_on_both_strips_and_in_the_music_map_select_their_segment(folder):
    # D-086, D-092: number i links to the empty anchor s<i>, pinned to the window, so selecting
    # never scrolls; while it is the target, the panel shows segment i's exact Show times.
    result, out = repair_and_save(folder)
    html, page = report_of(out)
    picture = picture_of(html)
    style = re.search(r"<style>(.*?)</style>", html, re.DOTALL).group(1)
    for i in (1, 2):
        tapes = [t for t in picture.having("tape") if t.tag == "a" and t.text == str(i)]
        assert len(tapes) == 2 and all(t.attrs["href"] == f"#s{i}" for t in tapes)
        assert page.ids.get(f"s{i}") == "i"
        assert re.search(rf"#s{i}:target\)\s*\.ro{i}\b", style)
        (panel,) = picture.having(f"ro{i}")
        clear = [p for p in panel.parts if p.tag == "a"]
        assert [c.attrs["href"] for c in clear] == ["#clear"] and "clear" in page.ids
    # Segment 2 is old 30-60 s, now 20-50 s: Show 0:32-1:02, now 0:22-0:52, to the millisecond.
    panel = " ".join(picture.having("ro2")[0].text.split())
    assert re.search(r"0:3[12]\.\d{3} to 1:0[12]\.\d{3}", panel), panel
    assert re.search(r"0:2[12]\.\d{3} to 0:5[12]\.\d{3}", panel), panel
    assert "Same speed" in panel and "Sure" in panel
    assert re.search(r'<td[^>]*><a href="#s1" class="tape', html)  # the Music Map "#" column
    assert "s3" not in page.ids


def test_the_picture_has_no_scripts_and_no_external_references(folder, old_music):
    add_to_lights(folder, CROSSING)
    insert_new_music(folder, old_music)
    _, out = repair_and_save(folder)
    html, page = report_of(out)
    svg = re.search(r"<svg class=\"tl\".*?</svg>", html, re.DOTALL).group(0)
    assert "<script" not in svg and "<image" not in svg and "<foreignObject" not in svg
    assert re.search(r"\son[a-z]+\s*=", svg) is None
    assert all(link.startswith("#") for link in page.links)
    assert "url(" not in svg.replace("url(#", "")
