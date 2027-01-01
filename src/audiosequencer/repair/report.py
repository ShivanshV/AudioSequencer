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
from dataclasses import fields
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
            f"<title>{escape(title)}</title>\n<style>{_css(len(flagged))}</style>\n</head>\n"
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
    """The timeline picture (D-069, D-071), inline SVG in ``<figure class="map">``. Placeholder
    until #29 draws it: nothing yet. Its Flagged markers follow the module docstring's contract."""
    return ""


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
            "it, then unmute the&nbsp;track.")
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


def _tape(n: int) -> str:
    """A segment's number on its tape colour (D-080), cycled through the tape palette."""
    return f'<span class="tape t{(n - 1) % len(tokens.LIGHT.tape) + 1}">{n}</span>'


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


def _css(flagged: int) -> str:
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
@media print {{
  :root {{ {_vars(tokens.LIGHT)} color-scheme: light; }}
  html {{ background: #fff; }} main {{ padding: 0; max-width: none; }}
  details::details-content {{ content-visibility: visible; display: contents; }}
  details:not([open]) > :not(summary) {{ display: block !important; }}
  summary::before, .hint {{ display: none; }}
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
            "{ transform-box: fill-box; transform-origin: 50% 0; transform: scale(1.35); }\n"
            f"body:has(#m{j}:hover, #m{j}:focus-visible, #f{j}:target) #c{j} "
            "{ border-color: var(--flagged-mark); background: var(--flagged-tint); }")
    return "\n".join(rules)
