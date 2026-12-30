# Product

<!-- impeccable:product-schema 1 -->

> Defers to `docs/SPEC.md` (requirements, scope) and `GLOSSARY.md` (terms). Where they disagree, they win.

## Platform

web

(Desktop app in PySide6/Qt on macOS and Windows; the Report is a self-contained HTML file. "web" here only means the mockups are HTML.)

## Users

Lighting designers who program shows in QLC+ Show Manager against a piece of music. Their music gets re-edited (a new performance mix, a cut for time, a repeated chorus) and the hand-placed Cues no longer line up. The tool is used occasionally, at the moment a new mix arrives, often under time pressure before a rehearsal.

## Product Purpose

Repair a Show's Cue timeline after its music is re-edited: give it the show file and the New Mix, pick the Show, and it writes a repaired copy plus a Report. Success is a designer who knows in seconds what moved, what was Cut, what to check and what is left to program, then goes back to QLC+ to finish.

## Positioning

It matches the Old Mix to the New Mix by listening, so it can follow cuts, moves, repeats and speed changes that a fixed offset cannot. It never guesses silently: anything uncertain is Flagged for a person to check.

## Operating Context

Used beside QLC+, on a laptop or a desk machine, in light or dark system appearance, used about equally. The Report is read on screen next to the QLC+ timeline and is sometimes printed. Times the designer acts on must match the QLC+ timeline (Show time, m:ss).

## Capabilities and Constraints

- Flow is fixed (D-055, D-059): show file + New Mix → pick Show → Repair → Result with Open report / Show in Finder (Explorer). No Cancel (D-075). No "Open in QLC+" (D-083).
- Original show file and audio are never modified; output is `<show> (repaired).qxw` beside the New Mix.
- App: system fonts only, follows system light/dark, no web engine, no custom fonts, no large images, start-up as fast as today, build under 150 MB.
- Report: one HTML file, inline CSS, no scripts, no external files (D-040, D-088); light, dark and print styles.
- Terms: Show, Cue, Track, Old Mix, New Mix, Music Map, Moved, Cut, Flagged, Flagged Track, Gap, Show time.
- English only. Accessibility targets are out of scope for M5 (D-077).

## Brand Commitments

- Name: AudioSequencer. Window title is just "AudioSequencer". Tagline line: "Fix a show's timing after its music was re-edited."
- Feels native to the OS but polished like a finished consumer app (D-060). No fully branded look that ignores the system appearance.
- Voice: plain words, short sentences, glossary terms, no hype, no made-up percentages.

## Evidence on Hand

- FFNight sample (real): 85 Cues: 50 Moved, 29 Cut, 6 Flagged; 6 Music Map segments; 5 Gaps (266 s); 53% coverage. `samples/FFNight (repaired) - report.html`.
- No users quotes, no testimonials, no metrics beyond this. Synthetic cases must be labelled synthetic.

## Product Principles

1. The Report is a to-do list first and a record second.
2. Honest over reassuring: show uncertainty, never invent progress.
3. Problems appear where they were caused, in the window, not in pop-ups.
4. The originals are always safe, and the app says so.
5. Native first: it should sit quietly beside QLC+ and the OS.
