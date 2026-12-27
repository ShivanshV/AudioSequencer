# PySide6 desktop GUI, run from source until a packaging spike passes

The app is a small desktop GUI for macOS and Windows. Other lighting designers will use it later, so it is not a CLI. We chose PySide6 (Qt for Python) because the timing engine is numeric Python (numpy) and Qt has drag-and-drop and native save dialogs built in. The MVP runs from source on the developer's laptop. Installers wait for a packaging spike: a signed, notarised macOS build and a Windows installer, tested on clean machines, under 150 MB, needing no Python. The GUI stays a thin layer over a GUI-independent engine, so swapping it is affordable.

## Considered Options

- **Rust engine + Tauri**: much smaller installer (about 5–15 MB) and cleaner signing. It is the fallback if the packaging spike fails or the build is too big. Not chosen first because there is no chroma/CENS crate, so the engine would need a hand port checked against the Python prototype.
- **Tauri or Electron with a Python sidecar**: rejected. Two runtimes, signing nested binaries, and Python's full size anyway.
- **CLI only**: rejected because the target users are non-technical designers.

## Consequences

- Keep heavy native dependencies out of the engine (for example, avoid librosa/numba) to keep packaging and signing tractable.
- PySide6 is LGPLv3: ship Qt dynamically linked (no single-file bundles) with its licence text.

## Update (2026-12-27, D-056)

Builds are unsigned: no Apple Developer ID, notarisation or Windows certificate. GitHub Actions builds the macOS app and Windows program with PyInstaller (one folder, keeping Qt dynamically linked) for a GitHub Release, and users get past the OS warning once. The spike's clean-machine, 150 MB and no-Python limits still apply, and Rust plus Tauri remains the fallback if they can't be met. Signing is no longer part of the risk. The PySide6 choice stands.
