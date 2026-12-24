# Spikes

Throwaway code that answers one discovery question each. **Never import, copy or adapt
spike code into production code** (see CLAUDE.md). Results and lessons live in
`docs/RESEARCH.md` §3; the code here is kept only as a primary source.

- `01-matching/`: can old→new mix matching place cues within ±50 ms and never be confidently wrong? `run.py` runs everything (needs `.venv`, see top of `engine.py`).
- `02-qxw-roundtrip/`: does an edited .qxw reopen in QLC+ intact? `make_copy.py`, then open in QLC+ and Save As, then `check.py <saved file>`.
- `03-e2e/`: real end-to-end repair of FFNight (Jhalak → Performance). `../01-matching/.venv/bin/python repair.py OLD NEW SHOW.qxw` writes `out/`.
