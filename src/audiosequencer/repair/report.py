"""The HTML report Save writes beside the repaired show (D-034, D-040).

One self-contained file: inline style, no scripts, images or links, so it opens on any machine.
Built from the Repair Result alone, with the standard library.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from html import escape
from typing import TYPE_CHECKING

from audiosequencer.engine import Outcome

if TYPE_CHECKING:
    from audiosequencer.repair.service import RepairedCue, RepairResult, RepairWarning

LOW_CONFIDENCE = 0.6
"""A Music Map section below this confidence is an uncertain match (D-052)."""

_STYLE = """
body { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; margin: 2em;
       color: #222; max-width: 70em; }
table { border-collapse: collapse; margin: 0.5em 0 1.5em; }
th, td { border: 1px solid #ccc; padding: 0.3em 0.7em; text-align: left; vertical-align: top; }
th { background: #f0f0f0; }
#warnings td { background: #fff4d6; font-weight: bold; }
"""

_OUTCOME_WORDS = {Outcome.MOVED: "Moved", Outcome.CUT: "Cut", Outcome.FLAGGED: "Flagged"}


def report_name(show_stem: str) -> str:
    """``<name> - report.html`` for a repaired show saved as ``<name>.qxw``."""
    return f"{show_stem} - report.html"


def render_report(result: RepairResult, save_warnings: Sequence[RepairWarning] = ()) -> str:
    """``save_warnings`` are the warnings only Save can know, such as where the show was saved."""
    warnings = (*result.warnings, *save_warnings)
    title = f'Repair report: "{result.show_name}"'
    cut = [c for c in result.cues if c.outcome.outcome is Outcome.CUT]
    parts = [
        f"<h1>{escape(title)}</h1>",
        _summary(result),
        "<h2>Warnings</h2>",
        _table("warnings", ("Warning",), ((w.message,) for w in warnings))
        if warnings else "<p>No warnings.</p>",
        "<h2>Music Map: where the old music went</h2>",
        "<p>Times here are from the start of each music file.</p>",
        _table("music-map", ("Old music", "New music", "Speed", "Match"),
               ((_span(s.old.start_ms, s.old.end_ms), _span(s.new.start_ms, s.new.end_ms),
                 _speed(s.speed_ratio), "Sure" if s.confidence >= LOW_CONFIDENCE else "Unsure")
                for s in result.music_map.segments))
        if result.music_map.segments else "<p>None of the old music was found in the New Mix.</p>",
        "<h2>Gaps: new music with no Cues yet</h2>",
        "<p>Times here are from the start of the New Mix.</p>",
        _table("gaps", ("From", "To", "Length"),
               ((clock(g.new.start_ms), clock(g.new.end_ms),
                 f"{(g.new.end_ms - g.new.start_ms) / 1000:.1f} s") for g in result.gaps))
        if result.gaps else "<p>No new music: every part of the New Mix came from the old music.</p>",
        "<h2>Every Cue</h2>",
        "<p>Times here are Show times, as on the QLC+ timeline.</p>",
        _table("cues", ("Cue", "Track", "Outcome", "Old time", "New time", "Why"),
               (_cue_row(c) for c in result.cues)),
        "<h2>Cut Cues</h2>",
        _table("cut", ("Cue", "Track", "Original time"),
               ((c.function_name, c.track_name, clock(c.start_ms)) for c in cut))
        if cut else "<p>No Cues were cut.</p>",
    ]
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<title>{escape(title)}</title>\n<style>{_STYLE}</style>\n</head>\n<body>\n" + "\n".join(parts)
            + "\n</body>\n</html>\n")


def _summary(result: RepairResult) -> str:
    counts = {word: sum(c.outcome.outcome is o for c in result.cues)
              for o, word in _OUTCOME_WORDS.items()}
    lines = [
        f'Show "{result.show_name}" in {result.show_path.name}, repaired to follow the New Mix '
        f"{result.new_mix_path.name} ({clock(result.new_mix_length_ms)} long).",
        f"{result.coverage_percent:.0f}% of the old music was found in the New Mix.",
        ", ".join(f"{n} {word}" for word, n in counts.items()) + f" of {len(result.cues)} Cues.",
    ]
    return "\n".join(f"<p>{escape(line)}</p>" for line in lines)


def _cue_row(cue: RepairedCue) -> tuple[str, ...]:
    o = cue.outcome
    new = "" if o.start_ms is None else ", also at ".join(
        clock(t) for t in (o.start_ms, *(e.start_ms for e in o.extra_occurrences)))
    return (cue.function_name, cue.track_name, _OUTCOME_WORDS[o.outcome], clock(cue.start_ms),
            new, o.reason)


def _span(start_ms: float, end_ms: float) -> str:
    return f"{clock(start_ms)} to {clock(end_ms)}"


def _speed(ratio: float) -> str:
    """``ratio`` is old length over new length: above 1 the music now plays faster."""
    percent = abs(ratio - 1) * 100
    if round(percent, 1) == 0:
        return "Same speed"
    return f"{percent:.1f}% {'faster' if ratio > 1 else 'slower'}"


def _table(table_id: str, header: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in header)
    body = "\n".join("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
                     for row in rows)
    return f'<table id="{table_id}">\n<tr>{head}</tr>\n{body}\n</table>'


def clock(ms: float) -> str:
    """Time as m:ss.mmm, the way a designer reads a timeline."""
    minutes, rest = divmod(max(0, round(ms)), 60_000)
    return f"{minutes}:{rest // 1000:02d}.{rest % 1000:03d}"
