# SPEC: AudioSequencer MVP

Status: **approved by the user** (2026-12-25), including the two test seams (Engine, Repair).
Vocabulary follows `GLOSSARY.md`. Decision IDs refer to `docs/DECISIONS.md`. ADRs: `docs/adr/0001` (text-level .qxw edits), `docs/adr/0002` (PySide6 GUI).

## Problem Statement

A lighting designer programs a **Show** in the QLC+ Show Manager: hundreds of **Cues** timed by hand to the music played by its **Audio Cues**. Then the music is re-edited. Songs are reordered, sections cut or repeated, new music added, tempos nudged. Every Cue after the first edit is now wrong, and QLC+ has no way to follow the change. The designer reprograms from scratch. For `Legends Finale.qxw` that took **7 hours**, mostly re-placing Cues on music that was already programmed once. Re-edits often arrive close to the performance, when there is least time.

## Solution

A small desktop app (macOS and Windows) that **Repairs** a Show. The designer drags in their show file and the **New Mix** and picks the Show. The app finds the **Old Mix** from the Show's own Audio Cues, builds a **Music Map** from the Old Mix to the New Mix, and moves every Cue to where its music now is. Each Cue comes out as **Moved**, **Cut** or **Flagged**. Flagged Cues get a proposed time on one muted **Flagged Track**, so nothing unreviewed fires and nothing is hidden. The app shows a summary and saves a repaired copy plus an HTML report. The original show and audio are never touched.

On the real FFNight re-edit, the spike's repair was judged "spot on". Finishing the show took about 30 minutes instead of 7 hours. Only the genuinely new music (**Gaps**) still needs programming.

## User Stories

### Loading
1. As a designer, I want to drag my .qxw file into the app, so that I don't have to dig through file dialogs.
2. As a designer, I want to drag in the New Mix audio file, so that the app knows what the show must follow.
3. As a designer, I want to choose files with a normal Open dialog too, so that I can work without drag-and-drop.
4. As a designer whose file has several Shows, I want to pick which Show to repair from a list, so that I repair the right timeline (D-024).
5. As a designer, I want the app to find the Old Mix itself from the Show's Audio Cues, so that I only supply what changed (D-024).
6. As a designer whose Show plays several songs as separate Audio Cues, I want them treated as one Old Mix in timeline order, so that a multi-song show can be repaired (D-029).
7. As a designer, I want a plain-language refusal when the Show has no Audio Cue, so that I understand why nothing happened (D-024).
8. As a designer, I want a plain-language refusal when Audio Cues overlap, so that I'm not given a guessed repair (D-024).
9. As a designer, I want a plain-language refusal when an Old Mix audio file is missing, naming the path it looked for, so that I can find it (D-024).
10. As a designer, I want unsupported audio formats (for example M4A) refused with "convert to WAV or MP3", so that I know the fix (D-045).
11. As a designer, I want WAV, MP3, FLAC and OGG accepted, so that my usual exports just work (D-045).
12. As a designer with a beat-timed Show, I want a clear message that it isn't supported yet, so that I'm not given a broken result (D-046).
13. As a designer repairing a show that already has an unresolved Flagged Track, I want a warning and the repair to go ahead anyway, so that I can repair twice in a row (D-048).

### Matching the music
14. As a designer, I want sections that stayed, moved or were reordered to be found, so that their Cues follow them (RESEARCH §3, spike 1).
15. As a designer, I want sections that were sped up or slowed down by up to ±10% to be matched, with and without pitch kept, so that tempo nudges don't break the repair (D-043).
16. As a designer, I want speed changes beyond ±10% reported as unmatched music, so that I'm never given a wrongly stretched section (D-043).
17. As a designer, I want new music in the New Mix reported as Gaps with their times, so that I know exactly what is left to program (D-026).
18. As a designer, I want Old Mix music used more than once in the New Mix to get its Cues at every occurrence, so that a repeated chorus is lit both times (D-036).
19. As a designer, I want ambiguous repeats (identical music that could be either copy) flagged, so that I choose which copy a Cue belongs to (spike 1 lesson 4).
20. As a designer, I want a prominent "is this the right New Mix?" warning when under 25% of the Old Mix is found, so that I catch a wrong file before saving (D-044).
21. As a designer, I want that warning to never stop me from saving, so that a legitimately heavy re-edit still works (D-044).
22. As a designer, I want the matching to finish within about a minute for a 10-minute mix, so that I can try it during rehearsal.

### Placing Cues
23. As a designer, I want every Cue whose music was found with confidence placed at its new time, within ±50 ms, so that it lands on the same musical moment (Moved; spike 1 criterion 1).
24. As a designer, I want Cues whose music is entirely gone left out of the repaired Show, so that nothing fires on music that isn't there (Cut; D-018).
25. As a designer, I want the Scene, Chaser or other function behind a Cut Cue kept in the file, so that I can reuse it (D-022).
26. As a designer, I want every Cut Cue listed in the report with its original time, so that I know what was removed (D-018).
27. As a designer, I want Cues that cross or sit near an Edit Point, sit on an ambiguous repeat, or have low confidence to be Flagged with a reason, so that I review only the uncertain ones (Flagged).
28. As a designer, I want a Flagged Cue that straddles an edit trimmed at the Edit Point, so that it doesn't run into unrelated music (D-027).
29. As a designer, I want all Flagged Cues on one muted Flagged Track at their proposed times, so that I can check them in place, delete or move the wrong ones, then unmute (D-037).
30. As a designer, I want a Cue in a sped-up or slowed-down section to have its start and duration scaled to match, so that it still covers the same music (D-005, D-047).
31. As a designer, I want nothing inside any function (chaser steps, scene values, fades) ever changed, so that shared functions and my programming stay intact (D-047).
32. As a designer, I want Cues before the first Audio Cue to keep their offset from the new Audio Cue's start, so that pre-show looks still lead in correctly (D-035).
33. As a designer, I want Cues after the Old Mix ends to keep their offset from the New Mix's end, Moved if the old ending survives as the new ending and Flagged otherwise, so that the outro follows the music (D-035).
34. As a designer, I want Cues in the silence between stitched Audio Cues always Flagged, proposed from the preceding song's end, so that I decide which song they belong to (D-035).
35. As a designer, I want locked Cues moved too, and every Cue written unlocked, so that I re-lock after checking (D-038).
36. As a designer, I want Moved Cues that end up overlapping left as placed and listed as warnings, so that I can fix them knowingly (D-039).

### Reviewing and saving
37. As a designer, I want Repair to save the repaired copy straight away, so that I can open the file and judge the result myself, and read the report only to see where the program may have gone wrong (D-055).
38. As a designer, I want the repaired copy saved in the New Mix's folder, so that the relative audio path works (D-055, D-020).
39. As a designer, I want the copy named `<show file> (repaired).qxw`, numbered `(repaired 2)`, `(repaired 3)` and so on if the name is taken, never overwriting anything, so that I can rename it myself later, e.g. with Save As in QLC+ (D-055).
40. As a designer, I want a short result after the Repair (counts of Moved, Cut and Flagged, any warnings) with buttons to open the report and to show the file in Finder or Explorer, so that I can get to both quickly (D-055).
41. As a designer, I want saving over my original show or either audio file refused, so that my originals can never be lost (D-032).
42. As a designer, I want the repaired show to reference the New Mix by a relative path, so that I can move the whole folder to the show laptop (D-020).
43. As a designer, I want the repaired show to have one Audio Cue for the New Mix, starting where the first old Audio Cue started, so that the timeline plays the new music from the same place (D-029, D-030).
44. As a designer, I want the old Audio functions kept, unused, so that nothing else in my file breaks (D-025).
45. As a designer, I want everything outside the Show's timeline (fixtures, DMX patch, Virtual Console, other Shows) kept byte-for-byte, so that my setup still works (D-012).
46. As a designer, I want the repaired file to open in QLC+ 5.3.1 with no errors and every Cue present, so that I can go straight to checking (spike 2).
47. As a designer, I want an HTML report saved next to the repaired show as `<name> - report`, so that I can open it on any machine and keep it (D-034, D-040).
48. As a designer, I want the report to show the Music Map (which old section went where, and at what speed), so that I understand what the app decided.
49. As a designer, I want the report to list every Cue with its outcome, old time and new time, so that I can trace any Cue.
50. As a designer, I want the report to carry the low-match warning and any overlap warnings, so that nothing important is only on screen.
51. As a non-technical designer, I want all messages in plain language without stack traces, so that I can use the app without help.

### Later users (enabling, not built now)
52. As another QLC+ designer, I want the app to have no hardcoded paths or platform-only audio decoding, so that it can be shared later (D-017).
53. As a future maintainer, I want the timing engine independent of QLC+ and of the GUI, so that other show formats or a different GUI can be added (CLAUDE.md, ADR 0002).

## Implementation Decisions

### Modules
The product has four modules, with dependencies pointing inward only: GUI → Repair → (Show format, Engine).

1. **Engine** (deep, format-free; knows nothing about QLC+, XML or the GUI).
   - **Audio loading:** decode WAV, MP3, FLAC or OGG to mono at a fixed analysis rate, plus the exact length in milliseconds. Uses soundfile/libsndfile, with no ffmpeg (D-045, D-013).
   - **Music Map builder:** Old Mix audio plus New Mix audio in, Music Map out. The method is from RESEARCH §2a and spike 1:
     - Build a chroma/CENS cross-similarity matrix, enhanced along diagonals over speed slopes of ±10%, with key shifts for speed changes that don't keep pitch.
     - Run a dynamic program along the New Mix that picks a consistent set of segments.
     - Refine edges and fit per piece at fine resolution.
   - **Spike lessons that are requirements:**
     - Split runs where the slope changes and fit `old = r·new + b` per piece.
     - Search outward into neighbouring gaps when refining edges.
     - Reject segments with under 30% fine-window agreement as unmatched.
     - Check repeat ambiguity at fine resolution at every segment edge.
     - Mark short (< 4 s) speed-changed segments as low confidence.
   - **Cue placer:** format-free Cues (id, start, duration, in Show time), the Audio Cue spans and the Music Map in, one outcome per Cue out. Each outcome is Moved, Cut or Flagged, with a new start and duration, a reason, and any extra occurrences (D-036). The placer applies D-018, D-027, D-035, D-036, D-039 and D-043.
   - No librosa or numba (ADR 0002 consequence); numpy only in the app, scipy only in tests (D-058).
2. **Show format (QLC+ .qxw)**.
   - **Reader:** lists the Shows in a file, extracts each Show's Cues and Audio Cues (with resolved audio paths), and detects refusal conditions: no Audio Cue, overlapping Audio Cues, missing audio, beat-timed Show, and an existing Flagged Track.
   - **Writer:** text-level edits only, to the chosen Show's Track and ShowFunction elements plus one added Audio function. Every other byte passes through unchanged, and nothing is re-serialised through an XML library or QLC+ (D-012, ADR 0001).
   - The writer checks that every timeline reference resolves before writing, because QLC+ silently drops dangling ones (ADR 0001).
   - The writer adds a fresh muted Flagged Track (D-037, D-048), writes every Cue unlocked (D-038), and writes the new Audio function's Duration from the decoded length to the millisecond (D-013).
3. **Repair** (the application service; the one seam the GUI calls).
   - **Load:** show file → list of Shows and any refusals.
   - **Repair:** show file, chosen Show and New Mix → a **Repair Result**: per-Cue outcomes, Music Map, Gaps, coverage %, warnings (low match, overlaps, prior Flagged Track), and the repaired show text, ready to save.
   - **Save:** Repair Result → writes `<show file> (repaired).qxw` and `<show file> (repaired) - report.html` in the New Mix's folder, numbered `(repaired 2)`, `(repaired 3)`… if taken, claimed with exclusive create so nothing is ever overwritten (D-055). It refuses the original show or audio as the target (D-032) and writes the relative New Mix path (D-020).
   - It also stitches multiple Audio Cues into the Old Mix with silence between them (D-029), and owns the HTML report rendering (D-040).
4. **GUI** (thin, PySide6, run from source for the MVP; ADR 0002, D-041).
   - Drop zones for the show and the New Mix, a Show picker, a Repair button with progress, saving straight after Repair to `<show file> (repaired).qxw` in the New Mix's folder, then a short result view with Open report and Show in Finder/Explorer (D-055). Text and colours follow the system light or dark appearance. **M5 redesigns this view (see "M5: Redesign of the app and the Report" below).**
   - Matching runs off the UI thread. The GUI contains no timing or format logic.

### Contracts
- The **Music Map** is a list of matched segments (old start/end, new start/end, speed ratio, confidence), the Gaps (New Mix ranges with no counterpart), the Edit Points, the ambiguous-repeat regions, and the fraction of the Old Mix found.
- All times are milliseconds internally. Show-format time units are converted only inside the Show format module.
- The low-match threshold is fixed at 25% of the Old Mix found (D-044), not a user setting.
- Errors that reach the user are typed refusals with a plain-language message. No exception text reaches the GUI.

### Milestones (D-042, D-056)
- **M1 Engine:** Music Map builder and Cue placer, format-free, passing the spike 1 synthetic cases and both real pairs.
- **M2 .qxw read and write plus Repair service:** D-012 and D-022 to D-039. FFNight repaired end to end and opened cleanly in QLC+ 5.3.1.
- **M3 GUI from source.**
- **M4 Unsigned builds on GitHub Releases** (D-056): GitHub Actions builds an arm64 macOS app (ad-hoc signed, in a `.dmg`) and a one-folder Windows program (in a `.zip`) with PyInstaller and attaches them to a Release. On a clean Apple Silicon Mac and a clean Windows machine (Smart App Control off) they open after the one-time OS override, without macOS calling the app "damaged", install nothing else, need no Python, and repair a show. Each is under 150 MB. If that fails, fall back to a Rust engine with Tauri (D-041). No signing or notarisation.
- **M5 Redesign of the app and the Report** (D-059 to D-078): see the M5 section at the end of this spec.

## Testing Decisions

**What makes a good test here:** it drives a public seam with real inputs and asserts on observable outcomes only: Cue times and outcomes, Gaps, refusals, and the bytes of the written file. It never asserts on internal matrices, thresholds or helper functions, so the matching internals can be rewritten freely. Tests are written fresh; spike code is never reused (CLAUDE.md). The spikes' *cases and answer keys* are reused as test data and criteria.

**Seams (proposed; see Further Notes):**
1. **Engine seam:** audio pair (+ format-free Cues) → Music Map and Cue outcomes.
   - Synthetic edits made from the Performance Mix, with known answers: cut, swap, insert, deleted repeat (key both ways), ±5% speed with and without pitch kept, crossfade, a short moved section, all combined, and a beyond-10% speed case (D-043).
   - Assertions use the approved spike 1 criteria (D-009): at least 95% of unflagged Cues within ±50 ms, none over 200 ms, 100% of Cut Cues detected, at least 90% of inserted seconds reported as Gaps, speed within ±0.5%, the deleted repeat correct or Flagged, and no more than 10% of clear Cues Flagged.
   - Real pairs:
     - 632 s → 553 s: one segment, offset 46.81 s.
     - Jhalak → Performance: the reported segments and the 252–462 s Gap, confirmed by the user.
   - Wrong pairs (spike 4) score under 25%.
   - Placement rules (D-035, D-036, D-027, D-039) get small hand-built Music Maps, so the placer is tested without audio.
2. **Repair seam:** show file + Show choice + New Mix → Repair Result and saved files.
   - FFNight end to end: outcome counts are close to spike 3 (49 Moved, 32 Cut, 4 Flagged); `Legends Finale` agreement is at least 50% within ±100 ms.
   - Byte-for-byte pass-through: everything outside the Show's timeline and the added Audio function is identical to the original, and the DMX patch is preserved. The original's sha256 is unchanged.
   - Every refusal: no Audio Cue, overlapping Audio Cues, missing audio, unsupported format, beat-timed Show, and saving over the original.
   - Multi-Show files, stitched Audio Cues, a prior Flagged Track, locked Cues, and the relative path.
   - Small hand-written .qxw fixtures cover the edge cases.
   - **Manual acceptance:** the repaired file opens in QLC+ 5.3.1 with no error and every item is present after Save As (spike 2's check). ADR 0001 requires a fixture per supported QLC+ version.
- **Not unit-tested:** the GUI (thin; checked by hand in M3) and the Release builds (checked by hand on clean machines in M4).
- **Prior art:** there is no production test suite yet. The spike 1 harness (`spikes/01-matching/run.py`, synthetic cases and results.json) and spike 2's `check.py` are the reference for *what* to check, not code to copy.
- User audio and show files in `samples/` stay out of git (D-006). Tests that need them skip when they are absent, and synthetic tests generate their own audio.

## Out of Scope
- Show formats other than QLC+ .qxw: no grandMA, Chamsys, xLights, DAW or timecode files (D-017).
- Beat-timed Shows (D-046).
- Audio formats other than WAV, MP3, FLAC and OGG (D-045); no ffmpeg.
- Programming Cues for Gaps (new music) or adding anything to the timeline for them (D-026).
- Editing anything inside functions: chaser steps, scene values, fades (D-047).
- Speed changes beyond ±10% (D-043).
- A user-adjustable low-match threshold or matching settings (D-044).
- An in-app timeline editor, audio playback or Cue-by-Cue review UI. Review happens in QLC+ on the Flagged Track.
- Re-saving through QLC+, or general XML re-serialisation (D-012).
- Linux as a supported target (best effort only; D-031).
- Signed or notarised builds, and an Apple Developer ID or Windows signing certificate (D-056). Builds are unsigned.
- A command-line interface for end users.

## Further Notes
- **Recommendation (discovery step 6): build.**
  1. The core risk is retired: spike 1 passed all 8 criteria, and spike 3 repaired a real show with reordering and replaced songs.
  2. The format risk is retired: 127/127 Cues survived a QLC+ round trip with text-level edits.
  3. The value is concrete: about 30 minutes instead of 7 hours on a real show.
- **Remaining risks:**
  - Spike thresholds were tuned on the same synthetic cases. Only the two real pairs were held out, and only one has a known answer, so more real pairs are needed.
  - Re-encodes, DAW effects and loudness changes are untested.
  - The match for speed changes without pitch kept is marginal (0.48% against the 0.5% limit).
  - Packaging PySide6 and numpy within 150 MB as an app that runs on a clean machine is unproven (M4).
  - Builds are unsigned, so every user must get past an OS warning once, and some may not trust the download. Windows Smart App Control blocks them outright, and Intel Macs get no build; those users install from source.
  - The writer depends on QLC+ keeping its timeline XML layout (ADR 0001).
- **Test seams (approved):** two seams, **Engine** and **Repair**. One seam (Repair only) would be the ideal. The Engine seam is kept because the engine must be format-free (CLAUDE.md) and M1 ships it alone. It also lets the spike 1 criteria be checked directly on Music Maps.
- **Issue tracker:** `docs/SPEC.md` is the source of truth; it is also filed as a GitHub issue labelled `ready-for-agent`.

---

# M5: Redesign of the app and the Report

Status: **approved by the user** (2026-12-30). Decisions D-059 to D-078. Test seam: the existing **Repair** seam only (agreed 2026-12-30).

## Problem Statement

The app works, but it looks and feels like a prototype. The window is black, grey and white default widgets. The drop zones look unfinished and give no response when a file is dragged over them. Everything is packed at the top of a large window, with two buttons alone at the bottom and a Repair button stretched across the whole width. The result is a block of plain text.

The **Report** is worse to read than to produce. It is mostly numbers and tables (on FFNight: 85 Cue rows, 29 Cut rows, a Music Map in millisecond spans). Scrolling through it, a designer understands nothing until they already have a specific problem and go looking for it. The Flagged Cues they must check are buried in the 85-row table.

## Solution

Keep the flow exactly as it is (drop the show file and the New Mix, pick the Show, Repair, see the result; D-055) and replace how it looks and responds (D-059).

The app feels native, following the system's light or dark appearance and fonts, but it is polished like a finished consumer app (D-060). It is a compact, centred window with two large drop zone cards that react while you drag. Named stages show while the Repair runs. A result screen shows big outcome counts, warnings in the window, and the two buttons that matter. Problems appear in the window, not in pop-ups. The app gets its own icon.

The Report becomes a to-do list first and a record second (D-068). It opens with a picture: the Old Mix and the New Mix as two strips joined by coloured bands, so you can see at a glance where the old music went, what was removed and what is new (D-069, D-071). Then comes one sentence in plain words, a card for each Flagged Cue to check, and a short list of Gaps to program. The tables are folded away until needed. It follows light and dark mode and shares the app's accent colour (D-070).

The visual direction (accent colour, shape, icon style) is picked first by the user from 2–3 impeccable mockups (D-067, D-078). Everything else builds on that pick.

## User Stories

### Choosing the look
1. As the designer of this tool, I want 2–3 complete visual directions shown as mockups of the app window and the Report in light and dark, so that I choose the look by seeing it, not by describing it.
2. As the designer of this tool, I want the chosen direction written down as one set of colours, shapes and spacing, so that the app and the Report look like one product.

### First look and layout
3. As a designer, I want the app to open as a compact, centred window, so that it doesn't feel empty and stretched.
4. As a designer, I want the content in one centred column that stays centred when I resize the window, so that the spacing always looks deliberate.
5. As a designer, I want a short line telling me what the app does ("Fix a show's timing after its music was re-edited."), so that I know where I am on first open.
6. As a designer, I want the window title to be just "AudioSequencer", so that it reads like a real app.
7. As a designer, I want the two drop zones as large side-by-side cards with icons, each naming its file and the types it accepts, so that I know what goes where without numbered labels.
8. As a designer, I want the Repair button sized to its text and clearly the main action, so that the screen isn't dominated by a full-width bar.
9. As a designer, I want the app to follow my system's light or dark appearance, so that it fits my machine.
10. As a designer, I want the app to switch appearance when my system does, so that it never looks out of place.
11. As a designer, I want the app to start as fast as it does today, so that the new look costs me nothing.
12. As a designer, I want the app to have its own icon in the Dock or taskbar, so that it looks finished and is easy to find.

### Dragging files in
13. As a designer, I want a drop zone to light up in the accent colour and say "Drop to use" while I drag a suitable file over it, so that I know it will be accepted.
14. As a designer, I want a drop zone to turn muted red and say why (for example "Not a QLC+ show file") while I drag the wrong kind of file over it, so that I find out before I let go.
15. As a designer, I want an accepted file to show a check mark, its name and, in smaller text, its folder, so that I can see which file I gave it.
16. As a designer, I want to click anywhere on a drop zone card to choose a file, so that I don't have to aim for a small button.
17. As a designer, I want these changes to animate briefly (about 150 ms), so that the app feels responsive without being slow.
18. As a designer, I want a show file that can't be used to show its message on its own drop zone, so that I see the problem where I caused it.

### Picking the Show
19. As a designer, I want the Show picker styled to match the rest of the window, so that it doesn't look like a leftover default control.
20. As a designer, I want each Show listed with its Cue count, and Shows that cannot be repaired marked with the reason, so that I pick the right one.

### While the Repair runs
21. As a designer, I want to see which stage is running (Reading the show, Loading the music, Matching old to new, Placing Cues, Saving), so that a minute-long wait doesn't feel stuck.
22. As a designer, I want no made-up percentages, so that the progress I see is honest.
23. As a designer, I want the inputs locked while the Repair runs, so that I can't change them halfway.

### The result
24. As a designer, I want the result to replace the inputs on screen, so that it has room to read well.
25. As a designer, I want large Moved, Cut and Flagged counts coloured by outcome, so that I take in the result at a glance.
26. As a designer, I want warnings shown as a styled notice on the result screen, so that I can't miss them and they don't clash with the rest.
27. As a designer, I want the low-match warning in the app's own warning style instead of a bright yellow banner, so that it is prominent without looking broken.
28. As a designer, I want Open report and Show in Finder (or Show in Explorer) as clear buttons, so that I get to both files quickly.
29. As a designer, I want a quiet "Repair another" that takes me back to the inputs with my show file and Show still chosen and only the New Mix cleared, so that repairing against a newer mix is one drop away.
30. As a designer, I want a refused Repair to show its message inline above the Repair button, so that I can fix the input and try again without dismissing a dialog.
31. As a designer, I want only truly unexpected errors to open a dialog, still saying my original files were not changed, so that pop-ups are rare and meaningful.

### The Report: understanding at a glance
32. As a designer, I want the Report to open with a picture of the Old Mix above the New Mix, joined by a coloured band for each matched section, so that I see where the old music went in two seconds.
33. As a designer, I want reordered and repeated sections to be visible as crossing or splitting bands, so that I understand the re-edit without reading times.
34. As a designer, I want old music that was removed shown as greyed stretches of the Old Mix with no band, so that I see where my Cut Cues came from.
35. As a designer, I want Gaps shown as hatched stretches of the New Mix, so that I see where the new music is.
36. As a designer, I want each Flagged Cue marked on the New Mix strip, so that I see where the things to check are.
37. As a designer, I want a band whose speed changed labelled with the change (for example "4% faster"), and an unsure match drawn differently, so that I know which parts to trust less.
38. As a designer, I want hovering over a band or marker to show its times, so that I get detail only when I want it, without scripts.
39. As a designer, I want a headline sentence in plain words (for example "50 of 85 Cues moved cleanly. 29 were Cut because their music is gone. Check 6 Flagged Cues on the Flagged Track in QLC+. 5 stretches of new music (about 4 min) have no Cues yet."), so that I know the outcome without reading a table.
40. As a designer, I want the headline to say plainly when there is nothing to check or nothing to program, so that a clean result reads as clean.
41. As a designer, I want warnings (low match, overlaps, an earlier Flagged Track) shown as a notice near the top, so that nothing important is buried.

### The Report: what to do
42. As a designer, I want a "To check" card for each Flagged Cue with its name, track, proposed time and the reason in a plain sentence, so that I can work through them in QLC+ one by one.
43. As a designer, I want a "To program" list of Gaps with their times (for example "3:12 to 6:42") and lengths, so that I know exactly what is left to program.
44. As a designer, I want times in these top sections as m:ss, so that they are easy to read and find on the QLC+ timeline.

### The Report: the record, folded away
45. As a designer, I want the Music Map, Every Cue and the Cut Cues in collapsed sections that I open when I need them, so that the page isn't a wall of numbers.
46. As a designer, I want each collapsed section's heading to show its count (for example "Cut Cues (29)"), so that I know what's inside before opening it.
47. As a designer, I want millisecond times kept inside those sections, so that precise tracing is still possible.
48. As a designer, I want the outcome of each Cue in Every Cue styled by outcome, so that scanning the table is easier.

### The Report: appearance and keeping
49. As a designer, I want the Report to follow my light or dark setting and use the same accent colour as the app, so that it looks like the same product.
50. As a designer, I want the Report to print cleanly in light, with the collapsed sections printed open, so that a paper copy is complete.
51. As a designer, I want the Report to stay one self-contained HTML file with no scripts or external files, so that it opens on any machine and keeps working (self-contained: D-040; no scripts: D-088).
52. As a designer, I want the app's icon in the Report's header, so that I recognise it among other files.

### Maintainers
53. As a future maintainer, I want the colours and sizes defined once and shared by the app and the Report, so that the two never drift apart.
54. As a future maintainer, I want the timing engine left untouched by the redesign, so that it stays format-free and GUI-free (CLAUDE.md).

## Implementation Decisions

### Modules
- **Engine** and **Show format:** unchanged.
- **Design tokens (new, tiny):** plain data describing the chosen direction, in light and dark: the accent colour, the outcome colours for Moved, Cut and Flagged, the warning and error colours, surfaces, text, corner radii, spacing steps and type sizes. It has no dependencies and imports neither Qt nor any format, so both Repair and GUI can use it. Its values come from the direction picked in the first ticket.
- **Repair:**
  - **Stage listener:** the repair operation accepts an optional listener and reports the stages in order: Reading the show, Loading the music, Matching old to new, Placing Cues. Saving the repaired copy reports Saving. The stages are a small fixed enumeration owned by Repair. Nothing is reported after a refusal, and the engine knows nothing about stages (corrects D-065).
  - **Report rendering is rewritten** from the Repair Result. The section order is:
    1. Header with the app icon, the Show name, the date and time of the Repair and the repaired copy's file name (D-082).
    2. Timeline picture.
    3. Headline sentence.
    4. Warnings notice.
    5. "To check" (Flagged Cue cards).
    6. "To program" (Gaps).
    7. Collapsed sections: Music Map, Every Cue, Cut Cues, each with its count in the heading.
  - **Report format:** still one self-contained HTML file with inline CSS and no scripts or external files (D-040, D-088). The CSS comes from the design tokens and has light and dark variants chosen by the reader's colour-scheme preference, plus a print style (light, collapsed sections open).
  - **The timeline is inline SVG:**
    - Two horizontal strips, Old Mix above and New Mix below, each scaled to its own length, with m:ss tick labels.
    - One filled band per matched Music Map segment joins its old span to its new span. Segments are told apart by a small cycled palette that never reuses the outcome, warning or accent colours, plus a segment number on both strips (D-080), and a speed change is labelled on the band.
    - Low-confidence ("Unsure") segments are drawn differently, for example dashed or lighter.
    - Old Mix stretches with no band are grey. Gaps on the New Mix are hatched.
    - Each Flagged Cue is a small marker on the New Mix at its proposed time.
    - Bands and markers carry SVG titles giving their times as hover detail.
    - Hovering or clicking a "To check" card highlights its marker on the timeline, and hovering a marker highlights its card, with CSS only (`:has()`, `:hover`, `:target`); browsers without `:has()` lose only the highlight (D-085).
    - Clicking a segment's number selects it: its old and new times appear on the two axes and in a panel under the picture, CSS only (D-086).
    - Repeated music shows as several bands leaving one old span.
  - **Headline wording rules:** counts come from the Repair Result. Each clause is left out or reworded when its count is zero ("Nothing to check.", "No new music to program."). Gap time is summed and rounded to whole minutes, or to seconds under a minute. Wording follows the glossary terms (Moved, Cut, Flagged, Gap, Flagged Track).
  - **Times:** every time above the fold (timeline ticks, Flagged markers, headline, cards and Gap list) is Show time, as on the QLC+ timeline, in m:ss. The Repair Result carries the New Mix's Show-time start so the Report can convert (D-079). The existing millisecond formatting stays in the collapsed tables, each labelled with its time base.
  - **Contents kept:** everything today's Report carries stays somewhere in the new one: coverage %, the New Mix length, the time-basis notes, repeat notes and every warning.
- **GUI** (PySide6, still thin, no timing or format logic):
  - Three screen states in one window: **Inputs**, **Running** and **Result**. Running keeps the Inputs screen visible but locked, with the stage line in place of the Repair button's idle state. Result replaces the inputs. "Repair another" returns to Inputs, keeping the show file and Show and clearing the New Mix (D-074).
  - **Window:** default about 640×560, with a sensible minimum size. A centred content column of fixed maximum width.
  - **Drop zone states:** empty, hover-valid, hover-invalid, filled, refused. The valid or invalid check happens on drag-enter from the file extension, using the same accepted types as today. The whole card is clickable. State changes animate colour and border over about 150 ms with Qt's animation classes.
  - **Styling:** one app-wide Qt stylesheet built from the design tokens for the current colour scheme, rebuilt when the system scheme changes. System fonts only. Icons are small bundled SVGs.
  - **Problems:** load refusals show on the show drop zone. Repair and save refusals show as an inline notice. The low-match and other warnings show as a notice on the Result screen. A long list of warnings scrolls inside the notice, which has no border and fades at its bottom edge when it overflows (D-087). Only unexpected errors use a dialog, with today's wording (D-066).
  - **Window title** is "AudioSequencer", and the inputs screen has one explanatory line (D-073).
  - **No Cancel** (D-075).
- **Packaging:** the app icon is added as `.icns` for macOS and `.ico` for Windows, wired into the PyInstaller builds and set on the window. The builds must keep whatever Qt piece SVG icons need. Builds stay under 150 MB (D-056).
- **Performance (D-059):** no web engine, no custom font files and no large images. Start-up time stays as it is today.

### Order of work
1. **Visual direction (blocks everything else):** run impeccable on the Report and the app window. The user picks one of 2–3 directions on its decision page, in light and dark. The outcome is the design token values plus the icon concept, recorded in `docs/DECISIONS.md`. Any `PRODUCT.md` or `DESIGN.md` impeccable writes must defer to this spec and `GLOSSARY.md`, not compete with them. Mockup HTML is reference material and is never copied into `src/` as code.
2. The Report (testable at the Repair seam).
3. The stage listener.
4. The GUI redesign and the icon, built on the tokens and checked by hand.

## Testing Decisions

- **A good test** checks behaviour a user or caller can observe through the public interface (Repair in, Report HTML and stage reports out), not internal helpers, CSS values or pixel positions.
- **One seam: Repair** (existing). No new seams.
- **Report tests** (render from synthetic Repairs and from FFNight):
  - The headline states the right Moved, Cut and Flagged counts and total. The zero cases read "Nothing to check" and "No new music to program".
  - With an Audio Cue that starts after 0:00, the Gap list, the "To check" times and the Flagged markers are in Show time (D-079).
  - There is one "To check" card per Flagged Cue, with its name, proposed time in m:ss and reason. A clean Repair has none.
  - The "To program" list has one entry per Gap, with its m:ss times.
  - The SVG timeline is present, with one band per Music Map segment (repeats give several bands from one old span), one marker per Flagged Cue, a Gap mark for each Gap, and a removed-music mark where old music is missing.
  - The Music Map, Every Cue and Cut Cues are in collapsed sections whose headings carry the right counts, and every Cue and Cut Cue is still listed with its millisecond times.
  - Every warning appears in the notice.
  - The Report still has no scripts and no external references, and includes dark-mode and print styles.
  - Existing tests (speed wording, repeats, plain language, self-contained file beside the repaired show) keep passing, adjusted only where the structure moved.
- **Stage tests:** a repair with a listener reports the four Repair stages in order, and saving reports Saving. A refused input reports nothing after the refusal. A repair without a listener behaves exactly as today.
- **Import boundaries:** the design tokens import nothing from the GUI, Qt or any format. Repair and Engine stay Qt-free (extends the existing import-boundary test).
- **GUI:** checked by hand (D-049) against the user stories, in light and dark, on macOS and Windows. The existing window smoke test keeps passing.
- **Prior art:** the existing report tests, the FFNight acceptance test, the import-boundary test and the GUI window smoke test.

## Out of Scope

- Any change to the flow, the matching or the Cue placement (D-059).
- Accessibility requirements: contrast targets, keyboard focus and shortcuts, colour-independent outcomes, reduced motion (D-077).
- Cancelling a running Repair (D-075).
- Interactivity in the Report beyond native collapse, hover titles and the CSS-only link between "To check" cards and their timeline markers (D-085) and selecting a segment by its number (D-086): no scripts, filtering, sorting, zoom or audio playback.
- An in-app timeline editor or review UI (unchanged from the MVP).
- Custom bundled fonts, a web engine, or a fully branded look that ignores the system appearance (D-060).
- Translations (English only, D-058).
- Cutting a new Release. That follows the M4 process once M5 is done.

## Further Notes

- The FFNight sample (85 Cues: 50 Moved, 29 Cut, 6 Flagged; 6 Music Map segments; 5 Gaps; 53% coverage) is the reference Report for judging the design.
- A timeline with many short segments may be crowded. The direction ticket should mock up FFNight and a busier synthetic case.
- Risk: building Qt styling from tokens can look off on one OS. Hand checks cover macOS and Windows in both appearances.
- Known trade-off (D-077): outcomes on the timeline may be told apart by colour alone.
