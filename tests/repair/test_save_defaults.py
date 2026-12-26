"""Repair seam: where Save proposes to write the repaired show (D-028, D-020, D-032)."""
from __future__ import annotations

from test_repair_single_audio_cue import (  # noqa: F401  (fixtures)
    MAIN_SHOW, folder, new_mix, old_music, show_path)

from audiosequencer import repair


def test_default_save_path_is_in_the_new_mix_folder_named_after_the_show(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    path = repair.default_save_path(result)
    assert path == folder / "new mix" / "Show - repaired.qxw"
    saved = repair.save(result, path)
    assert saved.warnings == ()  # beside the New Mix: no relative-path warning
