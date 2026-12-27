# AudioSequencer

Repairs a QLC+ Show's cue timeline after its music is re-edited. See `docs/SPEC.md`.

## Download (macOS and Windows)

Download the latest build from the [Releases page](https://github.com/ShivanshV/AudioSequencer/releases/latest).
Under **Assets**, pick the file for your computer:

| Computer | File |
|---|---|
| Mac with Apple Silicon (M1 or later), macOS 15 or newer | `AudioSequencer-<version>-macos-arm64.dmg` |
| Windows 10 or 11 (64-bit) | `AudioSequencer-<version>-windows-x64.zip` |

You don't need to install Python. The builds are free and unsigned, so the first time you open one
your computer warns you that it can't check the developer. You only have to get past this once
(D-056).

On an Intel Mac or a Mac older than macOS 15, install from source instead (below).

### macOS

1. Open the downloaded `.dmg` and drag **AudioSequencer** onto the **Applications** folder.
2. Open **AudioSequencer** from your Applications folder. macOS says it can't verify the app: click
   **Done** (or **OK**). Don't move it to the Bin.
3. Open **System Settings** and choose **Privacy & Security** in the sidebar.
4. Scroll to the bottom of the page, to the **Security** section. It says "AudioSequencer" was
   blocked to protect your Mac. Click **Open Anyway**.
5. Enter your Mac password (or use Touch ID) when asked, then click **Open Anyway** again.

From then on AudioSequencer opens normally from Applications or Launchpad. The **Open Anyway**
button only shows for about an hour after step 2, so if it's missing, open the app again and
go back to Privacy & Security.

### Windows

1. Right-click the downloaded `.zip`, choose **Extract All**, and then **Extract**.
2. Open the extracted `AudioSequencer` folder and run `AudioSequencer.exe`. It won't run from
   inside the zip.
3. When "Windows protected your PC" appears, click **More info**, then **Run anyway**.

If Windows blocks it with no **Run anyway** button, Smart App Control is on. Smart App Control
blocks all unsigned apps, so install from source instead (below).

## Install and run from source (macOS and Windows)

For developers, Intel Macs, Macs older than macOS 15, and Windows machines with Smart App Control on.

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/).
2. Download this repo: `git clone https://github.com/ShivanshV/AudioSequencer.git`, or on GitHub
   click **Code → Download ZIP** and unzip it.
3. Open a terminal in the repo folder and create a virtual environment:
   - macOS: `python3 -m venv .venv` then `source .venv/bin/activate`
   - Windows: `py -m venv .venv` then `.venv\Scripts\activate`
4. Install the app and its dependencies (PySide6, numpy, soundfile): `pip install .`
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
