"""Build the downloadable app (M4, D-056) on the machine it runs on.

    python packaging/build.py [--version v0.1.0]

macOS (arm64): PyInstaller one-folder ``dist/AudioSequencer.app``, ad-hoc signed, then
``dist/AudioSequencer-<version>-macos-arm64.dmg`` (a ``.dmg``, never a plain zip, which can break
the bundle's symlinks and signature). Windows: ``dist/AudioSequencer/AudioSequencer.exe`` and
``dist/AudioSequencer-<version>-windows-x64.zip``. Needs PyInstaller and the app's dependencies
in the running Python. Unsigned: no Developer ID, notarisation or Windows certificate.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / "dist"
WORK = REPO / "build" / "pyinstaller"
SPEC = REPO / "packaging" / "AudioSequencer.spec"


def archive_name(platform: str, version: str) -> str:
    if platform == "darwin":
        return f"AudioSequencer-{version}-macos-arm64.dmg"
    if platform == "win32":
        return f"AudioSequencer-{version}-windows-x64.zip"
    raise ValueError(f"no download is built for {platform}")


def pyinstaller() -> None:
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(DIST), "--workpath", str(WORK), str(SPEC)], check=True)


def sign_and_dmg(app: Path, dmg: Path) -> None:
    subprocess.run(["codesign", "--force", "--deep", "-s", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "AudioSequencer"
        stage.mkdir()
        subprocess.run(["ditto", str(app), str(stage / app.name)], check=True)  # keeps symlinks
        os.symlink("/Applications", stage / "Applications")  # drag-to-install target
        dmg.unlink(missing_ok=True)
        subprocess.run(["hdiutil", "create", "-volname", "AudioSequencer", "-srcfolder", str(stage),
                        "-format", "UDZO", "-ov", str(dmg)], check=True)


def zip_folder(folder: Path, archive: Path) -> None:
    """Zip with the folder itself at the top, so Extract All gives ``AudioSequencer\\``."""
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, Path(folder.name) / f.relative_to(folder))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default="dev", help="put in the archive name, e.g. v0.1.0")
    args = parser.parse_args(argv)
    archive = DIST / archive_name(sys.platform, args.version)
    for old in (DIST / "AudioSequencer", DIST / "AudioSequencer.app"):
        shutil.rmtree(old, ignore_errors=True)
    pyinstaller()
    if sys.platform == "darwin":
        sign_and_dmg(DIST / "AudioSequencer.app", archive)
        shutil.rmtree(DIST / "AudioSequencer", ignore_errors=True)  # the .app holds the folder
    else:
        zip_folder(DIST / "AudioSequencer", archive)
    print(archive)
    return 0


if __name__ == "__main__":
    sys.exit(main())
