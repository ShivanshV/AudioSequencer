"""Repair seam: the repaired copy is saved straight away, beside the New Mix, never overwriting
anything (D-055, D-020, D-032)."""
from __future__ import annotations

import shutil
import threading

import pytest
from test_repair_single_audio_cue import (  # noqa: F401  (fixtures)
    MAIN_SHOW, folder, new_mix, old_music, show_path)

from audiosequencer import repair
from audiosequencer.refusals import Refusal
from audiosequencer.showformat import load_show_file


def test_saved_as_show_name_repaired_in_the_new_mix_folder_with_the_report_beside_it(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    saved = repair.save_repaired(result)
    assert saved.path == folder / "new mix" / "Show (repaired).qxw"
    assert saved.report_path == folder / "new mix" / "Show (repaired) - report.html"
    assert saved.report_path.is_file()
    assert saved.warnings == ()  # beside the New Mix: no relative-path warning
    assert load_show_file(saved.path).show(MAIN_SHOW).audio_cues[0].path.resolve() == \
        new_mix(folder).resolve()


def test_a_taken_name_is_numbered_and_never_overwritten(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    mix_dir = folder / "new mix"
    (mix_dir / "Show (repaired).qxw").write_text("mine", encoding="utf-8")
    (mix_dir / "Show (repaired 3) - report.html").write_text("mine too", encoding="utf-8")
    second = repair.save_repaired(result)
    assert second.path.name == "Show (repaired 2).qxw"
    third = repair.save_repaired(result)
    # "(repaired 3)" is skipped because its report name is taken, even though the show is free.
    assert third.path.name == "Show (repaired 4).qxw"
    assert third.report_path.name == "Show (repaired 4) - report.html"
    assert (mix_dir / "Show (repaired).qxw").read_text(encoding="utf-8") == "mine"
    assert (mix_dir / "Show (repaired 3) - report.html").read_text(encoding="utf-8") == "mine too"
    assert not (mix_dir / "Show (repaired 3).qxw").exists()


def test_saves_at_the_same_moment_get_different_names(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    saved, barrier = [], threading.Barrier(4)

    def save():
        barrier.wait()
        saved.append(repair.save_repaired(result))
    threads = [threading.Thread(target=save) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len({s.path for s in saved}) == 4
    assert len({s.report_path for s in saved}) == 4


def test_the_original_show_in_the_new_mix_folder_is_never_the_target(tmp_path, folder):
    # Show and New Mix share a folder, and the show file is itself named "... (repaired).qxw".
    together = tmp_path / "together"
    together.mkdir()
    shutil.copy(new_mix(folder), together / new_mix(folder).name)
    shutil.copy(folder / "show" / "Song (v1).wav", together / "Song (v1).wav")
    original = together / "Show (repaired).qxw"
    shutil.copy(show_path(folder), original)
    before = original.read_bytes()
    result = repair.repair(original, MAIN_SHOW, together / new_mix(folder).name)
    saved = repair.save_repaired(result)
    assert saved.path.name == "Show (repaired) (repaired).qxw"
    assert original.read_bytes() == before


def test_an_unwritable_folder_is_a_plain_refusal(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    shutil.rmtree(folder / "new mix")
    with pytest.raises(Refusal) as refused:
        repair.save_repaired(result)
    assert "could not be saved" in refused.value.message


def test_a_report_name_too_long_for_the_folder_leaves_no_repaired_show_behind(folder):
    # "<stem> (repaired).qxw" fits in 255 bytes but "<stem> (repaired) - report.html" does not.
    long_show = folder / "show" / f"{'S' * 235}.qxw"
    shutil.copy(show_path(folder), long_show)
    result = repair.repair(long_show, MAIN_SHOW, new_mix(folder))
    with pytest.raises(Refusal) as refused:
        repair.save_repaired(result)
    assert "could not be saved" in refused.value.message
    assert sorted(p.name for p in (folder / "new mix").iterdir()) == [new_mix(folder).name]


# Closing the app mid-save (D-075): a save either finishes or leaves nothing at all, not an
# empty or half-written copy or report, and no temporary file.

def _only_the_new_mix(folder):
    return sorted(p.name for p in (folder / "new mix").iterdir()) == [new_mix(folder).name]


def test_nothing_is_at_the_saved_names_until_both_files_are_complete(folder, monkeypatch):
    from audiosequencer.repair import service
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    seen = []
    real_report = service._report

    def report(*args):
        seen.append(sorted(p.name for p in (folder / "new mix").iterdir()
                           if not p.name.startswith(".")))  # temporary files are hidden
        return real_report(*args)
    monkeypatch.setattr(service, "_report", report)
    repair.save_repaired(result)
    assert seen == [[new_mix(folder).name]]


def test_abandoning_a_save_in_progress_leaves_nothing_behind(folder, monkeypatch):
    from audiosequencer.repair import service
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    real_place = service._Save.place
    reached, release, outcome = threading.Event(), threading.Event(), []

    def place(self, temp, final):
        placed = real_place(self, temp, final)
        if final.suffix == ".qxw":  # the copy is in place, the report not yet: close now
            reached.set()
            release.wait(5)
        return placed
    monkeypatch.setattr(service._Save, "place", place)

    def save():
        try:
            outcome.append(repair.save_repaired(result))
        except Refusal as refused:
            outcome.append(refused)
    thread = threading.Thread(target=save)
    thread.start()
    assert reached.wait(5)
    repair.abandon_saves()
    assert _only_the_new_mix(folder)
    release.set()
    thread.join(5)
    assert isinstance(outcome[0], Refusal)
    assert _only_the_new_mix(folder)


def test_abandoning_after_a_save_finished_keeps_it(folder):
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))
    saved = repair.save_repaired(result)
    repair.abandon_saves()
    assert saved.path.is_file() and saved.report_path.is_file()
    assert repair.save_repaired(result).path.name == "Show (repaired 2).qxw"


def test_a_failed_save_leaves_no_temporary_files(folder, monkeypatch):
    from audiosequencer.repair import service
    result = repair.repair(show_path(folder), MAIN_SHOW, new_mix(folder))

    def broken(*args):
        raise OSError("disk full")
    monkeypatch.setattr(service, "_report", broken)
    with pytest.raises(Refusal):
        repair.save_repaired(result)
    assert _only_the_new_mix(folder)


def test_drives_without_hard_links_still_save_without_overwriting(folder, monkeypatch):
    # FAT and exFAT USB drives, common for show files, cannot make hard links.
    from audiosequencer.repair import service

    def no_links(src, dst):
        raise PermissionError("Operation not permitted")
    monkeypatch.setattr(service.os, "link", no_links)
    test_a_taken_name_is_numbered_and_never_overwritten(folder)
    assert not [p for p in (folder / "new mix").iterdir() if p.name.startswith(".")]
