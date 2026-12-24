# DECISIONS

## Resume here (state at 2026-12-23)
- **Discovery steps 1–3 are done** (see `.claude/skills/project-discovery/SKILL.md`). All five unproven items are resolved or low risk: RESEARCH §1 table.
- Key evidence:
  - Spike 1 passed all 8 criteria.
  - Spike 2: 127/127 cues survived a QLC+ re-save.
  - Spike 3 repaired a real show (FFNight, Jhalak → Performance Mix). The user judged it "spot on": about 30 min to finish, against 7 h reprogramming.
- **Next: step 4, grilling**, which the user starts with `/grill-with-docs`. Ask one question at a time, each with a recommendation, the trade-offs, and whether it can be undone. Then step 5 (critic, only for costly decisions) and step 6 (build/change/stop, then SPEC.md).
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

- **D-012 | The repair tool writes .qxw by text-level edits of Show/Track/ShowFunction and the Audio function only. Everything else is passed through byte-for-byte, and the file is never re-saved through QLC+.** Reason: spike 2 showed a QLC+ re-save rewrote the DMX patch, paths and VC XML. Reversible: yes. Status: proposed. By: assistant.
- **D-013 | Read the new audio's length from the file to the millisecond (not rounded) for the audio item's Duration.** Reason: QLC+ recomputes it on load (spike 2, side effect 3). Reversible: yes. Status: accepted. By: assistant.

- **D-014 | Spike 3 (end-to-end repair of FFNight) was run without separately approved pass/fail criteria.** Reason: the user asked for the test and an output directly; there's no answer key, so it is judged by the user's review plus the independent Legends Finale check. Reversible: n/a. Status: accepted. By: user request.
- **D-015 | Spike-only choice: put flagged cues on a muted "FLAGGED - review" track at proposed times, and cut cues on a muted "CUT" track at their original times.** Reason: keeps the show safe to play, keeps nothing hidden, and reuses spike 2's proven muted-track edit. Reversible: yes; the product behaviour is a grilling question. Status: accepted for the spike. By: assistant.

- **D-016 | Discovery steps 1–3 are complete. All five unproven items are resolved or low risk (RESEARCH §1); next is step 4, grilling.** Status: accepted. By: assistant.

## Open questions
- Did QLC+ show any error or warning when opening the spike 2 copy, and did the new audio appear on the timeline? (spike 2 criteria 1 and 4)
- Was the DMX USB interface unplugged when spike2Test was opened? Which QLC+ version runs on the show machine?
- How should the repaired .qxw reference the new mix: a relative path (file saved next to the mix), or an absolute path? (grilling)
- Is the Jhalak → Performance map right? Specifically: is new 252–462 s genuinely new material, and are the r 0.94 and r 1.02 short segments real tempo changes? (only the user knows)
- What should the repaired .qxw do with flagged cues: leave them in place, move them to a muted "FLAGGED" track, or leave them out and list them only? (grilling)
- ~~Was `Legends Finale.qxw` reprogrammed because the mix changed?~~ **Answered:** yes. Song order changed and some songs were swapped, and reprogramming took **7 hours**. Recorded in RESEARCH §1.
- Who besides the user would use this? (decides whether "market" risk matters at all)
