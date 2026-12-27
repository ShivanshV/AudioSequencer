# AudioSequencer

Repairs a QLC+ Show's cue timeline after its music is re-edited. See `docs/SPEC.md`.

## Download (macOS and Windows)

Ready-made builds will be on the [Releases page](https://github.com/ShivanshV/AudioSequencer/releases)
(milestone M4, not available yet). They are free and unsigned, so your computer warns you the
first time (D-056):

- **macOS (Apple Silicon Macs only; on an Intel Mac, install from source below):** open the
  downloaded `.dmg` and drag the app to Applications. Open it once and dismiss the warning, then go
  to System Settings → Privacy & Security, scroll down, click **Open Anyway** and enter your
  password. After that it opens normally.
- **Windows:** right-click the downloaded `.zip`, choose **Extract All**, and run
  `AudioSequencer.exe` from the extracted folder (running it from inside the zip fails). When
  "Windows protected your PC" appears, click **More info → Run anyway**. If Windows blocks it with
  no Run anyway button, Smart App Control is on and blocks all unsigned apps: install from source
  below instead.

## Install and run from source (macOS and Windows)

For developers, or until the builds are out.

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/).
2. Download this repo: `git clone https://github.com/ShivanshV/AudioSequencer.git`, or on GitHub
   click **Code → Download ZIP** and unzip it.
3. Open a terminal in the repo folder and create a virtual environment:
   - macOS: `python3 -m venv .venv` then `source .venv/bin/activate`
   - Windows: `py -m venv .venv` then `.venv\Scripts\activate`
4. Install the app and its dependencies (PySide6, numpy, scipy, soundfile): `pip install .`
5. Launch it: `python -m audiosequencer.gui`

Next time, just activate the environment (step 3's second command) and launch (step 5).

Drop (or Open) the show file and the New Mix, pick the Show and click Repair. The repaired copy is
saved straight away beside the New Mix as `<show file> (repaired).qxw`, with an HTML report next
to it. Your original show and audio files are never changed.

Developing? Use `pip install -e '.[test]'` instead, so code changes take effect without reinstalling.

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
