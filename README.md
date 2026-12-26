# AudioSequencer

Repairs a QLC+ Show's cue timeline after its music is re-edited. See `docs/SPEC.md`.

## Layout

`src/audiosequencer/`: `engine/` (format-free timing core), `showformat/` (QLC+ .qxw),
`repair/` (application service), `gui/` (PySide6), and `refusals.py` (typed, plain-language
errors). Dependencies point inward only: gui -> repair -> (showformat, engine).

## Tests

From the repo root (any checkout or worktree), with numpy, scipy, soundfile and pytest installed
(`pip install -e '.[test]'`, or use an existing environment that has them):

    python -m pytest

No install of the package is needed: pytest puts `src/` and `tests/` on the path.
Tests that need user files from `samples/` (gitignored) skip when it is absent. They look in
`$AUDIOSEQ_SAMPLES`, defaulting to `samples/` in the main checkout.
