"""The HTML Report Save writes beside the repaired show: a to-do list first, a record second (D-068).

Section order (SPEC M5 "Report rendering"): header, timeline picture, headline, warnings notice,
"To check" (one card per Flagged Cue), "To program" (the Gaps), then the Music Map, Every Cue and
Cut Cues folded away in native ``<details>``.

One self-contained file: inline CSS from the design tokens (light, dark by the reader's setting,
and a light print style with the folded sections open), no scripts (D-088), no images, no external
references (D-040). Built from the Repair Result alone, with the standard library.

Times above the fold are Show time in m:ss, as on the QLC+ timeline (D-079); the folded tables keep
millisecond times, each labelled with its time base.

Card and marker link (D-085), CSS only: "To check" card ``j`` (1-based, in card order) is
``<a class="card" id="c{j}" href="#f{j}">``; ``#f{j}`` is an empty anchor pinned to the window, so
following it never scrolls. The timeline picture (#29) draws Flagged marker ``j`` as an element
``id="m{j}"`` (its parts ``.guide`` and ``.tri``) linking to ``#f{j}``; ``flagged_cues`` gives the
order. While card ``j`` is hovered, focused or targeted, marker ``j`` is highlighted, and the other
way round.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import datetime
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING

from audiosequencer import tokens
from audiosequencer.engine import Outcome

if TYPE_CHECKING:
    from audiosequencer.repair.service import RepairedCue, RepairResult, RepairWarning

LOW_CONFIDENCE = 0.6
"""A Music Map section below this confidence is an uncertain match (D-052)."""

_OUTCOME_WORDS = {Outcome.MOVED: "Moved", Outcome.CUT: "Cut", Outcome.FLAGGED: "Flagged"}
_DOT = ' <span aria-hidden="true">·</span> '
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def report_name(show_stem: str) -> str:
    """``<name> - report.html`` for a repaired show saved as ``<name>.qxw``."""
    return f"{show_stem} - report.html"


def flagged_cues(result: RepairResult) -> list[RepairedCue]:
    """The Flagged Cues in "To check" order: by proposed Show time, so they can be worked through
    along the QLC+ timeline. Card ``j`` and timeline marker ``j`` are the ``j``-th of these."""
    flagged = [c for c in result.cues if c.outcome.outcome is Outcome.FLAGGED]
    return sorted(flagged, key=lambda c: (c.outcome.start_ms or 0.0, c.start_ms))


def render_report(result: RepairResult, save_warnings: Sequence[RepairWarning] = (), *,
                  saved_as: str = "", repaired_at: datetime | None = None) -> str:
    """``save_warnings`` are the warnings only Save can know, such as where the show was saved.
    ``saved_as`` is the repaired copy's file name and ``repaired_at`` the time of the Repair, for
    the header (D-082)."""
    warnings = (*result.warnings, *save_warnings)
    flagged = flagged_cues(result)
    cut = [c for c in result.cues if c.outcome.outcome is Outcome.CUT]
    body = "\n".join(part for part in (
        _anchors(len(flagged)),
        "<main>",
        _header(result, saved_as, repaired_at),
        _timeline(result, flagged),
        f'<p class="headline" id="headline">{_headline(result, len(flagged))}</p>',
        _facts(result),
        _notice(warnings),
        _to_check(flagged),
        _to_program(result),
        _music_map(result),
        _every_cue(result),
        _cut_cues(cut),
        "</main>",
    ) if part)
    title = f'Repair report: "{result.show_name}"'
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{escape(title)}</title>\n"
            f"<style>{_css(len(flagged), len(result.music_map.segments))}</style>\n</head>\n"
            f"<body>\n{body}\n</body>\n</html>\n")


# ---- placeholders filled by later tickets -----------------------------------------------------

APP_ICON = Path(__file__).resolve().parent.parent / "app-icon.svg"
"""The app icon's source drawing, also the window icon and the builds' .icns and .ico (#31)."""


@lru_cache(maxsize=1)
def _icon() -> str:
    """The app icon in the header (D-072), inline SVG at 36 px. The namespace attribute is
    dropped: HTML does not need it, and the Report then names no outside address at all."""
    svg = APP_ICON.read_text(encoding="utf-8").strip()
    return (svg.replace(' xmlns="http://www.w3.org/2000/svg"', "", 1)
            .replace('width="64" height="64"', 'width="36" height="36"', 1))


def _timeline(result: RepairResult, flagged: Sequence[RepairedCue]) -> str:
    """The timeline picture (D-069, D-071), inline SVG in ``<figure class="map">``, drawn by
    ``_picture`` below. Its Flagged markers follow the module docstring's contract."""
    return _picture(result, flagged)


# ---- above the fold ---------------------------------------------------------------------------

def _anchors(flagged: int) -> str:
    """Empty link targets pinned to the window: following one highlights without scrolling."""
    if not flagged:
        return ""
    targets = "".join(f'<i id="f{j}"></i>' for j in range(1, flagged + 1))
    return f'<div class="anchors" aria-hidden="true">{targets}</div>'


def _header(result: RepairResult, saved_as: str, repaired_at: datetime | None) -> str:
    about = [escape(saved_as)] if saved_as else []
    about.append(f"from {escape(result.show_path.name)}")
    if repaired_at is not None:
        about.append(f"repaired {_when(repaired_at)}")
    return (f"<header>{_icon()}<div><h1>{escape(result.show_name)}</h1>"
            f"<p>{_DOT.join(about)}</p></div></header>")


def _when(at: datetime) -> str:
    return f"{at.day} {_MONTHS[at.month - 1]} {at.year}, {at:%H:%M}"


def _headline(result: RepairResult, flagged: int) -> str:
    """One plain sentence per outcome; a zero count is left out (Cut) or said plainly."""
    counts = result.counts
    total = len(result.cues)
    if not total:
        parts = ["This Show has no Cues."]
    else:
        parts = [f"<b>{counts.moved} of {_count(total, 'Cue')} moved cleanly.</b>"]
    if counts.cut == 1:
        parts.append("1 was Cut because its music is gone.")
    elif counts.cut:
        parts.append(f"{counts.cut} were Cut because their music is gone.")
    if flagged:
        parts.append(f'Check <b class="flagged">{_count(flagged, "Flagged Cue")}</b> '
                     "on the Flagged Track in QLC+.")
    else:
        parts.append("Nothing to check.")
    gaps = result.gaps
    if gaps:
        length = _total_length(sum(g.new.duration_ms for g in gaps))
        parts.append(f"1 stretch of new music ({length}) has no Cues yet." if len(gaps) == 1 else
                     f"{len(gaps)} stretches of new music ({length}) have no Cues yet.")
    else:
        parts.append("No new music to program.")
    return " ".join(parts)


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _total_length(ms: float) -> str:
    """Whole minutes, or whole seconds under a minute (SPEC "Headline wording rules")."""
    secs = _half_up(ms / 1000)
    if secs < 60:
        return f"{max(1, secs)} s"
    return f"about {_half_up(ms / 60_000)} min"


def _facts(result: RepairResult) -> str:
    facts = [
        f"{result.coverage_percent:.0f}% of the old music was found in the New Mix",
        f"New Mix {escape(result.new_mix_path.name)}, {mss(result.new_mix_length_ms)}&nbsp;long",
        "Times are Show times, as on the QLC+ timeline",
    ]
    return '<p class="facts">' + _DOT.join(facts) + "</p>"


_WARN_ICON = ('<svg class="icon" width="16" height="16" viewBox="0 0 16 16" fill="none" '
              'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
              'stroke-linejoin="round" aria-hidden="true"><path d="M8 2.2 14.3 13.5H1.7z"/>'
              '<path d="M8 6.6v3M8 11.6v.1"/></svg>')


def _notice(warnings: Sequence[RepairWarning]) -> str:
    if not warnings:
        return ""
    items = "".join(f"<p>{_WARN_ICON}<span>{escape(w.message)}</span></p>" for w in warnings)
    label = "Warning" if len(warnings) == 1 else f"{len(warnings)} warnings"
    return f'<div class="notice" id="warnings" role="note" aria-label="{label}">{items}</div>'


def _to_check(flagged: Sequence[RepairedCue]) -> str:
    head = f'<h2>To check <span class="count flagged">{len(flagged)}</span></h2>'
    if not flagged:
        return (f'<section id="to-check">{head}<p class="empty">Nothing to check: every Cue that '
                "was kept moved cleanly.</p></section>")
    cards = "".join(_card(j, cue) for j, cue in enumerate(flagged, start=1))
    hint = ("Each is a Cue on the muted Flagged Track at its proposed time: keep, move or delete "
            "it, then unmute the&nbsp;track. Hover or click a card to find it on the picture.")
    return (f'<section id="to-check">{head}<p class="hint">{hint}</p>'
            f'<div class="cards">{cards}</div></section>')


def _card(j: int, cue: RepairedCue) -> str:
    o = cue.outcome
    also = ""
    if o.extra_occurrences:
        places = _and([mss(e.start_ms) for e in o.extra_occurrences])
        also = f'<span class="also">Also at {places}.</span>'
    time = "" if o.start_ms is None else mss(o.start_ms)
    return (f'<a class="card" id="c{j}" href="#f{j}">'
            f'<span class="name"><b class="cue">{escape(cue.function_name)}</b> '
            f'<span class="track">{escape(cue.track_name)}</span></span>'
            f'<span class="time">{time}</span>'
            f'<span class="why">{escape(o.reason)}</span>{also}</a>')


def _and(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _to_program(result: RepairResult) -> str:
    gaps = result.gaps
    head = f'<h2>To program <span class="count">{len(gaps)}</span></h2>'
    if not gaps:
        return (f'<section id="to-program">{head}<p class="empty">No new music: every part of the '
                "New Mix came from the old music.</p></section>")
    start = result.new_mix_start_ms
    items = "".join(
        f'<li class="gap"><span class="from">{mss(g.new.start_ms + start)}</span>'
        f'<span class="sep">to</span><span class="to">{mss(g.new.end_ms + start)}</span>'
        f'<span class="length">{_length(g.new.duration_ms)}</span></li>' for g in gaps)
    return f'<section id="to-program">{head}<ul class="gaps">{items}</ul></section>'


def _length(ms: float) -> str:
    secs = max(1, _half_up(ms / 1000))
    if secs < 60:
        return f"{secs} s"
    minutes, rest = divmod(secs, 60)
    return f"{minutes} min {rest} s" if rest else f"{minutes} min"


# ---- the record, folded away ------------------------------------------------------------------

def _folded(title: str, count: int, basis: str, content: str) -> str:
    return (f'<details><summary>{title} <span class="count">{count}</span></summary>'
            f'<p class="basis">{basis}</p>{content}</details>')


def _music_map(result: RepairResult) -> str:
    segments = result.music_map.segments
    content = _table(
        "music-map", ("#", "Old music", "New music", "Speed", "Match"),
        ((_tape(i), _span(s.old.start_ms, s.old.end_ms), _span(s.new.start_ms, s.new.end_ms),
          escape(_speed(s.speed_ratio)), "Sure" if s.confidence >= LOW_CONFIDENCE else "Unsure")
         for i, s in enumerate(segments, start=1)),
        numeric=(1, 2), nowrap=(3, 4)) if segments else "<p>None of the old music was found in the New Mix.</p>"
    return _folded("Music Map", len(segments),
                   "Where the old music went. Times here are from the start of each music file, "
                   "to the thousandth of a second.", content)


def _tape(n: int, *, link: bool = True) -> str:
    """A segment's number on its tape colour (D-080), cycled through the tape palette; as a link,
    it selects the segment on the timeline picture (D-086, D-092)."""
    cls = f'class="tape t{(n - 1) % len(tokens.LIGHT.tape) + 1}"'
    if link:
        return f'<a href="#s{n}" {cls} aria-label="Show the times of section {n}">{n}</a>'
    return f"<span {cls}>{n}</span>"


def _every_cue(result: RepairResult) -> str:
    content = _table("cues", ("Cue", "Track", "Outcome", "Old time", "New time", "Why"),
                     (_cue_row(c) for c in result.cues), numeric=(3, 4), muted=(5,),
                     nowrap=(1, 2))
    return _folded("Every Cue", len(result.cues),
                   "Times here are Show times, as on the QLC+ timeline, to the thousandth of a "
                   "second.", content)


def _cut_cues(cut: Sequence[RepairedCue]) -> str:
    content = _table("cut", ("Cue", "Track", "Original time"),
                     ((escape(c.function_name), escape(c.track_name), clock(c.start_ms))
                      for c in cut), numeric=(2,), nowrap=(1,)) if cut else "<p>No Cues were cut.</p>"
    return _folded("Cut Cues", len(cut),
                   "Their music is not in the New Mix, so they are not on the repaired timeline. "
                   "Times are their original Show times.", content)


def _cue_row(cue: RepairedCue) -> tuple[str, ...]:
    o = cue.outcome
    new = "" if o.start_ms is None else ", also at ".join(
        clock(t) for t in (o.start_ms, *(e.start_ms for e in o.extra_occurrences)))
    word = _OUTCOME_WORDS[o.outcome]
    return (escape(cue.function_name), escape(cue.track_name),
            f'<span class="outcome {word.lower()}">{word}</span>', clock(cue.start_ms), new,
            escape(o.reason))


def _span(start_ms: float, end_ms: float) -> str:
    return f"{clock(start_ms)} to {clock(end_ms)}"


def _speed(ratio: float) -> str:
    """``ratio`` is old length over new length: above 1 the music now plays faster."""
    percent = abs(ratio - 1) * 100
    if round(percent, 1) == 0:
        return "Same speed"
    return f"{percent:.1f}% {'faster' if ratio > 1 else 'slower'}"


def _table(table_id: str, header: Sequence[str], rows: Iterable[Sequence[str]], *,
           numeric: Sequence[int] = (), muted: Sequence[int] = (),
           nowrap: Sequence[int] = ()) -> str:
    """``rows`` hold HTML, already escaped; ``numeric`` columns are right-aligned times,
    ``muted`` ones secondary prose, ``nowrap`` ones short labels kept on one line."""
    def cls(i: int) -> str:
        names = ((["num"] if i in numeric else []) + (["muted"] if i in muted else [])
                 + (["nowrap"] if i in nowrap else []))
        return f' class="{" ".join(names)}"' if names else ""
    head = "".join(f"<th{cls(i)}>{escape(h)}</th>" for i, h in enumerate(header))
    body = "\n".join("<tr>" + "".join(f"<td{cls(i)}>{cell}</td>" for i, cell in enumerate(row))
                     + "</tr>" for row in rows)
    return (f'<div class="scroll"><table id="{table_id}">\n<thead><tr>{head}</tr></thead>\n'
            f"<tbody>\n{body}\n</tbody>\n</table></div>")


# ---- times ------------------------------------------------------------------------------------

def _half_up(x: float) -> int:
    return int(x + 0.5) if x >= 0 else 0


def mss(ms: float) -> str:
    """Time as m:ss, to the nearest second, for the sections above the fold."""
    minutes, secs = divmod(_half_up(ms / 1000), 60)
    return f"{minutes}:{secs:02d}"


def clock(ms: float) -> str:
    """Time as m:ss.mmm, the way a designer reads a timeline, for the folded tables."""
    minutes, rest = divmod(max(0, round(ms)), 60_000)
    return f"{minutes}:{rest // 1000:02d}.{rest % 1000:03d}"


# ---- style ------------------------------------------------------------------------------------

def _vars(p: tokens.Palette) -> str:
    """The palette as CSS custom properties: ``--flagged-mark``, ``--t1`` … ``--t6``."""
    out = [f"--{f.name.replace('_', '-')}: {getattr(p, f.name)};" for f in fields(p)
           if f.name != "tape"]
    out += [f"--t{i}: {c};" for i, c in enumerate(p.tape, start=1)]
    return " ".join(out)


_FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif'


def _css(flagged: int, segments: int = 0) -> str:
    s = tokens.SPACING_PX
    t = tokens.TYPE_PX
    r = tokens.RADIUS_PX
    tape = "".join(f".t{i} {{ --c: var(--t{i}); }}" for i in range(1, len(tokens.LIGHT.tape) + 1))
    return f"""
:root {{ {_vars(tokens.LIGHT)} --band-opacity: {tokens.BAND_OPACITY}; color-scheme: light; }}
@media (prefers-color-scheme: dark) {{ :root {{ {_vars(tokens.DARK)} color-scheme: dark; }} }}
* {{ box-sizing: border-box; margin: 0; }}
html {{ background: var(--floor); color: var(--text); font: {t["body"]}px/1.5 {_FONT};
  -webkit-font-smoothing: antialiased; font-variant-numeric: tabular-nums;
  -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }}
::selection {{ background: var(--accent); color: var(--on-accent); }}
main {{ max-width: 968px; margin: 0 auto; padding: {s[6] - 12}px {s[4]}px {s[6] + 16}px; }}
.anchors, .anchors i {{ position: fixed; top: 0; left: 0; width: 0; height: 0; overflow: hidden; }}
header {{ display: flex; gap: {s[3]}px; align-items: center; margin-bottom: {s[5]}px; }}
header svg {{ flex: none; border-radius: 8px; }}
h1 {{ font-size: {t["show"] - 2}px; font-weight: 700; letter-spacing: -.02em; line-height: 1.15;
  overflow-wrap: anywhere; }}
header p {{ color: var(--muted); font-size: {t["small"] + .5}px; margin-top: 3px;
  overflow-wrap: anywhere; }}
.map {{ margin: 0 0 {s[1]}px; }}
.headline {{ font-size: {t["lead"]}px; line-height: 1.55; max-width: 66ch; margin: {s[4]}px 0 {s[1]}px;
  text-wrap: pretty; }}
.headline b {{ font-weight: 650; }} .headline .flagged {{ color: var(--flagged); }}
.facts {{ font-size: {t["small"]}px; color: var(--muted); max-width: 90ch; overflow-wrap: anywhere; }}
.facts span {{ margin: 0 {s[0]}px; }}
.notice {{ margin-top: {s[4]}px; background: var(--warning-bg); border-radius: {r}px;
  padding: {s[0]}px {s[3] + 2}px; }}
.notice p {{ display: flex; gap: {s[2] - 2}px; padding: 9px 0; max-width: 80ch; }}
.notice p + p {{ border-top: 1px solid color-mix(in srgb, var(--warning) 25%, transparent); }}
.notice .icon {{ flex: none; color: var(--warning); margin-top: 2px; }}
section {{ margin-top: {s[5] + 8}px; }}
h2 {{ font-size: {t["lead"] - 1}px; font-weight: 700; display: flex; align-items: baseline;
  gap: {s[1]}px; }}
.count {{ font-size: {t["body"]}px; font-weight: 650; color: var(--muted); }}
.count.flagged {{ color: var(--flagged); }}
.hint, .empty {{ color: var(--muted); font-size: {t["small"]}px; margin: 2px 0 {s[2]}px; max-width: 80ch; }}
.empty {{ font-size: {t["body"]}px; color: var(--text); margin-top: {s[1]}px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(min(290px, 100%), 1fr));
  gap: {s[1]}px; }}
.card {{ display: grid; align-content: start; grid-template-columns: 1fr auto; gap: 2px {s[2]}px;
  padding: 11px {s[3] - 2}px {s[2]}px; background: var(--surface); border: 1px solid var(--line);
  border-radius: {r}px; color: inherit; text-decoration: none;
  transition: border-color .15s, background-color .15s; }}
.card:hover, .card:focus-visible {{ border-color: var(--flagged-mark); background: var(--flagged-tint);
  outline: none; }}
.card .name {{ min-width: 0; overflow-wrap: anywhere; }}
.card .cue {{ font-size: {t["card"]}px; font-weight: 650; }}
.card .track {{ color: var(--muted); font-size: {t["small"]}px; margin-left: {s[0]}px; }}
.card .time {{ font-size: {t["card"]}px; font-weight: 700; color: var(--flagged); text-align: right; }}
.card .why, .card .also {{ grid-column: 1 / -1; font-size: {t["small"] + .5}px; color: var(--muted);
  line-height: 1.45; text-wrap: pretty; }}
.card .also {{ color: var(--text); }}
.gaps {{ list-style: none; padding: 0; margin-top: {s[1]}px; max-width: 420px;
  border-top: 1px solid var(--line); }}
.gap {{ display: grid; grid-template-columns: 3.4em 2.2em 3.4em 1fr; align-items: baseline;
  padding: 7px 0; border-bottom: 1px solid var(--line); }}
.gap .from, .gap .to {{ text-align: right; font-weight: 600; font-size: {t["card"]}px; }}
.gap .sep {{ text-align: center; color: var(--muted); }}
.gap .length {{ text-align: right; color: var(--muted); }}
details {{ margin-top: {s[2]}px; border-top: 1px solid var(--line); }}
section + details {{ margin-top: {s[6] - 4}px; }}
summary {{ list-style: none; cursor: pointer; display: flex; align-items: baseline; gap: {s[1]}px;
  padding: {s[2]}px 0; font-size: {t["lead"] - 1}px; font-weight: 700; }}
summary::-webkit-details-marker {{ display: none; }}
summary::before {{ content: ""; width: 7px; height: 7px; border: solid var(--muted);
  border-width: 0 1.6px 1.6px 0; transform: rotate(-45deg); margin-right: {s[0]}px;
  align-self: center; transition: transform .15s; }}
details[open] > summary::before {{ transform: rotate(45deg); }}
summary:hover::before {{ border-color: var(--text); }}
summary:focus-visible {{ outline: 2px solid var(--accent-line); outline-offset: 2px; }}
.basis {{ color: var(--muted); font-size: {t["small"]}px; margin-bottom: {s[1]}px; max-width: 80ch; }}
details > p:not(.basis) {{ margin-bottom: {s[3]}px; }}
.scroll {{ overflow-x: auto; margin-bottom: {s[3]}px; }}
table {{ border-collapse: collapse; width: 100%; font-size: {t["small"] + .5}px; }}
th {{ text-align: left; font-weight: 650; color: var(--muted); font-size: {t["caption"] + .5}px;
  padding: 6px {s[2] - 2}px 6px 0; border-bottom: 1px solid var(--line); white-space: nowrap; }}
td {{ padding: 5px {s[2] - 2}px 5px 0; vertical-align: top;
  border-bottom: 1px solid color-mix(in srgb, var(--line) 60%, transparent); }}
.num, .nowrap {{ white-space: nowrap; }} .num {{ text-align: right; }}
td.muted {{ color: var(--muted); min-width: 22ch; }}
#cues td:first-child, #cut td:first-child {{ min-width: 16ch; }}
#music-map {{ width: auto; }} #music-map th, #music-map td {{ padding-right: {s[5]}px; }}
.outcome {{ font-weight: 650; }} .outcome.moved {{ color: var(--moved); }}
.outcome.cut {{ color: var(--cut); }} .outcome.flagged {{ color: var(--flagged); }}
{tape}
.tape {{ display: inline-block; min-width: 20px; text-align: center; background: var(--c);
  color: var(--on-tape); font-weight: 800; font-size: {t["caption"]}px; padding: 0 3px; }}
{_link_css(flagged)}
{_picture_css(segments)}
@media print {{
  :root {{ {_vars(tokens.LIGHT)} color-scheme: light; }}
  html {{ background: #fff; }} main {{ padding: 0; max-width: none; }}
  details::details-content {{ content-visibility: visible; display: contents; }}
  details:not([open]) > :not(summary) {{ display: block !important; }}
  summary::before, .hint, .k-tip, .ro {{ display: none !important; }} .map {{ break-inside: avoid; }}
  .card, tr {{ break-inside: avoid; }} .scroll {{ overflow: visible; }}
}}
"""


def _link_css(flagged: int) -> str:
    """D-085: card ``j`` and timeline marker ``j`` light each other up, CSS only (``:has()``).
    Browsers without ``:has()`` lose only the highlight."""
    rules = []
    for j in range(1, flagged + 1):
        rules.append(
            f"body:has(#c{j}:hover, #c{j}:focus-visible, #f{j}:target) #m{j} .guide "
            "{ opacity: 1; }\n"
            f"body:has(#c{j}:hover, #c{j}:focus-visible, #f{j}:target) #m{j} .tri "
            "{ transform-box: fill-box; transform-origin: 50% 0; transform: scale(1.35); "
            "opacity: 1; }\n"
            f"body:has(#m{j}:hover, #m{j}:focus-visible, #f{j}:target) #c{j} "
            "{ border-color: var(--flagged-mark); background: var(--flagged-tint); }")
    return "\n".join(rules)


# ---- the timeline picture ---------------------------------------------------------------------
#
# Two strips, Old Mix above and New Mix below, each scaled to its own length and both in Show time
# (D-079): the Old Mix and the New Mix both start where the first Audio Cue starts. Colours come
# from CSS classes, so the picture follows light, dark and print with the rest of the page.
#
# Selection (D-086): tape number i (on either strip, or in the Music Map table) links to the empty
# anchor ``#s{i}`` pinned to the window, so it never scrolls; while ``#s{i}`` is the target, band i
# is highlighted, the others dim, its times are marked on both axes (``.sel{i}``) and the panel
# ``.ro{i}`` under the picture shows its exact times. "Clear" links to the empty anchor ``#clear``.

_W = 920                    # the picture's own width; it scales with the page
_PAD = 2                    # room for the outermost tape marks' edges
_STRIP = 18                 # strip height
_TAPE_W, _TAPE_H = 17, 12   # a tape mark
_LANE = _TAPE_H + 3         # one row of tape marks; a second row only where marks would touch
_TAPE_GAP = 10              # space between the tape marks and their strip (D-084)
_BAND = 112                 # height the bands cross
_MIN_REMOVED_MS = 250.0     # shorter stretches of old music with no band are not worth a title
_TICK_STEPS_S = (5, 10, 15, 30, 60, 120, 300, 600, 1200)


@dataclass(frozen=True)
class _Layout:
    flagged: bool

    tick_old = 27
    tape_old = tick_old + 8
    old = tape_old + 2 * _LANE + _TAPE_GAP - 3
    new = old + _STRIP + _BAND
    tape_new = new + _STRIP + _TAPE_GAP

    @property
    def flag(self) -> float:
        return self.tape_new + 2 * _LANE + 2

    @property
    def tick_new(self) -> float:
        return (self.flag + 27) if self.flagged else (self.tape_new + 2 * _LANE + 14)

    @property
    def label_new(self) -> float:
        return self.tick_new + 16

    @property
    def height(self) -> float:
        return self.label_new + 5


def _picture(result: RepairResult, flagged: Sequence[RepairedCue]) -> str:
    segments = result.music_map.segments
    start = result.new_mix_start_ms
    old_len = max(result.old_mix_length_ms, 1.0)
    new_len = max(result.new_mix_length_ms, 1.0)
    lay = _Layout(bool(flagged))
    span = _W - 2 * _PAD

    def ox(ms: float) -> float:  # Old Mix time (from its start) to x
        return _PAD + span * min(max(ms, 0.0), old_len) / old_len

    def nx(ms: float) -> float:  # New Mix time (from its start) to x
        return _PAD + span * min(max(ms, 0.0), new_len) / new_len

    out = [f'<svg class="tl" viewBox="0 0 {_W} {lay.height:g}" aria-label="Where the old music '
           'went: Old Mix above, New Mix below, one numbered band per matched section.">',
           '<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
           'patternTransform="rotate(45)"><rect width="6" height="6" class="f-strip"/>'
           '<line x1="0" y1="0" x2="0" y2="6" class="s-hatch" stroke-width="2.2"/></pattern></defs>',
           f'<text x="{_PAD}" y="11" class="lab">Old Mix · original Show time</text>',
           f'<text x="{_PAD}" y="{lay.label_new:g}" class="lab">New Mix · Show time</text>']
    step = _tick_step(max(old_len, new_len))
    out += _ticks(start, old_len, step, ox, lay.tick_old)
    out += _ticks(start, new_len, step, nx, lay.tick_new)

    # Old strip: grey wherever no band leaves it; New strip: plain, with the Gaps hatched.
    out.append(f'<rect x="{_PAD}" y="{lay.old}" width="{span}" height="{_STRIP}" class="f-removed"/>')
    for a, b in _uncovered([(s.old.start_ms, s.old.end_ms) for s in segments], old_len):
        out.append(f'<rect x="{ox(a):.1f}" y="{lay.old}" width="{max(1.0, ox(b) - ox(a)):.1f}" '
                   f'height="{_STRIP}" class="removed"><title>Not in the New Mix: '
                   f'{mss(a + start)} to {mss(b + start)}</title></rect>')
    out.append(f'<rect x="{_PAD}" y="{lay.new}" width="{span}" height="{_STRIP}" class="f-strip"/>')
    for g in result.gaps:
        a, b = g.new.start_ms, g.new.end_ms
        out.append(f'<rect x="{nx(a):.1f}" y="{lay.new}" width="{max(1.0, nx(b) - nx(a)):.1f}" '
                   f'height="{_STRIP}" class="gap-mark" fill="url(#hatch)"><title>Gap: '
                   f'{mss(a + start)} to {mss(b + start)}, no Cues yet</title></rect>')

    bands, strips, labels, placed = [], [], [], []
    for i, s in enumerate(segments, start=1):
        k = (i - 1) % len(tokens.LIGHT.tape) + 1
        unsure = " unsure" if s.confidence < LOW_CONFIDENCE else ""
        speed = _speed_short(s.speed_ratio)
        tip = (f"{i}: old {mss(s.old.start_ms + start)} to {mss(s.old.end_ms + start)}, now "
               f"{mss(s.new.start_ms + start)} to {mss(s.new.end_ms + start)}"
               + (f", {speed}" if speed else "") + (", unsure match" if unsure else ""))
        a, b, c, d = ox(s.old.start_ms), ox(s.old.end_ms), nx(s.new.start_ms), nx(s.new.end_ms)
        bands.append(f'<path d="M{a:.1f},{lay.old + _STRIP} L{b:.1f},{lay.old + _STRIP} '
                     f'L{d:.1f},{lay.new} L{c:.1f},{lay.new} Z" class="band t{k} n{i}{unsure}">'
                     f"<title>{tip}</title></path>")
        for p, q, y in ((a, b, lay.old), (c, d, lay.new)):
            strips.append(f'<rect x="{p:.1f}" y="{y}" width="{max(1.5, q - p):.1f}" '
                          f'height="{_STRIP}" class="seg t{k} n{i}{unsure}"><title>{tip}</title></rect>')
        if speed:
            labels.append(_speed_label(speed, (a + b) / 2, (c + d) / 2, lay, placed))
    out += bands + strips + labels

    for which, xs in (("old", [ox((s.old.start_ms + s.old.end_ms) / 2) for s in segments]),
                      ("new", [nx((s.new.start_ms + s.new.end_ms) / 2) for s in segments])):
        out += _tapes(xs, which, lay)
    for i, s in enumerate(segments, start=1):
        out.append(_selected_times(i, s, start, ox, nx, lay))
    for j, cue in enumerate(flagged, start=1):
        out.append(_marker(j, cue, nx((cue.outcome.start_ms or 0.0) - start), lay))
    out.append("</svg>")

    anchors = "".join(f'<i id="s{i}" class="as"></i>' for i in range(1, len(segments) + 1))
    return (f'<div class="anchors" aria-hidden="true">{anchors}<i id="clear"></i></div>'
            f'<figure class="map"><div class="tlwrap">{"".join(out)}</div>'
            f"{_panels(result)}{_key(result, flagged)}</figure>")


def _tick_step(length_ms: float) -> int:
    """The smallest step, in seconds, that gives at most 10 ticks along the longer strip."""
    seconds = length_ms / 1000
    return next((s for s in _TICK_STEPS_S if seconds / s <= 10), _TICK_STEPS_S[-1])


def _ticks(start: float, length: float, step: int, x, y: float) -> list[str]:
    """m:ss labels at whole steps of Show time along a strip that starts at ``start`` (D-079).
    A strip that starts between steps also gets its own start labelled."""
    out, first = [], -1e9
    step_ms = step * 1000
    if start % step_ms > 1:
        out.append(f'<text x="{_PAD}" y="{y}" class="tick">{mss(start)}</text>')
        first = _PAD + 40
    k = -(-start // step_ms) * step_ms  # the first whole step at or after the start
    while k <= start + length:
        px = x(k - start)
        if px >= first:
            anchor = "start" if px < 16 else "end" if px > _W - 16 else "middle"
            out.append(f'<text x="{px:.1f}" y="{y}" class="tick" text-anchor="{anchor}">'
                       f"{mss(k)}</text>")
        k += step_ms
    return out


def _uncovered(spans: Sequence[tuple[float, float]], length: float) -> list[tuple[float, float]]:
    """The stretches of ``0..length`` that no span covers, leaving out slivers."""
    out, at = [], 0.0
    for a, b in sorted(spans):
        if a - at >= _MIN_REMOVED_MS:
            out.append((at, a))
        at = max(at, b)
    if length - at >= _MIN_REMOVED_MS:
        out.append((at, length))
    return out


def _speed_short(ratio: float) -> str:
    """A band's speed change: "4% faster"; under 1% to a tenth; nothing at the same speed."""
    percent = abs(ratio - 1) * 100
    if round(percent, 1) == 0:
        return ""
    amount = f"{percent:.0f}" if percent >= 0.95 else f"{percent:.1f}"
    return f"{amount}% {'faster' if ratio > 1 else 'slower'}"


def _speed_label(text: str, x_old: float, x_new: float, lay: _Layout,
                 placed: list[tuple[float, float, float]]) -> str:
    """On its band, at the first height where it touches no other speed label."""
    middle, half = (lay.old + _STRIP + lay.new) / 2, len(text) * 2.9 + 4
    for dy in (0, -22, 22, -44, 44):
        share = .5 + dy / _BAND  # how far down the band: x follows the band at that height
        x = x_old * (1 - share) + x_new * share
        if all(abs(x - px) > half + ph or abs(middle + dy - py) > 14 for px, py, ph in placed):
            break
    placed.append((x, middle + dy, half))
    return (f'<text x="{x:.1f}" y="{middle + dy + 4:.1f}" class="speed" text-anchor="middle">'
            f"{text}</text>")


def _rows(xs: Sequence[float]) -> list[int]:
    """Tape marks go on the row by the strip unless they would touch the last mark there."""
    last, rows = [-1e9, -1e9], [0] * len(xs)
    for i in sorted(range(len(xs)), key=lambda i: xs[i]):
        left = xs[i] - _TAPE_W / 2
        row = 0 if left >= last[0] + 2 else 1 if left >= last[1] + 2 else 0
        last[row] = xs[i] + _TAPE_W / 2
        rows[i] = row
    return rows


def _tapes(xs: Sequence[float], which: str, lay: _Layout) -> list[str]:
    out = []
    for i, (x, row) in enumerate(zip(xs, _rows(xs)), start=1):
        k = (i - 1) % len(tokens.LIGHT.tape) + 1
        y = lay.tape_old + (1 - row) * _LANE if which == "old" else lay.tape_new + row * _LANE
        x = min(max(x, _PAD + _TAPE_W / 2), _W - _PAD - _TAPE_W / 2)
        out.append(f'<a href="#s{i}" class="tape t{k} n{i}" aria-label="Show the times of '
                   f'section {i}"><rect x="{x - _TAPE_W / 2:.1f}" y="{y}" width="{_TAPE_W}" '
                   f'height="{_TAPE_H}"/><text x="{x:.1f}" y="{y + 9.2:.1f}" '
                   f'text-anchor="middle">{i}</text></a>')
    return out


def _selected_times(i: int, s, start: float, ox, nx, lay: _Layout) -> str:
    """A selected segment's start and end, marked on both axes (D-086); hidden until selected."""
    out = [f'<g class="sel sel{i}">']
    for p0, p1, y, top, bottom, t0, t1 in (
            (ox(s.old.start_ms), ox(s.old.end_ms), lay.tick_old, lay.tick_old + 4, lay.old,
             s.old.start_ms, s.old.end_ms),
            (nx(s.new.start_ms), nx(s.new.end_ms), lay.tick_new, lay.new + _STRIP,
             lay.tick_new - 11, s.new.start_ms, s.new.end_ms)):
        out.append(f'<line x1="{p0:.1f}" x2="{p0:.1f}" y1="{top}" y2="{bottom}"/>'
                   f'<line x1="{p1:.1f}" x2="{p1:.1f}" y1="{top}" y2="{bottom}"/>'
                   f'<text x="{max(p0 - 4, 30):.1f}" y="{y}" text-anchor="end">{mss(t0 + start)}</text>'
                   f'<text x="{min(p1 + 4, _W - 30):.1f}" y="{y}">{mss(t1 + start)}</text>')
    return "".join(out) + "</g>"


def _marker(j: int, cue: RepairedCue, x: float, lay: _Layout) -> str:
    """Flagged marker j at the Cue's proposed Show time (D-079, D-085): a caution tick through
    the New Mix strip, a triangle in its own lane, and a guide up to the Old Mix when lit."""
    time = mss(cue.outcome.start_ms or 0.0)
    return (f'<a href="#f{j}" class="mk" id="m{j}"><title>Flagged: '
            f"{escape(cue.function_name)}, {escape(cue.track_name)}, {time}</title>"
            f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{lay.old + _STRIP}" y2="{lay.new}" class="guide"/>'
            f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{lay.new - 3}" y2="{lay.new + _STRIP + 3}" '
            f'class="tickf"/><path d="M{x:.1f},{lay.flag} l-5.5,9 h11 z" class="tri"/>'
            f'<rect x="{x - 9:.1f}" y="{lay.flag - 3}" width="18" height="16" fill="transparent"/></a>')


def _panels(result: RepairResult) -> str:
    """One panel per segment under the picture, shown while it is selected (D-086): its exact
    times in Show time, its speed and its match."""
    start = result.new_mix_start_ms
    out = []
    for i, s in enumerate(result.music_map.segments, start=1):
        out.append(
            f'<div class="ro ro{i}">{_tape(i, link=False)}'
            f"<span><small>Old Mix, original Show time</small><b>"
            f"{_span(s.old.start_ms + start, s.old.end_ms + start)}</b></span>"
            f"<span><small>New Mix, Show time</small><b>"
            f"{_span(s.new.start_ms + start, s.new.end_ms + start)}</b></span>"
            f"<span><small>Speed</small>{escape(_speed(s.speed_ratio))}</span>"
            f"<span><small>Match</small>{'Sure' if s.confidence >= LOW_CONFIDENCE else 'Unsure'}"
            f'</span><a href="#clear" class="clear">Clear</a></div>')
    return "".join(out)


def _key(result: RepairResult, flagged: Sequence[RepairedCue]) -> str:
    """The picture's key: only the marks this picture has, and how to select a section."""
    segments = result.music_map.segments
    keys = []
    if _uncovered([(s.old.start_ms, s.old.end_ms) for s in segments],
                  max(result.old_mix_length_ms, 1.0)):
        keys.append('<i class="k k-removed"></i>Not in the New Mix')
    if result.gaps:
        keys.append('<i class="k k-hatch"></i>Gap: no Cues yet')
    if flagged:
        keys.append('<i class="k k-flag"></i>Flagged Cue')
    if any(s.confidence < LOW_CONFIDENCE for s in segments):
        keys.append('<i class="k k-dash"></i>Unsure match')
    if segments:
        keys.append('<span class="k-tip">Click a number to see its times</span>')
    return "<figcaption>" + "".join(k if k.startswith("<span") else f"<span>{k}</span>"
                                    for k in keys) + "</figcaption>"


def _picture_css(segments: int) -> str:
    t = tokens.TYPE_PX
    rules = [
        ".tlwrap { overflow-x: auto; }",
        ".tl { display: block; width: 100%; min-width: 680px; height: auto; overflow: visible; }",
        f".tl .lab {{ font-size: {t['caption']}px; font-weight: 650; fill: var(--muted); }}",
        f".tl .tick {{ font-size: {t['caption']}px; fill: var(--muted); }}",
        ".f-strip { fill: var(--strip); } .f-removed, .removed { fill: var(--removed); }",
        ".s-hatch { stroke: var(--hatch); }",
        ".band { fill: var(--c); fill-opacity: var(--band-opacity); stroke: var(--c); "
        "stroke-opacity: .55; stroke-width: .6; transition: fill-opacity .15s, stroke-opacity .15s; }",
        ".band.unsure { fill-opacity: calc(var(--band-opacity) * .5); stroke-dasharray: 3 2; "
        "stroke-opacity: .9; }",
        ".seg { fill: var(--c); } .seg.unsure { fill-opacity: .55; }",
        ".tape { cursor: pointer; } .tape rect { fill: var(--c); }",
        ".tape text { font-size: 9.5px; font-weight: 800; fill: var(--on-tape); }",
        ".tape:hover rect, .tape:focus-visible rect { stroke: var(--text); stroke-width: 1.5; }",
        ".tape:focus-visible { outline: none; }",
        f".speed {{ font-size: {t['caption'] - .5}px; font-weight: 650; fill: var(--text); "
        "paint-order: stroke; stroke: var(--floor); stroke-width: 3px; }",
        ".sel { display: none; } .sel line { stroke: var(--text); stroke-width: 1; "
        "stroke-dasharray: 2 2; }",
        f".sel text {{ font-size: {t['caption'] + .5}px; font-weight: 700; fill: var(--text); "
        "paint-order: stroke; stroke: var(--floor); stroke-width: 4px; }",
        "body:has(.as:target) .tl .tick { opacity: .2; }",
        "body:has(.as:target) .band { fill-opacity: .07; stroke-opacity: .2; }",
        "body:has(.as:target) .speed { opacity: .3; }",
        ".mk .tri { fill: var(--flagged-mark); } .mk .tickf { stroke: var(--flagged-mark); "
        "stroke-width: 2; }",
        ".mk .guide { stroke: var(--flagged-mark); stroke-width: 1.5; stroke-dasharray: 3 2; "
        "opacity: 0; transition: opacity .15s; }",
        ".mk:hover .guide, .mk:focus-visible .guide { opacity: 1; }",
        ".mk:hover .tri, .mk:focus-visible .tri { transform-box: fill-box; "
        "transform-origin: 50% 0; transform: scale(1.35); }",
        ".mk:focus-visible { outline: none; }",
        ".ro { display: none; flex-wrap: wrap; align-items: center; gap: 6px 26px; "
        "margin-top: 12px; padding: 10px 14px; background: var(--surface); "
        f"border: 1px solid var(--line); border-radius: {tokens.RADIUS_PX}px; }}",
        f".ro small {{ display: block; font-size: {t['caption']}px; font-weight: 650; "
        "color: var(--muted); }",
        f".ro b {{ font-size: {t['card']}px; font-weight: 650; }}",
        f".ro .tape {{ font-size: {t['small']}px; padding: 2px 6px; }}",
        f".ro .clear {{ margin-left: auto; color: var(--muted); font-size: {t['small'] + .5}px; "
        "text-underline-offset: 3px; } .ro .clear:hover { color: var(--text); }",
        "figcaption { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-top: 10px; "
        f"font-size: {t['caption'] + .5}px; color: var(--muted); }}",
        "figcaption span { display: inline-flex; align-items: center; gap: 6px; }",
        ".k { width: 14px; height: 9px; display: inline-block; }",
        ".k-removed { background: var(--removed); }",
        ".k-hatch { background: repeating-linear-gradient(-45deg, var(--hatch) 0 2px, "
        "var(--strip) 2px 5px); }",
        ".k-flag { width: 0; height: 0; border: 5px solid transparent; "
        "border-bottom: 8px solid var(--flagged-mark); border-top: 0; }",
        ".k-dash { border: 1.3px dashed var(--muted); }",
        "a.tape { text-decoration: none; }",
        "td a.tape:hover, td a.tape:focus-visible { outline: 1.5px solid var(--text); "
        "outline-offset: 1px; }",
        # While a card is hovered or followed, the other markers step back (D-085).
        ".mk .tri { transition: opacity .15s; }",
        "body:has(.card:hover, .card:focus-visible, .anchors i[id^=\"f\"]:target) .mk .tri "
        "{ opacity: .3; }",
    ]
    for i in range(1, segments + 1):
        rules.append(f"body:has(#s{i}:target) .ro{i} {{ display: flex; }} "
                     f"body:has(#s{i}:target) .sel{i} {{ display: inline; }} "
                     f"body:has(#s{i}:target) .band.n{i} {{ fill-opacity: .6; stroke-opacity: 1; }} "
                     f"body:has(#s{i}:target) .tape.n{i} rect {{ stroke: var(--text); "
                     "stroke-width: 1.5; }")
    return "\n".join(rules)
