---
name: project-discovery
description: Lightweight discovery for a new project idea: rank unproven assumptions, research what can be looked up, spike the riskiest one, grill the user on the real decisions, then recommend build/change/stop and write the spec. Use when starting a project or re-validating one.
---

# Project discovery

Turns an idea into a go/no-go call and, if go, an approved spec. Only the main session talks to the user and edits `docs/`. Subagents report back; they never write project docs.

Reuses installed skills without modifying them. Step 4 uses `grill-with-docs` (grilling plus `domain-modeling`), which only the user can start: ask them to type `/grill-with-docs`.

## Inputs
The idea, its baseline rules, what is KNOWN, what is UNPROVEN, and what is out of scope. If any of these are missing, ask for them once.

## Steps

### 1. Rank the risks
List every unproven item. Score each on **impact** (does it sink the project if false?) and **uncertainty** (how likely is it false?). Order by impact first. Check cheap facts on disk first (sample files, existing work). Record the ranking in `docs/RESEARCH.md`.

### 2. Research
For anything that can be looked up, dispatch the `researcher` subagent (one question per agent, in parallel). Never ask the user a question research can answer. Write findings and sources to `docs/RESEARCH.md`, keeping facts separate from guesses.

### 3. Spike the riskiest item
- Propose a spike: question, data, method, and **explicit pass/fail criteria with numbers**.
- **Stop and get the user's approval of the criteria before running.**
- Code goes in `spikes/<name>/`. It is throwaway: never imported or copied into production code.
- Record the result (pass/fail against the approved criteria, plus surprises) in `docs/RESEARCH.md`.

### 4. Grill
Load the `grilling` skill, with one override: ask **one question at a time**, not a whole round. Each question gives:
- your recommendation,
- trade-offs,
- whether the choice is reversible (and how costly to reverse).

Decide small, reversible things yourself and record them in `docs/DECISIONS.md` as `decided-by: assistant`. Log every answer immediately.

### 5. Critic (only for costly or hard-to-reverse decisions)
Send the `critic` subagent the claim and the evidence, not your preferred answer. Put its objections and your response next to the decision in `docs/DECISIONS.md`.

### 6. Recommend
Give a **build / change / stop** recommendation with the top three reasons and remaining risks. If the user agrees to build, write `docs/SPEC.md` (users, MVP scope, requirements, architecture, milestones) and ask for approval. No application code until SPEC.md is approved.

## Doc formats
- `docs/DECISIONS.md`: `D-NNN | title | decision | reason | reversible? | status (proposed/accepted/superseded) | decided-by`, then a list of open questions.
- `docs/RESEARCH.md`: risk ranking, findings (fact vs guess, sources), and spike results.
- `docs/SPEC.md`: written only at step 6.

## Subagent note
Agents in `.claude/agents/` load at session start. If `researcher`/`critic` aren't available as agent types yet, use a general-purpose agent and pass the agent file's body as its instructions verbatim.
