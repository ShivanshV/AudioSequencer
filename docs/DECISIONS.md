# DECISIONS

## Resume here (state at 2026-12-25, later)
- **Discovery is complete. `docs/SPEC.md` is approved (D-049) and filed as GitHub issue #1 (`ready-for-agent`).** Next: M1, the engine (D-042), with tests at the Engine seam.

## Earlier state (2026-12-25)
- **Discovery steps 1–3 are done** (see `.claude/skills/project-discovery/SKILL.md`). All five unproven items are resolved or low risk: RESEARCH §1 table.
- Key evidence:
  - Spike 1 passed all 8 criteria.
  - Spike 2: 127/127 cues survived a QLC+ re-save.
  - Spike 3 repaired a real show (FFNight, Jhalak → Performance Mix). The user judged it "spot on": about 30 min to finish, against 7 h reprogramming.
- **Step 4 (grilling) is done: six rounds, D-017 to D-048, awaiting the user's confirmation of shared understanding.** ADRs written: `docs/adr/0001` (D-012), `0002` (D-041). Next: then step 6 (build/change/stop, then SPEC.md). The costly stack decision (D-041) has already been through the critic.
- ~~Next: step 4, grilling~~, which the user starts with `/grill-with-docs`. Ask one question at a time, each with a recommendation, the trade-offs, and whether it can be undone. Then step 5 (critic, only for costly decisions) and step 6 (build/change/stop, then SPEC.md).
- Planned first grilling questions, in order:
  1. Who is it for: just the user, or other designers too?
  2. What does the repaired file do with flagged and cut cues? (the spike used muted tracks, D-015)
  3. How does it reference the new mix's audio: a relative or absolute path?
  4. What form does it take: a CLI or a desktop app?
  5. Confirm D-012 (text-level edits, never re-save through QLC+).
- Don't re-read spike code to resume; RESEARCH §3 has the lessons. Spike code is throwaway.

Format: ID | decision | reason | reversible? | status | decided-by

## Process
- **D-001 | Docs live as Markdown in `docs/` in this repo.** Reason: user specified paths. Reversible: yes. Status: accepted. By: user.
- **D-002 | Use `grilling` directly, one question at a time; skip `grill-with-docs`.** Reason: `grill-with-docs` calls `domain-modeling`, which wasn't installed; the user asked for single questions. Reversible: yes. Status: superseded by D-008. By: assistant.
- **D-003 | Read the user's existing .qxw files in ~/Downloads (read-only) as evidence.** Reason: answers "cues on Show Manager?" without asking. Never modified. Reversible: n/a. Status: accepted. By: assistant.
- **D-004 | Subagents run as general-purpose agents carrying the researcher/critic brief verbatim this session.** Reason: `.claude/agents/` hadn't loaded yet when research began. The `researcher` and `critic` types are now registered; use them directly from here on. Reversible: yes. Status: superseded. By: assistant.

- **D-006 | Keep `samples/` and spike virtual environments and outputs out of git (`.gitignore`).** Reason: about 210 MB of user audio and show files; local only. Reversible: yes. Status: accepted. By: assistant.
- **D-007 | Spike 1 uses the user's sample pair (`samples/`): synthetic edits are made from the final Performance Mix, probed at the 126 real cue times in `Legends Finale.qxw`; the Jhalak → Performance Mix pair is the real-world check.** Reason: real cues and a real edit beat the Downloads files. Reversible: yes. Status: accepted. By: assistant.
- **D-008 | Use `grill-with-docs` for step 4, one question at a time.** Reason: the user installed `domain-modeling` (2026-12-23). **Note:** `grill-with-docs` is user-invoked only (`disable-model-invocation`), so the user must type `/grill-with-docs` to start it. Reversible: yes. Status: accepted, waiting on the user. By: assistant.

## Product
- **D-005 | Chasers: never change internal step timing. When a section is sped up or slowed down, scale only the timeline item (StartTime and Duration) so it matches the section in the new mix.** Reason: user decision; it avoids the shared-chaser problem (RESEARCH 2c). Reversible: yes; it can be revisited later. Status: accepted. By: user.
- **D-009 | Spike 1's pass/fail criteria (RESEARCH §3) are approved as proposed.** Status: accepted. By: user (2026-12-23).

- **D-010 | Spike 1 counts criterion 8 on the pair it was proposed for (632 s mix → 553 s cut). The Jhalak pair is reported separately as unverified.** Reason: criterion 8 assumed mostly shared material; the Jhalak pair has replaced songs, so its coverage measures the edit, not the engine. Reversible: yes. Status: accepted. By: assistant.
- **D-011 | Spike 1 verdict: PASS. Proceed to spike 2 (.qxw round trip) before a build/change/stop recommendation.** Reason: RESEARCH §3. Reversible: yes. Status: accepted. By: assistant.

- **D-012 | The repair tool writes .qxw by text-level edits of Show/Track/ShowFunction and the Audio function only. Everything else is passed through byte-for-byte, and the file is never re-saved through QLC+.** Reason: spike 2 showed a QLC+ re-save rewrote the DMX patch, paths and VC XML. Reversible: yes. Status: accepted (2026-12-24). By: user.
- **D-013 | Read the new audio's length from the file to the millisecond (not rounded) for the audio item's Duration.** Reason: QLC+ recomputes it on load (spike 2, side effect 3). Reversible: yes. Status: accepted. By: assistant.

- **D-014 | Spike 3 (end-to-end repair of FFNight) was run without separately approved pass/fail criteria.** Reason: the user asked for the test and an output directly; there's no answer key, so it is judged by the user's review plus the independent Legends Finale check. Reversible: n/a. Status: accepted. By: user request.
- **D-015 | Spike-only choice: put flagged cues on a muted "FLAGGED - review" track at proposed times, and cut cues on a muted "CUT" track at their original times.** Reason: keeps the show safe to play, keeps nothing hidden, and reuses spike 2's proven muted-track edit. Reversible: yes; the product behaviour is a grilling question. Status: superseded by D-019 for the product. By: assistant.

- **D-016 | Discovery steps 1–3 are complete. All five unproven items are resolved or low risk (RESEARCH §1); next is step 4, grilling.** Status: accepted. By: assistant.

### Grilling round 1 (2026-12-24, `/grill-with-docs`)
- **D-017 | The MVP is for the user first and other QLC+ designers later; it supports .qxw (QLC+ Show Manager) only.** Avoid choices that block sharing later (hardcoded paths, platform-only decoding). Reversible: yes. Status: accepted. By: user.
- **D-018 | Cut cues (music entirely gone) are left out of the repaired show and listed only in the report.** Reason: user decision. Reversible: yes. Status: accepted. By: user.
- **D-019 | Flagged cues go on their own muted track, at their proposed new times.** Reason: never fire unreviewed, never hidden. Reversible: yes. Status: accepted. By: user.
- **D-020 | The repaired .qxw references the New Mix by a relative path; warn when the output is not saved next to the audio.** Reason: survives moving the folder. Reversible: yes. Status: accepted. By: user.
- **D-021 | Vocabulary in `GLOSSARY.md`: Show, Cue, Old Mix, New Mix, Repair, Music Map, Gap, and three cue outcomes Moved/Cut/Flagged. Spike 3's "near_edit" folds into Flagged with a reason.** Reversible: yes. Status: accepted. By: user.

### Grilling round 2 (2026-12-24)
- **D-022 | Cut cues leave the timeline only; their Scene or Chaser stays in the file untouched.** Reversible: yes. Status: accepted. By: user.
- **D-023 | Form: a small desktop GUI app; the user drags in the show and the New Mix. Usable by other designers later.** The engine stays separate from the GUI and from the file format (CLAUDE.md). Reversible: costly (it shapes the stack). Status: accepted. By: user.
- **D-024 | The Old Mix is the file behind the audio cue on the chosen Show's timeline. The app refuses with a plain-language reason when there is no audio cue, when audio cues overlap, or when the audio file is missing. A file with several Shows is scanned on load and the user picks the Show.** Reversible: yes. Status: accepted. By: user.
- **D-025 | Add a new Audio function for the New Mix, point the timeline's audio cue at it, and keep the old Audio function unused.** Reversible: yes. Status: accepted. By: user.
- **D-026 | Gaps are reported only; nothing is added to the timeline for them.** Reversible: yes. Status: accepted. By: user.
- **D-027 | A Flagged cue that straddles an edit is trimmed at the edit point (both directions).** Reversible: yes. Status: accepted. By: user.
- **D-028 | Output goes to the New Mix's folder by default; the user names it in the GUI. Name collisions and replace prompts are left to the OS save dialog.** Reversible: yes. Status: superseded by D-055 (save step and summary). By: user.

### Grilling round 3 (2026-12-24)
- **D-029 | Several non-overlapping Audio Cues are supported: the Old Mix is their audio stitched in timeline order, with silence between them. The repaired show replaces them with one Audio Cue for the New Mix.** Refines D-024 (overlap still refuses). Reversible: yes. Status: accepted. By: user.
- **D-030 | The new Audio Cue starts at the timeline position where the (first) old Audio Cue started.** Reversible: yes. Status: accepted. By: user.
- **D-031 | Target macOS and Windows; Linux best effort.** The GUI toolkit choice is costly: researcher, then critic, then the user. Reversible: costly. Status: accepted. By: user.
- **D-032 | The save step refuses a path that is the original show or either audio file.** Reason: CLAUDE.md, originals are never modified. Reversible: yes. Status: accepted. By: user.
- **D-033 | "Cue" means a lighting item only; "Audio Cue" is the timeline item that plays music (GLOSSARY).** Reversible: yes. Status: accepted. By: user.
- **D-034 | After Repair the app shows a summary (counts; Flagged and Cut cues with times and reasons; Gaps) before saving, and saves a report next to the repaired show as `<name> - report`.** Reversible: yes. Status: superseded by D-055 (save step and summary). By: user.

### Grilling round 4 (2026-12-25)
- **D-035 | Cues outside the music. Before the first Audio Cue: keep the offset from the new Audio Cue start (Moved). After the Old Mix ends: keep the offset from the New Mix end (Moved if the old ending survives as the new ending, else Flagged). In silence between stitched Audio Cues: always Flagged, proposed from the preceding song's end.** Reason: the user can't say whether a between-song cue belongs to the song before or after it. Reversible: yes. Status: accepted. By: user.
- **D-036 | Old Mix music used more than once in the New Mix: place its Cues at every occurrence (as Moved, noted in the report).** Reversible: yes. Status: accepted. By: user.
- **D-037 | All Flagged cues go on one muted Flagged Track at their proposed times (as spike 3). The user deletes or moves the wrong ones, then unmutes the track.** Refines D-019. Reversible: yes. Status: accepted. By: user.
- **D-038 | Locked cues are moved, and every Cue in the repaired show is written unlocked, so the user re-locks after checking.** Reversible: yes. Status: accepted. By: user.
- **D-039 | Overlapping Moved cues are left as placed and listed in the report as warnings.** Reversible: yes. Status: accepted. By: user.
- **D-040 | The saved report is a single self-contained HTML file.** Reason: opens on any Mac or Windows machine with no extra app; readable by non-technical designers. Reversible: yes. Status: accepted. By: assistant.

### Grilling round 5 (2026-12-25)
- **D-041 | GUI stack: PySide6, run from source for the MVP. A packaging spike (signed macOS build plus Windows installer on clean machines, under 150 MB, no Python needed) comes before distribution. Fallback: Rust engine plus Tauri.** Reason: RESEARCH §2d plus critic; the engine stays GUI-independent, so only the thin GUI and build are at risk. Reversible: moderate. Status: PySide6 accepted; the packaging spike and signed distribution superseded by D-056. By: user.
- **D-042 | Milestones: M1 engine (format-free, tested on spike 1 cases plus both real pairs); M2 .qxw read and write (D-012, D-022 to D-039, FFNight end to end); M3 GUI from source; M4 packaging spike, then signed installers.** Reversible: yes. Status: accepted; M4 superseded by D-056. By: user.
- **D-043 | Speed changes are matched within ±10%; beyond that, music is unmatched and the report says so.** Reversible: yes. Status: accepted. By: user.
- **D-044 | Low-match warning: if less than 25% of the Old Mix is found in the New Mix, warn prominently before saving ("is this the right New Mix?"); never refuse. A fixed default, not a user control.** Reason: the user asked for a sensible general number. A wrong file should score near 0%; Jhalak, a legitimate heavy re-edit, scored about 55%. 25% separates the two with margin, and the threshold doesn't affect how cues are placed. Revisit with more real pairs. **Measured (spike 4, RESEARCH §3): wrong files score 0–1.6%, real re-edits 56.7–92.2%.** Reversible: yes. Status: accepted, measured. By: assistant (user delegated).

### Grilling round 6 (2026-12-25)
- **D-045 | Accept WAV, MP3, FLAC and OGG audio; refuse others (for example M4A/AAC) with a "convert to WAV or MP3" message.** Reason: covers the user's files; all decode without ffmpeg (RESEARCH §2a). Reversible: yes. Status: accepted. By: assistant.
- **D-046 | Beat-timed Shows are refused in the MVP with a clear message.** Reversible: yes. Status: accepted. By: user.
- **D-047 | Generalises D-005: for every function type on the timeline, only a Cue's start and duration change; nothing inside a function is ever edited.** Reversible: yes. Status: accepted. By: user.
- **D-048 | Re-repairing a show that has an unresolved Flagged Track: warn, repair anyway (its Cues treated like any others), and put new Flags on a fresh Flagged Track.** Reversible: yes. Status: accepted. By: user.

### Spec (2026-12-25)
- **D-049 | Build. `docs/SPEC.md` is approved, with two test seams: Engine (audio pair and format-free Cues → Music Map and outcomes) and Repair (show file, Show and New Mix → Repair Result and saved files).** The GUI is checked by hand. Issues are tracked in GitHub (`docs/agents/issue-tracker.md`). Reversible: yes. Status: accepted. By: user.

### Implementation (2026-12-25)
- **D-050 | The Music Map's audio features and its handling of speed changes that don't keep pitch are internal choices, judged only by the Engine acceptance criteria.** Spike 1 passed with log-mel features and resampling the Old Mix, not the chroma/CENS with key shifts that SPEC "Modules" describes. Either is allowed. Reason: tests never assert on internals (SPEC "Testing Decisions"), and the passing method should not be ruled out by wording. Reversible: yes. Status: accepted. By: main session.
- **D-051 | No librosa in tests either. Synthetic speed-with-pitch-kept cases use a test-only numpy/scipy time-stretch helper.** Reason: one dependency set for code and tests (ADR 0002). Reversible: yes. Status: accepted. By: main session.
- **D-052 | The Cue placer treats a Cue as near an Edit Point within 100 ms, and a segment as low confidence below 0.6.** The Music Map builder encodes all its low-confidence cases (poor fit, very short segments, short speed-changed segments) as confidence under 0.6. Values from spike 1. Reversible: yes. Status: accepted. By: main session.
- **D-053 | Long shows: cut the coarse matcher's peak memory by tiling and smaller dtypes, with no band limit and no hard show-length limit; out-of-memory gives a plain message.** Code review found O(n·m) peak memory (about 5 GB for a 20-minute show). A band on old-vs-new frame distance would stop the engine finding sections moved far away, which is the core feature. Reversible: yes. Status: accepted. By: main session.
- **D-054 | Keep the engine's Jhalak behaviour: no matched segments at new 195.6–204.0 s or 462.5–470.9 s, and segment 4 starting at about 208.7 s.** Onset and mel measurements against a random-position baseline show only about 1 s of real old music at 195.6–204.0 (a song's end slowing by about 5%) and two short islands at 462.5–470.9; spike 1's 0.94/1.02 fits were false or smeared. The 206.7 vs 208.7 s start is a crossfade, and a looser edge threshold creates a false match inside the 252–462 s new music. Cues there are flagged or cut for the user. Reversible: yes. Status: accepted (user, 2026-12-26). By: main session.
- **D-055 | Repair saves the repaired copy straight away as `<show file> (repaired).qxw` in the New Mix's folder, numbered `(repaired 2)`, `(repaired 3)`… if taken, never overwriting; the report goes beside it as `<name> - report.html`. No Save dialog and no summary to read first: the window shows the counts, warnings, Open report and Show in Finder/Explorer. The user renames the file later themselves (e.g. Save As in QLC+). Saving over the original show or audio is still refused (D-032).** Reason: a first-time user wants to see the file and check what is right or wrong, then use the report to find where the program went wrong. Supersedes D-028 and the summary-before-save part of D-034. Reversible: yes. Status: accepted. By: user (2026-12-26).

- **D-056 | Distribution is free and unsigned: GitHub Actions builds a macOS app and a Windows program with PyInstaller (one folder, not a single file, so Qt stays dynamically linked per ADR 0002) and attaches them to a GitHub Release. No Apple Developer ID, notarisation or Windows signing certificate. The macOS build is arm64 (Apple Silicon) only, ad-hoc signed after the build and shipped in a `.dmg`, never a plain zip: a plain zip can break the bundle's symlinks or signature, and macOS then calls the app "damaged" with no Open Anyway. The Windows build is the one-folder program in a `.zip`, which users extract before running. Users get past the OS warning once (macOS 15+: System Settings → Privacy & Security → Open Anyway; Windows SmartScreen: More info → Run anyway), and the download page says how. Running from source stays documented for developers, Intel Macs, and Windows machines with Smart App Control on (it blocks unsigned programs with no override). M4 becomes: those Release builds open and repair a show on a clean Apple Silicon Mac and a clean Windows machine after the one-time override, each under 150 MB, with no Python needed.** Reason: the user does not want to pay a yearly fee for a Developer ID, and the users are non-technical designers, for whom one "Open Anyway" is far easier than installing Python. macOS 15 removed the right-click → Open override ([Apple](https://developer.apple.com/news/?id=saqachfa)). Supersedes D-041's signed packaging spike and D-042's M4. Rust plus Tauri stays the fallback only if the build cannot be made to run on clean machines or fit under 150 MB. Reversible: yes (signing can be added later without changing the app). Status: accepted. By: user (2026-12-27).

- **D-057 | Build details for M4: the Release builds pin `PySide6-Essentials==6.11.3`, so the macOS app needs macOS 15 or later (macOS 12–14 users run from source); unused Qt parts are left out of the build; a `v*` tag creates a **draft** Release, which is published by hand after the clean-machine checks; `packaging/launcher.py --repair` is a test hook for checking builds, not a user feature.** Reason: PySide6 6.12's arm64 bindings need macOS 26 (RESEARCH, Packaging M4); D-056's Open Anyway steps already assume macOS 15+; a draft Release stops an unchecked build from reaching users. Reversible: yes (pin 6.9.3 for macOS 12+ if users need it). Status: accepted, pending #21. By: assistant.
- **D-058 | The app no longer depends on scipy: the engine resamples with its own numpy polyphase `resample_poly` (`engine/resample.py`), which matches scipy's filter, output length and alignment to within 1e-6; tests compare it against scipy, and scipy stays a test-only dependency. Windows builds also leave out `opengl32sw.dll` (software OpenGL) and Qt's `.qm` translations (the app is English only).** Reason: the first Windows CI build was 194.9 MB unpacked against the 150 MB limit (PR #23). scipy plus its OpenBLAS added about 60 MB and cannot be trimmed in parts, because `scipy.signal` loads linalg, optimize, sparse, spatial, stats and special. The macOS app went from 122 MB to 78 MB. Code review of PR #23 also clarified two rules: under D-035, the Old Mix ends where its audio ends, so if an Audio Cue's timeline Duration is longer than its file, Cues after the file's end are handled as after the Old Mix or between songs, not Cut; under D-039, the extra copies placed for repeated music (D-036) count for overlap warnings. Reversible: yes (re-add scipy). Status: accepted, pending user review on PR #23. By: assistant.

## Open questions
- ~~Did QLC+ show any error opening the spike 2 copy, and did the audio appear?~~ **Answered (2026-12-25):** no error, audio shown. Spike 2 fully passes.
- ~~Was the DMX USB interface unplugged when spike2Test was opened?~~ **Answered:** yes; plugging the adapter in before opening QLC+ is a standard step, unrelated to this tool. ~~Show machine QLC+ version?~~ **Answered:** the show runs from the user's own laptop, QLC+ 5.3.1, USB to DMX.
- ~~Is the Jhalak → Performance map right?~~ **Answered (2026-12-25):** yes; 252–462 s is new music and the 0.94/1.02 stretches are real tempo changes. **Revised (2026-12-26):** the user was unsure about the 0.94/1.02 stretches (no way to measure speed). Measurement found at most about 1.5 s of old music in each; see D-054.
- ~~Was `Legends Finale.qxw` reprogrammed because the mix changed?~~ **Answered:** yes. Song order changed and some songs were swapped, and reprogramming took **7 hours**. Recorded in RESEARCH §1.
- ~~Who besides the user would use this?~~ **Answered:** D-017.
