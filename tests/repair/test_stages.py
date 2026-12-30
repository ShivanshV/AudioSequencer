"""Repair seam, stage listener (#26, D-065): a Repair reports named stages in order, so the
window can show which one is under way instead of an endless spinner.

Same fixture as test_repair_single_audio_cue.
"""
from __future__ import annotations

import pytest
from test_repair_single_audio_cue import (  # noqa: F401  (fixtures)
    MAIN_SHOW, corrupt_new_mix, folder, missing_new_mix, missing_old_mix, new_mix, no_audio_cue,
    old_music, show_path, unknown_show, unsupported_new_mix)

from audiosequencer import repair
from audiosequencer.refusals import Refusal

REPAIR_STAGES = ["Reading the show", "Loading the music", "Matching old to new", "Placing Cues"]


def test_a_repair_reports_its_four_stages_in_order(folder):
    heard = []
    repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder), on_stage=heard.append)
    assert [s.value for s in heard] == REPAIR_STAGES
    assert all(isinstance(s, repair.Stage) for s in heard)


def test_saving_the_repaired_copy_reports_saving(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    heard = []
    repair.save_repaired(result, on_stage=heard.append)
    assert heard == [repair.Stage.SAVING]
    assert heard[0].value == "Saving"

    heard.clear()
    repair.save(result, new_mix(folder).parent / "Chosen.qxw", on_stage=heard.append)
    assert heard == [repair.Stage.SAVING]


@pytest.mark.parametrize("case, heard_until", [
    (unknown_show, "Reading the show"),
    (no_audio_cue, "Reading the show"),
    (missing_old_mix, "Reading the show"),  # the show reader checks its music is there
    (missing_new_mix, "Loading the music"),
    (unsupported_new_mix, "Loading the music"),
    (corrupt_new_mix, "Loading the music"),
])
def test_a_refused_input_reports_nothing_after_the_refusal(folder, case, heard_until):
    heard = []
    with pytest.raises(Refusal):
        repair.repair(*case(folder), on_stage=heard.append)
    assert [s.value for s in heard] == REPAIR_STAGES[:REPAIR_STAGES.index(heard_until) + 1]


def test_a_refused_save_reports_nothing_after_saving(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    heard = []
    with pytest.raises(Refusal, match="never changed"):
        repair.save(result, show_path(folder), on_stage=heard.append)
    assert heard == [repair.Stage.SAVING]


def test_without_a_listener_a_repair_and_its_save_are_unchanged(folder):
    quiet = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    heard = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder), on_stage=lambda _: None)
    assert quiet.repaired_text == heard.repaired_text and quiet.outcomes == heard.outcomes
    saved = repair.save_repaired(quiet)
    assert saved.path.name == "Show (repaired).qxw"
    assert saved.path.read_text(encoding="utf-8") == quiet.repaired_text
