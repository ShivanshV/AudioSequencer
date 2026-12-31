"""Make the builds' app icons from the one source drawing (M5 #31, D-072, D-084).

    python packaging/make_icons.py

Reads ``src/audiosequencer/app-icon.svg`` and writes, next to this script:

- ``icon/AudioSequencer.icns`` (macOS): 16 to 1024 px, drawn on the macOS icon grid (the rounded
  square 824 px wide on a 1024 px canvas), packed by Apple's ``iconutil``. macOS only.
- ``icon/AudioSequencer.ico`` (Windows): 16, 20, 24, 32, 40, 48, 64, 128 and 256 px, full bleed,
  each a PNG inside the .ico (read by Windows Vista and later).

Run it after changing the drawing and commit both outputs: the Release builds use the committed
files and do not run this. It needs only PySide6 (the app's own dependency; Qt's SVG image plugin
draws the PNGs) and, for the .icns, ``iconutil``, which ships with macOS.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from audiosequencer.gui.icons import app_icon_pixmap  # noqa: E402

OUT = Path(__file__).resolve().parent / "icon"
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
ICONSET = {  # iconutil's file names: point size, and @2x for the Retina copy
    "icon_16x16.png": 16, "icon_16x16@2x.png": 32, "icon_32x32.png": 32,
    "icon_32x32@2x.png": 64, "icon_128x128.png": 128, "icon_128x128@2x.png": 256,
    "icon_256x256.png": 256, "icon_256x256@2x.png": 512, "icon_512x512.png": 512,
    "icon_512x512@2x.png": 1024,
}


def png(size: int, *, macos: bool) -> bytes:
    pixmap = app_icon_pixmap(size, macos=macos)
    if pixmap.isNull() or pixmap.width() != size:
        raise RuntimeError(f"Qt could not draw the icon at {size} px (SVG image plugin missing?)")
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(buffer.data())


def ico(images: dict[int, bytes]) -> bytes:
    """An .ico of PNG images: header, one 16-byte entry per image, then the images."""
    head = struct.pack("<HHH", 0, 1, len(images))
    entries, data = b"", b""
    offset = len(head) + 16 * len(images)
    for size, image in sorted(images.items()):
        side = 0 if size >= 256 else size  # 0 means 256
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(image), offset + len(data))
        data += image
    return head + entries + data


def icns(target: Path) -> None:
    if shutil.which("iconutil") is None:
        raise SystemExit("iconutil not found: the .icns can only be made on macOS")
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "AudioSequencer.iconset"
        iconset.mkdir()
        for name, size in ICONSET.items():
            (iconset / name).write_bytes(png(size, macos=True))
        subprocess.run(["iconutil", "-c", "icns", "-o", str(target), str(iconset)], check=True)


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841  (Qt needs one)
    OUT.mkdir(exist_ok=True)
    (OUT / "AudioSequencer.ico").write_bytes(ico({s: png(s, macos=False) for s in ICO_SIZES}))
    icns(OUT / "AudioSequencer.icns")
    for name in ("AudioSequencer.icns", "AudioSequencer.ico"):
        print(OUT / name, (OUT / name).stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
