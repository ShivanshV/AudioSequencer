# AudioSequencer

Repairs a QLC+ Show's cue timeline after its music is re-edited. See `docs/SPEC.md`.

## Run the app (from source, macOS and Windows)

Once, from the repo root, with Python 3.11 or newer: `pip install -e .` (installs PySide6, numpy,
scipy and soundfile). Then launch with:

    python -m audiosequencer.gui

Drop (or Open) the show file and the New Mix, pick the Show, click Repair, review the summary,
then Save. Your original show and audio files are never changed.

## Layout

`src/audiosequencer/`: `engine/` (format-free timing core), `showformat/` (QLC+ .qxw),
`repair/` (application service), `gui/` (PySide6), and `refusals.py` (typed, plain-language
errors). Dependencies point inward only: gui -> repair -> (showformat, engine).

## Tests

From the repo root (any checkout or worktree), with numpy, scipy, soundfile and pytest installed (PySide6 optional: the GUI smoke test skips
without it)
(`pip install -e '.[test]'`, or use an existing environment that has them):

    python -m pytest

No install of the package is needed: pytest puts `src/` and `tests/` on the path.
Tests that need user files from `samples/` (gitignored) skip when it is absent. They look in
`$AUDIOSEQ_SAMPLES`, defaulting to `samples/` in the main checkout.
