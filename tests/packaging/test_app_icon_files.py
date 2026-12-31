"""The builds' app icons (M5 #31): committed .icns and .ico made from the one source drawing by
packaging/make_icons.py, and wired into the PyInstaller spec."""
from __future__ import annotations

import struct
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ICON_DIR = REPO / "packaging" / "icon"


def test_the_ico_holds_every_windows_size_up_to_256_as_png():
    data = (ICON_DIR / "AudioSequencer.ico").read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind) == (0, 1)
    sizes = set()
    for i in range(count):
        width, _, _, _, _, _, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        sizes.add(width or 256)
        assert data[offset:offset + 8] == b"\x89PNG\r\n\x1a\n" and offset + length <= len(data)
    assert {16, 24, 32, 48, 256} <= sizes


def test_the_icns_holds_retina_sizes_up_to_1024():
    data = (ICON_DIR / "AudioSequencer.icns").read_bytes()
    assert data[:4] == b"icns" and struct.unpack_from(">I", data, 4)[0] == len(data)
    kinds, at = set(), 8
    while at < len(data):
        kinds.add(data[at:at + 4])
        at += struct.unpack_from(">I", data, at + 4)[0]
    assert {b"ic10", b"ic09", b"ic08", b"ic07"} <= kinds  # 1024, 512, 256, 128 px


def test_the_spec_puts_the_icons_on_the_exe_and_the_app_and_ships_the_drawing():
    spec = (REPO / "packaging" / "AudioSequencer.spec").read_text()
    assert '"AudioSequencer.icns"' in spec and '"AudioSequencer.ico"' in spec
    assert spec.count("icon=") >= 2
    assert '"app-icon.svg"' in spec
