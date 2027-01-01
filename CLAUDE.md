# AudioSequencer

Companion tool that repairs a cue timeline after its music is re-edited. Baseline target: QLC+ Show Manager (.qxw). Currently in discovery: see `.claude/skills/project-discovery/SKILL.md`.

## Rules
- No application code until `docs/SPEC.md` is approved by the user. Spikes in `spikes/` are the only exception, and spike code must never be reused as production code.
- Only the main session talks to the user and edits `docs/`. Subagents (`researcher`, `critic`, `redundancy-auditor`) report back; `critic` and `redundancy-auditor` never edit files.
- Make small, reversible decisions yourself and record them in `docs/DECISIONS.md`. Ask the user about costly or hard-to-reverse ones, and run those past `critic` first.
- Don't ask the user what can be looked up; use `researcher`.
- Never modify a user's original show file or audio; work on copies.
- The timing engine must know nothing about QLC+ or any file format.
- Installed Matt Pocock skills (`.agents/skills/`) are reused, never modified.

## Docs
- `docs/SPEC.md`: users, MVP scope, requirements, architecture, milestones
- `docs/DECISIONS.md`: decisions, reasons, status, open questions
- `docs/RESEARCH.md`: findings, sources, spike results

## Agent skills

### Issue tracker

Issues live in GitHub Issues for ShivanshV/AudioSequencer, using the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
