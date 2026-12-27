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
   - Drop zones for the show and the New Mix, a Show picker, a Repair button with progress, saving straight after Repair to `<show file> (repaired).qxw` in the New Mix's folder, then a short result view with Open report and Show in Finder/Explorer (D-055). Text and colours follow the system light or dark appearance.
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
