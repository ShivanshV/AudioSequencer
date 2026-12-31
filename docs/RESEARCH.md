# RESEARCH

## 1. Risk ranking (2026-12-23)

Ranked by how badly each could sink the project if false (impact), then by how likely it is to be false (uncertainty).

| # | Unproven item | Impact if false | Uncertainty | Status |
|---|---|---|---|---|
| 1 | Matching works with repeated, moved and sped-up sections | **Fatal**: no engine means no product, in any editor | **Low** | **Spikes 1 and 3 passed.** Speed changes without pitch preservation are marginal (0.48%) |
| 2 | No existing tool already does this | High for a product; low for personal use | Medium-low | No direct competitor found (§2b) |
| 3 | Mixes change often enough after programming to matter | High (no pain means no use) | **Low** | **Answered for this user:** about 10 mix revisions in 11 weeks; a reprogram cost 7 h, a repair about 30 min (spike 3). Unproven beyond this user |
| 4 | A .qxw can be edited and reopened without breaking the show | Medium: fatal for the baseline, but the engine survives for other editors | **Low** | **Spike 2: 127/127 items survived.** The user reviewed the spike 3 repaired file in QLC+ 5.3.1 |
| 5 | My cues are on a Show Manager timeline | Fatal for the baseline | **Resolved: true** | Done |

### Local evidence (facts, from the user's files, read-only)
- `~/Downloads/FFNight.qxw`, `RohitMostRecentSemiFinalized.qxw`, `Legends Finale.qxw` and `First_Light_Draft*.qxw` are QLC+ 5.x workspaces (5.1.0 or 5.2.1) with one Show each and **85 to 126 ShowFunction items** across 5 tracks. Cues are Scenes and Chasers on the Show Manager timeline. **Item 5 is true.**
- `FFNight.qxw` holds **9 Audio functions**, and `RohitMostRecentSemiFinalized.qxw` holds 10. They are successive versions of one mix: `setcompilationdraft.mp3` (Jan 27), `Raftaar Compilation (mp3cut.net).mp3` (Feb 12), the v5 trims, `New Comp.mp3`, `UTDRaftaar_PerformanceMix_2026.mp3` (Apr 13, 632.2 s), and `... (mp3cut.net).mp3` (Apr 14, 553.2 s). That is roughly **10 mix revisions in 11 weeks on one show, including a 79 s cut the day before the latest show file.** This strongly supports item 3 for this user.
- `Legends Finale.qxw` (126 cues, on the 553 s cut) shares **no scene names** with `FFNight.qxw`. **User confirmed (2026-12-23): it was reprogrammed from scratch because the mix changed (songs reordered, some replaced), and that took 7 hours.** This is the clearest cost of the problem so far.
- Filenames show edits made in simple web trimmers (mp3cut.net, AudioTrimmer.com) as well as fresh exports.

## 2. Findings

### 2a. Alignment method (risk 1), from the researcher on 2026-12-23
**Answer:** a two-stage approach in plain Python.
1. Build a chroma/CENS cross-similarity matrix between the old and new mix, enhanced along diagonals at several slopes. Each diagonal stripe is a candidate segment: old start, new start, slope (= speed ratio) and score.
2. Run a dynamic program along the new mix that picks one consistent set of segments, rewarding continuity and penalising jumps. Uncovered new time is "inserted"; uncovered old time is "cut".
3. Refine each chosen segment by cross-correlating onset envelopes or samples in windows of about 2 s, then fitting `new = a·old + b`. The residual gives confidence.

**Facts (sourced)**
- Plain DTW is monotonic, so it can't represent reordering, and it smears cuts and inserts into fake warps. JumpDTW needs block boundaries known in advance and isn't robust otherwise. [Fremerey/Müller/Clausen, ISMIR 2010](https://www.audiolabs-erlangen.com/content/05_fau/professor/00_mueller/03_publications/2010_FremereyMuellerClausen_PartialSync_ISMIR.pdf), [arXiv 2007.14580](https://arxiv.org/abs/2007.14580v1)
- Panako fingerprinting reports offset plus time-stretch and pitch-shift factors and handles about ±10% (better in 2.0), but it is Java-only and its timing is coarse. [ISMIR 2014](https://archives.ismir.net/ismir2014/paper/000122.pdf), [ISMIR 2021 LBD](https://archives.ismir.net/ismir2021/latebreaking/000039.pdf), [GitHub](https://github.com/JorenSix/Panako)
- synctoolbox: multiscale DTW plus a high-resolution onset layer, usable for refining within a segment. [GitHub](https://github.com/groupmm/synctoolbox)
- soundfile ≥ 0.11 with libsndfile ≥ 1.1 can decode MP3 without ffmpeg. [PyPI](https://pypi.org/project/soundfile/0.11.0/)

**Guesses (unverified)**
- mp3cut-style trimmers cut on MP3 frame boundaries (about 26 ms) without re-encoding, so most segments should be near-identical audio and cross-correlation should do far better than ±50 ms.
- A speed change without pitch preservation shifts chroma; search the 12 circular shifts or use the diagonal slope.
- Identical repeats: prefer the order-preserving, maximum-continuity choice, and flag near-ties. The cue timing is the same either way; which cues are cut is the ambiguous part.

**Failure modes to test:** a deleted repeated chorus, swapped sections, an inserted section, speed changes of 3–8% with and without pitch preservation, crossfaded edits, segments under 4 s, drum loops and silence, a re-encode, a loudness change.

**Confidence:** medium-high on the approach; medium on reaching ±50 ms through crossfades and on sections sped up without pitch preservation.

### 2b. Prior art and demand (risks 2 and 3), from the researcher on 2026-12-23
**Answer:** no tool found, in lighting or post-production, that compares an old mix with a new mix and automatically retimes a cue timeline. The closest are film "reconform" tools aimed at Pro Tools, and subtitle resync tools that align by audio. Public evidence of demand is thin: people mostly work around the problem.

**Facts (sourced)**
- *Lighting: manual tools only.*
  - Avolites and grandMA3 move or cut timecode events by hand ([Avolites](https://app.getmxu.com/lessons/timecode-in-avolites), [grandMA3](https://help.malighting.com/grandMA3/2.0/HTML/timecode_time_ranges_events.html)).
  - Lightbuddy keeps cues relative to a song block, which handles a moved song but not edits inside it ([docs](https://www.lightbuddy.co.uk/docs/cue-lists/)).
  - SoundSwitch generates new scripts from the audio rather than carrying hand-made cues over ([notes](https://support.inmusicstore.com/en/support/solutions/articles/69000843903-what-s-new-in-soundswitch-2-8)).
  - QLC+ has no such feature ([forum](https://forum.qlcplus.org/viewtopic.php?p=58363)).
- *Holiday sequencers.*
  - Light-O-Rama's advice for a changed song is to make a new sequence and copy the effects over ([forum](https://forums.lightorama.com/topic/41433-change-song-without-losing-sequence/)).
  - xLights users fall back on "paste by time" and "stretch to fit" ([thread](https://auschristmaslighting.com/threads/sequencing-waveform-out-of-sync.14136/)).
  - Vixen can offset marks ([docs](https://www.vixenlights.com/docs/usage/sequencer/sequencer-basics/marks/)).
- *Post-production.*
  - Conformalizer and EdiLoad build change lists from EDLs, XML or cutlists ([Conformalizer](https://www.production-expert.com/home-page/2016/11/25/exclusive-conformalizer-41-video-compare-feature-tested), [EdiLoad](https://www.production-expert.com/home-page/2015/3/17/sounds-in-sync-announce-update-to-ediload-v3)).
  - Matchbox (now in Pro Tools 2025.6) can reportedly compare guide audio or video and output change markers. It is the closest audio-comparing product, but it is for film reconform ([article](https://www.production-expert.com/home-page/2020/8/13/the-cargo-cult-matchbox-a-new-change-and-reconform-management-system-for-post-production)).
- *Analogue in another domain.* alass and ffsubsync align subtitles to audio piecewise, but handle neither repeats nor tempo changes ([alass](https://github.com/kaegi/alass), [ffsubsync](https://github.com/smacke/ffsubsync)).

**Premiere notes (later phase only)**
- Premiere imports and exports OTIO ([Adobe](https://community.adobe.com/announcements-732/now-released-otio-import-and-export-311699)), and OTIO has FCP XML and EDL adapters ([docs](https://opentimelineio.readthedocs.io/en/v0.15/tutorials/adapters.html)).
- An OTIO adapter is the natural route. Avoid `.prproj`, which is undocumented.

**Guesses**
- Matchbox's audio mode probably detects where things changed rather than producing a precise time map with tempo scaling.
- Depence, ShowCockpit, Onyx and ChamSys weren't verified in detail.

**Confidence:** medium-high that lighting has no equivalent; medium for post-production. Demand outside this user is weakly evidenced; Reddit and the xLights groups weren't searched.

### 2c. QLC+ .qxw format (risk 4), from the researcher on 2026-12-23
**Answer:** very likely editable. Timeline items are plain XML with integer millisecond times. There are no checksums and no ordering or overlap checks on load. The danger is that **bad references are dropped silently**. Speed changes also need chaser step timing handled. Reopening an edited file in QLC+ hasn't been tested yet.

**Facts (sourced: QLC+ source, identical load code in the 4.14.3, 5.1.0 and 5.2.1 tags)**
- `<Function Type="Show"><TimeDivision/><Track ID Name isMute><ShowFunction ID=funcId StartTime=ms Duration=ms Color [Locked]/></Track>`.
  - Values are parsed with `toUInt()`, so they must be non-negative integers (`engine/src/showfunction.cpp` around lines 163-187, `track.cpp` around lines 209-280).
- Item order doesn't matter: ShowRunner sorts by start time (`showrunner.cpp`).
- Overlaps load fine: the loader doesn't check them, only the GUI blocks them.
- **A ShowFunction or chaser step that points at a missing function is removed silently on load** (`Track::postLoad`, `Chaser::postLoad`). The tool must check references itself.
- A Duration of 0 or a missing Duration falls back to the function's own length.
- **Chasers keep their own clock.**
  - Steps are saved as `<Step FadeIn Hold FadeOut>`, with `SpeedModes` set to Common, PerStep or Default.
  - Scaling only the timeline item doesn't speed up the steps inside it.
  - Local examples: FFNight chaser 12 uses PerStep at 1000 ms and loops; Legends chaser 14 uses Common at 100 ms.
- Audio functions save only the source path, with no trim or offset. Their Duration is recalculated from the file on load.
- Beat-based tempo (`TempoType`) isn't used in the user's files. If it appears, the tool should flag it.
- `Legends Finale.qxw` was saved by **QLC+ 5.2.1**; the others by 5.1.0.
- Demand: in a 2018 forum post a user said "any timing change in show audio requires each and every sequence on the show timeline to be re-timed individually". The maintainer offered only multi-select ([forum](https://forum.qlcplus.org/viewtopic.php?p=53836)).

**Guesses**
- Rewriting only these attributes, while keeping the DOCTYPE, should reopen cleanly.
- Scaling a chaser's internal timing is safe only if nothing else uses that chaser (the Virtual Console, a Collection, another show). Otherwise it needs cloning.

**Local fact:** QLC+ is installed at `/Applications/QLC+.app`, so reopening can be tested for real.

### Risk ranking update
- Risk 4 has dropped to **low** on format, pending a real reopen test.
- New design question: **what to do with chasers' internal timing when a section is sped up.**
- Risk 2: no direct competitor found.
- Risk 3: confirmed for this user, unproven beyond them.
- **Risk 1 remains the one to spike.**

## 3. Spike results

### Spike 1: matching (`spikes/01-matching/`)
**Question:** given an old and a new mix, can we map every old moment to the new mix accurately enough for lighting, and never place a cue wrongly without a flag?

**Data**
- *Synthetic edits with a known answer*, made from `samples/UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav` (553.2 s, 48 kHz). Each case has one edit type:
  - a cut
  - two sections swapped
  - 8 s of new audio inserted
  - one copy of a repeated chorus deleted (the repeat built in so the answer is known)
  - sped up 5% keeping the pitch
  - sped up 5% without keeping the pitch
  - a crossfaded edit point
  - a section under 4 s moved
  - all of the above combined
- *Probe points:* the 126 real cue start and end times in `samples/Legends Finale.qxw`, plus a probe every 250 ms.
- *Real pair:* `samples/Raftaar Jhalak Backdrop.wav` (542.7 s) against the Performance Mix (553.2 s). Songs were reordered and some replaced. There is no known answer, so this is a sanity check only.

**Approved pass criteria (D-009), all must hold across the synthetic set:**
1. At least 95% of unflagged cues land within ±50 ms of the right time.
2. No unflagged cue is more than 200 ms off.
3. 100% of cues in cut sections are flagged as cut.
4. At least 90% of inserted seconds are reported as gaps.
5. The speed ratio is measured within ±0.5%.
6. In the deleted-repeat case, every cue is either correct or flagged.
7. No more than 10% of unambiguous cues are flagged.
8. Real pair: at least 95% of the new mix is matched, in under 60 s on this Mac.

**Outcome rules**
- **Fail:** criterion 2 or 3 is broken, or criterion 1 comes in below 85%.
- **Partial:** only criteria 4, 5, 7 or 8 miss, which points to a narrower MVP.

**Result (2026-12-23): PASS** on all 8 criteria, with the caveats below. Ten iterations of the engine were run; the final numbers are from `spikes/01-matching/out/results.json`.

| Criterion | Target | Result |
|---|---|---|
| 1. Unflagged cues within ±50 ms | ≥ 95% | **100%** of 1,060 unflagged cue checks across 11 cases. p95 error 6.8 ms, max 7.0 ms. Point probes: max 15.5 ms |
| 2. Unflagged cues > 200 ms off | 0 | **0** (cues and 25,000+ point probes) |
| 3. Cues in cut sections flagged | 100% | **100%** in every case |
| 4. Inserted seconds reported as gaps | ≥ 90% | **99.9%** (insert, combined) |
| 5. Speed ratio error | ≤ 0.5% | pitch-preserved 0.0002%; combined 0.015%; **not pitch-preserved 0.48% (marginal)** |
| 6. Deleted-repeat case: correct or flagged | no unflagged errors | **pass in both directions** (answer key in both orders, same audio) |
| 7. Clear cues flagged | ≤ 10% | **2.7% mean**. Worst case: combined 10.6%; not pitch-preserved 9.0% |
| 8. Real pair ≥ 95% matched, < 60 s | | **100% matched, 10.2 s** (`UTDRaftaar_PerformanceMix_2026.mp3`, 632 s → its mp3cut version, 553 s: one segment, old 46.81 s → new 0, residual 3.1 ms) |

Each pair takes 8–10 s on this Mac (12 cores, 24 GB).

**What had to change from the first design (these lessons will feed the spec)**
1. A run in the path can hide a speed change. The engine must split runs where the slope changes and fit old = r·new + b per piece, not trust the speed variant's nominal ratio.
2. Coarse edges overshoot by up to the smoothing length (about 1.5 s). Fine edge refinement must search outward into neighbouring gaps, against a "displaced map" baseline.
3. Spurious short matches (for example reversed audio) are rejected by the fine stage. Treat a segment with less than 30% fine-window agreement as unmatched, never as a weak match.
4. **The repeat ambiguity check has to run at fine resolution.** The coarse frame-level check missed a 50 s identical repeat because of a third-of-a-frame phase offset. The final check runs at every segment edge: it nominates other old locations from the coarse matrix, then walks inward at 11.6 ms resolution while the alternative matches as well. Proven by running the deleted-repeat case with the answer key both ways.
5. Short (< 4 s) segments with a speed change are marked low confidence.

**Real pair 2: `Raftaar Jhalak Backdrop.wav` → Performance Mix** (songs reordered or replaced; no answer key)
- 55.7% of the new mix matched, in 9.1 s. Seven solid segments show the reordering clearly:

  | new | old |
  |---|---|
  | 13–61 | 13–61 |
  | 64–117 | 196–249 |
  | 131–186 | 311–366 |
  | 207–252 | 73–118 |
  | 476–553 | 462–539 |

  Several shorter segments are also matched, a few at odd speeds (0.94, 1.02).
- Unmatched in the new mix: 0–13, 61–64, 118–131, 204–207, **252–462 (210 s)** and 471–473.
- **Diagnostic (`diag_gaps.py`, `diag_where.py`):** the unmatched blocks were searched again with chroma CENS, 12 key shifts and speeds 0.80–1.20. Their best matches land at random old positions, keys and speeds (mostly at the search limit), with no forward-moving diagonal. An unrelated song scores nearly as high. There's no evidence of a missed match. *Guess:* the 252–462 s stretch is genuinely new material, which fits the user's account. **Not verified; needs the user's confirmation.**
- Unverified short segments at odd speeds: new 195.6–204.0 (r 0.94) and 462.5–470.9 (r 1.02), each over 4 s, so not marked low confidence. They could be DJ tempo transitions or false matches.

**Caveats**
- **The thresholds were tuned against these same synthetic cases**, so there is a risk of overfitting. Only the two real pairs were held out, and only the 632→553 pair has a known answer.
- Synthetic edits are sample-exact and use identical audio. There are no re-encodes, DAW effects or loudness changes yet, though the real pairs suggest the first two are fine.
- Cue probes come from one show. The speed tests use one ratio per mode (5% and 4%), and the search grid covers ±8% only.
- Spike code is throwaway (CLAUDE.md). The lessons carry over, not the code.

### Spike 2: .qxw round trip (`spikes/02-qxw-roundtrip/`)
`make_copy.py` writes an edited **copy** to `spikes/02-qxw-roundtrip/out/`. It exercises every edit a repair would make:
- the audio source replaced with the new mix, and the audio item's duration changed
- Track 2 items shifted by +1234 ms
- 10 Track 3 items scaled by 1/1.05
- 3 Track 4 items moved to a new muted `FLAGGED - AudioSequencer` track, including one deliberate overlap

The copy is valid XML: 127 items, 95 functions and 105 chaser steps are all present, and the original's sha256 is unchanged. `check.py` compares a file re-saved by QLC+ against `out/expected.json`.

**Proposed pass criteria** (awaiting approval)
1. QLC+ 5.2.1 opens the copy with no error.
2. After Save As, all 127 items match exactly (track, function, start, duration).
3. No functions or chaser steps are dropped.
4. The timeline shows the new audio at 553 s.
5. The original is byte-identical afterwards.

Spike 2 fails if criterion 1, 2, 3 or 5 fails.

**Result (2026-12-23): PASS on criteria 2, 3 and 5. Criteria 1 and 4 await the user's confirmation** (no error dialog; the audio shows on the timeline). The user opened the copy in **QLC+ 5.3.1**, not 5.2.1 as assumed, and saved it as `out/spike2Test.qxw`.
- All 127 items came back exactly: track, function, start and duration. This includes the muted FLAGGED track and the deliberate overlap.
- 95 functions and 105 chaser steps are present. The original's sha256 is unchanged.
- The user saw Track 2 cues land late from about 120 s. That is the deliberate +1234 ms test edit (the first Track 2 item after 100 s moved from 122.672 s to 123.906 s), not a fault.

**Side effects of re-saving in QLC+ (none caused by our edits)**
1. **The DMX output patch was lost.** `<Output Plugin="DMX USB" UID="FT232R…">` plus `UniverseChannels=60` became `UID="None"`. *Guess:* the interface wasn't connected when the file was opened.
2. **The audio path became absolute.** `../../../samples/…wav` became `/Users/…/samples/…wav`, so the show breaks if the folder moves.
3. QLC+ recomputed the audio function's Duration from the file (553240 → 553236 ms). The timeline item kept 553240.
4. The file's version stamp is now 5.3.1. Whether 5.2.1 still opens it is untested.
5. Virtual Console XML was re-serialised: Frame `ID` attributes were dropped and a CueList moved within its frame. The CueList points at chaser 4294967295 (none), which was already true in the original.

### Spike 3: end-to-end repair of a real show (`spikes/03-e2e/`)
**Input:**
- old mix: `samples/Raftaar Jhalak Backdrop.wav`
- new mix: `samples/UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav`
- show: `samples/FFNight.qxw` (show "RaftaarV8": 85 cues on Tracks 2–4, audio on Track 5; saved by QLC+ 5.3.1)

Run at the user's request, 2026-12-23. **No answer key exists.**

**Output (`spikes/03-e2e/out/`)**
- `FFNight - repaired.qxw` is a copy. The audio item now points to a new Audio function (ID 71) for the new mix, using a relative path; the old Audio function is kept.
- Flagged cues go on two new muted tracks:
  - `FLAGGED - review (proposed new times)`
  - `CUT - music removed (original times)`
- `report.md` holds the music map, the gaps and the flagged list; `cues.csv` holds every cue.
- Only the timeline and that one Audio function differ from the original (checked by diff). The DMX patch is preserved, and the original's sha256 is unchanged.

**Results**
- Alignment took 10 s. Of 85 cues:
  - **49 moved**
  - **32 cut** (their music isn't in the new mix)
  - **2 cross an edit point** and **2 sit near one**: proposed times, flagged
- Gaps (new music) in the new mix: 0–13.2, 60.8–64.3, 118.0–130.7, 204.0–206.7, **251.7–462.5** and 470.9–473.1 s.
- **Audio agreement at moved cues:** median 0.94, minimum 0.61 (onset correlation, 2 s window centred on the cue, best within ±15 ms).
  - The first version of this check used a window that started at the cue and no lag tolerance. It showed 6 cues below 0.6, but each rose to 0.89–0.94 with a 10 ms shift. That was an artifact of the check, not timing error.
- **Independent check against the user's own programming:** `Legends Finale.qxw` was programmed by hand on the new mix. Of the 49 moved cues, **61% land within ±100 ms of a Legends Finale cue (37% within ±50 ms)**. Chance is 6% (4%): the mean over 200 random ±20 s shifts, best shift 14%. This is strong evidence that the moved cues sit on the right musical moments.

**Engine and writer lessons**
- A cue that starts just before a matched section (for example 13.170 s against a section starting at 13.27 s) used to come out as "cut". It is now "near_edit" with a proposed time.
- Spike-only choice: flagged and cut cues go on muted tracks. The product behaviour is still to be decided in grilling.

**User review (2026-12-23):** the moved cues "look pretty spot on". Finishing the show from the repaired copy would take **about 30 minutes**, against **7 hours** to reprogram from scratch. The user's estimate excludes programming the genuinely new music (the 211 s gap), which has to be done either way.

**Verdict: PASS.** The core value is demonstrated on a real show with a real re-edit that included reordering and replaced songs.

### 2d. Desktop GUI stack (D-031), from the researcher on 2026-12-24
**Ranking:**
1. **PySide6 + Briefcase.** Keeps the Python engine, and Qt has drag-and-drop and a native Save dialog. Expected download about 60–90 MB (a guess, not measured).
2. **Rust engine + Tauri.** Installer about 5–15 MB, but there's no chroma/CENS crate, so the engine has to be hand-ported and checked against the Python prototype.
3. **Tauri + Python sidecar.** Two runtimes and nested signing.
4. **Electron + Python sidecar.** Largest, with the most to maintain.

**Facts:**
- soundfile wheels bundle libsndfile with MP3 support ([PyPI](https://pypi.org/project/soundfile/)).
- Notarising PyInstaller output and universal2 builds has reported failures ([Apple forum 769701](https://developer.apple.com/forums/thread/769701)).
- EV certificates no longer bypass SmartScreen, so plan on Azure Artifact Signing ([MS Learn](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation)).
- Symphonia decodes MP3 in pure Rust under MPL-2.0 ([GitHub](https://github.com/pdeljanov/Symphonia)).
- PySide6 is LGPLv3: keep Qt dynamically linked (no onefile).

**Open:** a one-hour packaging spike (signed, notarised build of numpy + scipy + PySide6 on macOS arm64) would settle the main risk. Confidence: medium-high on the ranking, medium on sizes.

**Critic on the stack claim (2026-12-24): holds with conditions.**
- "Keeping the engine" isn't a real advantage, because the engine is rewritten anyway (CLAUDE.md). Python keeps the language and numpy, and the spike can serve as a test reference for any port.
- No evidence yet that Briefcase notarises numpy/scipy, builds for Intel or universal2, or produces a Windows MSI. Sizes are guesses.
- Windows signing (SmartScreen; Azure Artifact Signing may be limited for individual developers) applies to every stack, so it doesn't decide the choice. Still a release blocker to check.
- Packaging could be deferred: the first user can run it from source. The GUI is swappable because the engine is GUI-independent.

**Fact (grep of `spikes/`):** the spikes import `librosa`, `scipy.signal.resample_poly`, `soundfile` and `numpy`. librosa pulls in numba/llvmlite, which is heavy and harder to sign. *Guess:* a production engine could drop librosa (hand-written chroma/CENS on numpy) and probably scipy too.

**Packaging spike proposal:** a signed, notarised macOS build (arm64 plus Intel or universal2) and a Windows MSI of a minimal PySide6 + numpy + soundfile app, on clean machines, with measured sizes. Pass: both install without Python and the macOS build passes notarisation; size under 150 MB.

### Spike 4: wrong-pair check for the low-match warning (`spikes/04-wrong-pairs/`, 2026-12-25)
**Question:** what share of the Old Mix does the engine "find" when the New Mix is the wrong file? This sets D-044's threshold.

**Method:** the spike 1 engine was run unchanged on two real pairs and six unrelated pairs, using the user's audio in `samples/` and `~/Downloads`, read only. Each pair took 4–10 s.

| Pair | Old Mix found | Matched segments (longest) |
|---|---|---|
| Real: Jhalak → Performance (heavy re-edit) | **56.7%** | 10 (77 s) |
| Real: Performance 632 s → mp3cut 553 s (trim) | **92.2%** | 1 (553 s) |
| Wrong: Performance → Oh Wonder | 1.6% | 3 (7.4 s) |
| Wrong: Performance → Migos | 0.0% | 0 |
| Wrong: Performance → Flight's Booked | 0.0% | 0 |
| Wrong: Jhalak → LONGS4U | 0.0% | 0 |
| Wrong: Oh Wonder → Performance | 1.3% | 1 (3.4 s) |
| Wrong: Migos → Jhalak | 0.0% | 0 |

**Result:**
- Wrong files score at most 1.6% and leave only short stray segments.
- Real re-edits score at least 56.7%.
- **25% sits far from both, so D-044 stands.**

**Caveats:**
- These are only 6 wrong pairs, all unrelated songs.
- The likeliest real mistake, picking the wrong *revision* of the same mix, scores high. That is correct, because it is a re-edit, and only the user can catch it. The summary should show the New Mix's file name.
- The engine loaded the 632 s MP3 as 600.0 s long. A decode-length quirk to check in M1 (MP3 length from soundfile against the true length).

### Packaging (M4, #19 and #20, 2026-12-27)

Built locally on an Apple Silicon Mac from a fresh environment with `packaging/requirements-build.txt` (`python packaging/build.py`).
- **macOS:** the one-folder `.app` is 121.6 MiB unpacked and the `.dmg` is 52.2 MiB, so it is under the 150 MB limit. It is ad-hoc signed, and the signature checks out from a read-only mount of the `.dmg`. Only system libraries are linked. The bundled program repaired the test show with no Python environment (`--repair` hook in `packaging/launcher.py`), and the window opened and stayed open.
- **PySide6 sets the minimum macOS.** The arm64 bindings in PySide6 6.12.x need macOS 26, even though the wheel is tagged for macOS 14. 6.11.x needs macOS 15, and 6.9.3 is the last release that runs on macOS 12. The builds pin `PySide6-Essentials==6.11.3` (D-057). Running from source is unaffected.
- **Left out of the build:** QtPdf, QtQml, QtQuick, QtVirtualKeyboard, QtNetwork, QtOpenGL and their plugins. QtDBus and QtSvg stay because other Qt parts link to them. `unittest` and `pydoc` stay because numpy and scipy import them at start-up.
- **Tests:** `tests/packaging/` checks against a real build: size, Qt shipped as separate libraries (LGPL, ADR 0002), no unused Qt parts, no library needing macOS newer than 15, a repair that lands the Cues where expected, and that the window opens.
- **After dropping scipy, software OpenGL and Qt translations (D-058):** the macOS `.app` is 78 MB and the `.dmg` 35 MB. The first Windows CI build was 194.9 MB unpacked (its zip passed); after the trims, the Windows build passes every packaging test in CI (run 52179505860), including the under-150 MB unpacked check, and its `.zip` is 38 MiB. The macOS `.dmg` built in CI is 32 MiB.
- **Not yet verified:** the Windows build's final size, the workflow's first run, and the by-hand checks on clean machines (#21). Whether to ship PyInstaller builds or fall back to Tauri is decided in #22.

### Opening a .qxw in QLC+ from the app (2026-12-30, researcher)
Asked for the "Open in QLC+" idea from the M5 design critique. Read from QLC+ master (b31d589); not yet run on a real install.
- **File type:** QLC+ claims `.qxw` on all three systems: macOS `CFBundleDocumentTypes` in `platforms/macos/Info.plist` and `Info.plist.qmlui`; Windows installers write `.qxw` → `qlcplus.exe --open "%1"` (v5: an optional, ticked-by-default installer section, added 2025-11-04); Linux MIME type `application/x-qlc-workspace` with `Exec=qlcplus --open %f`.
- **No single-instance logic** anywhere (no QLocalServer or SingleApplication).
- **Windows and Linux:** opening a file starts a second QLC+ process that loads it; the running one and its unsaved work are untouched (likely contention for DMX and audio devices).
- **macOS, 4.x:** no `QFileOpenEvent` handling, so a Finder open is dropped (empty workspace, or a running QLC+ just comes forward).
- **macOS, 5.3.0+:** `qmlui/app.cpp` handles `QEvent::FileOpen` by calling `loadWorkspace()`, which calls `clearDocument()` without checking for unsaved changes (only Quit checks). Added in commit 11d7fb8f (2026-09-13), after 5.2.2. **A running QLC+ 5.3.x silently loses its unsaved workspace.** The user's show machine is a Mac on 5.3.1.
- Sources: https://github.com/mcallegari/qlcplus (files above), https://forum.qlcplus.org/viewtopic.php?p=67645, https://forum.qlcplus.org/viewtopic.php?p=61446
- **Confirmed by the user (2026-12-30, QLC+ 5.3.1, macOS):** File › Open inside QLC+ asks to save unsaved changes; opening a file from Finder skips the prompt and the unsaved changes are lost. Led to D-083.
