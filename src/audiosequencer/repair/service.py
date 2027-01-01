"""The Repair service: Load, Repair and Save, the one seam the GUI calls (SPEC "Modules" 3).

Only ``Refusal``s leave this module: anything else that goes wrong becomes a plain-language
refusal, so no exception text reaches the user (SPEC "Contracts").
"""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TypeVar

import numpy as np

from audiosequencer.engine import (
    CueOutcome, Gap, LoadedAudio, MusicMap, Outcome, Span, build_music_map, load_audio,
    overlap_warnings,
    place_cues)
from audiosequencer.refusals import Refusal
from audiosequencer.repair.report import render_report, report_name
from audiosequencer.showformat import Show, ShowFile, load_show_file
from audiosequencer.showformat.qxw_writer import NewAudio, Placement, write_repaired_show

LOW_MATCH_FRACTION = 0.25
"""Under this fraction of the Old Mix found, warn "is this the right New Mix?" (D-044)."""


class ShowNotFound(Refusal):
    """The chosen Show is not in the show file (it changed since it was loaded)."""


class RepairFailed(Refusal):
    """Something unexpected went wrong; the message is plain language, the cause is chained."""


class SaveFailed(Refusal):
    """The repaired show could not be written."""


class SaveOverOriginal(Refusal):
    """The save path is the original show or one of the mixes, which are never modified (D-032)."""


class Stage(Enum):
    """The named steps of a Repair and a save, in order, as the window shows them (D-065).

    Owned by Repair: the engine knows nothing about stages. The value is the words to show.
    """

    READING_THE_SHOW = "Reading the show"
    LOADING_THE_MUSIC = "Loading the music"
    MATCHING = "Matching old to new"
    PLACING_CUES = "Placing Cues"
    SAVING = "Saving"


StageListener = Callable[[Stage], None]
"""Told each Stage as it starts. Called on the thread that runs the Repair or the save."""


def _quiet(_stage: Stage) -> None:
    pass


class WarningKind(Enum):
    LOW_MATCH = "low match"
    OVERLAP = "overlap"
    PRIOR_FLAGGED_TRACK = "prior flagged track"
    NOT_BESIDE_NEW_MIX = "not beside new mix"


@dataclass(frozen=True)
class RepairWarning:
    """Something the user should know before saving. Never blocks saving."""

    kind: WarningKind
    message: str


@dataclass(frozen=True)
class ShowChoice:
    """One Show in a loaded file. ``refusal`` is set when it cannot be repaired."""

    function_id: int
    name: str
    cue_count: int
    refusal: Refusal | None


@dataclass(frozen=True)
class LoadResult:
    path: Path
    shows: tuple[ShowChoice, ...]


@dataclass(frozen=True)
class RepairedCue:
    """One Cue as it was, and what the Repair does with it (``outcome``, in Show time)."""

    cue_id: str
    function_name: str
    track_name: str
    start_ms: float
    duration_ms: float
    outcome: CueOutcome


@dataclass(frozen=True)
class OutcomeCounts:
    moved: int
    cut: int
    flagged: int


@dataclass(frozen=True)
class RepairResult:
    """Everything a Repair found, ready to show and to save.

    ``repaired_text`` is the repaired show as saved next to the New Mix (D-055); ``save`` writes it with the New Mix path relative to wherever it is saved (D-020).
    ``coverage_percent`` is the share of the Old Mix found in the New Mix.
    ``new_mix_start_ms`` is where the New Mix starts in Show time (where the first Audio Cue
    started), so New Mix times (``music_map``, ``gaps``) + ``new_mix_start_ms`` = Show time (D-079).
    ``old_mix_length_ms`` is the length of the Old Mix the music was matched from (several Audio
    Cues stitched in timeline order, D-029); it starts at the same Show time as the New Mix.
    """

    show_path: Path
    show_id: int
    show_name: str
    new_mix_path: Path
    old_mix_paths: tuple[Path, ...]
    new_mix_length_ms: float
    new_mix_start_ms: float
    old_mix_length_ms: float
    cues: tuple[RepairedCue, ...]
    music_map: MusicMap
    gaps: tuple[Gap, ...]
    coverage_percent: float
    warnings: tuple[RepairWarning, ...]
    repaired_text: str
    _render: Callable[[Path], str] = field(repr=False, compare=False)

    @property
    def outcomes(self) -> tuple[CueOutcome, ...]:
        return tuple(c.outcome for c in self.cues)

    @property
    def counts(self) -> OutcomeCounts:
        """How many Cues were Moved, Cut and Flagged, for the short result after a Repair."""
        kinds = [c.outcome.outcome for c in self.cues]
        return OutcomeCounts(kinds.count(Outcome.MOVED), kinds.count(Outcome.CUT),
                             kinds.count(Outcome.FLAGGED))


@dataclass(frozen=True)
class SaveResult:
    path: Path
    warnings: tuple[RepairWarning, ...]
    report_path: Path


T = TypeVar("T")


def _plainly(action: str, error: type[Refusal], run: Callable[[], T]) -> T:
    try:
        return run()
    except Refusal:
        raise
    except MemoryError as exc:  # D-053: no length limit, so a very long pair can run out
        raise error(f"This computer ran out of memory while {action}: the mixes are too long "
                    "to match here. Close other programs and try again, or try a computer with "
                    "more memory. Your original files were not changed.") from exc
    except Exception as exc:  # anything else is a bug; the user still gets plain language
        raise error(f"Something went wrong while {action}. Your original files were not "
                    "changed.") from exc


def load(show_path: str | Path) -> LoadResult:
    """Read a show file and list its Shows, each with any reason it cannot be repaired."""
    def run() -> LoadResult:
        show_file = load_show_file(show_path)
        return LoadResult(show_file.path, tuple(
            ShowChoice(s.function_id, s.name, len(s.cues), s.refusal) for s in show_file.shows))
    return _plainly("reading the show file", RepairFailed, run)


def repair(show_path: str | Path, show_id: int, new_mix_path: str | Path,
           on_stage: StageListener | None = None) -> RepairResult:
    """Repair Show ``show_id`` of ``show_path`` to follow ``new_mix_path``. Writes nothing.

    ``on_stage`` is told each Repair Stage as it starts; nothing follows a refusal.
    """
    return _plainly("repairing the show", RepairFailed,
                    lambda: _repair(Path(show_path), show_id, Path(new_mix_path),
                                    on_stage or _quiet))


MAX_NUMBERED_NAMES = 10_000
"""How many ``(repaired N)`` names ``save_repaired`` tries before giving up."""


def save_repaired(result: RepairResult, on_stage: StageListener | None = None,
                  now: datetime | None = None) -> SaveResult:
    """Save the repaired copy straight away (D-055): ``<show file> (repaired).qxw`` in the New
    Mix's folder, so the relative audio path works (D-020), with ``<name> - report.html`` beside
    it.

    When either name is taken it tries ``(repaired 2)``, ``(repaired 3)``… Each file is written
    whole under a temporary name and only then put in place, never over anything that exists,
    the originals included (D-032), even by two saves at once. Nothing appears at the saved
    names until both files are complete, and a save that fails or is abandoned (the window
    closed, ``abandon_saves``) leaves nothing behind. ``on_stage`` is told ``Stage.SAVING``.
    ``now`` is the time of the Repair the report gives (D-082); by default, the time of saving.
    """
    folder, stem = result.new_mix_path.parent, result.show_path.stem

    def run() -> SaveResult:
        (on_stage or _quiet)(Stage.SAVING)
        when = now or datetime.now()
        with _Save() as save:
            try:
                show_temp = save.temp(folder, result._render(folder).encode("utf-8"))
            except OSError:
                raise _cannot_save(folder) from None
            for n in range(1, MAX_NUMBERED_NAMES + 1):
                name = f"{stem} (repaired)" if n == 1 else f"{stem} (repaired {n})"
                output_path = folder / f"{name}{result.show_path.suffix}"
                report_path = folder / report_name(name)
                _refuse_originals(result, output_path)
                warnings = _save_warnings(result, output_path)
                try:
                    report_temp = save.temp(folder, _report(result, warnings, output_path, when))
                    if not save.place(show_temp, output_path):
                        continue
                    if save.place(report_temp, report_path):
                        save.finish()
                        return SaveResult(output_path, warnings, report_path)
                    save.take_back(output_path)  # the report name is taken: give the show name back
                except OSError:
                    raise _cannot_save(folder) from None
            raise _cannot_save(folder)
    return _plainly("saving the repaired show", SaveFailed, run)


def abandon_saves() -> None:
    """Take back every save still in progress, because the app is closing during a Repair
    (D-075): what they put in place and their temporary files are removed, and they can put
    nothing more in place. Saves already finished are kept."""
    with _SAVES_LOCK:
        for save in list(_SAVES_IN_PROGRESS):
            save.abandoned = True
            save._remove(save.placed + save.temps)
        _SAVES_IN_PROGRESS.clear()


_SAVES_LOCK = threading.Lock()
"""Held for every file a save writes or puts in place, and by ``abandon_saves``, so once a save is
abandoned it cannot put anything more in place."""
_SAVES_IN_PROGRESS: set[_Save] = set()


class _Save:
    """One save in progress: its temporary files and what it has put in place so far, so that a
    failed or abandoned save can take them back."""

    def __init__(self) -> None:
        self.temps: list[Path] = []
        self.placed: list[Path] = []
        self.abandoned = False
        self.finished = False

    def __enter__(self) -> _Save:
        with _SAVES_LOCK:
            _SAVES_IN_PROGRESS.add(self)
        return self

    def __exit__(self, *exc) -> None:
        with _SAVES_LOCK:
            _SAVES_IN_PROGRESS.discard(self)
            self._remove(self.temps + ([] if self.finished else self.placed))

    def temp(self, folder: Path, data: bytes) -> Path:
        """Write ``data`` whole to a new hidden file in ``folder`` (short name: it must fit where
        the saved names barely do)."""
        with _SAVES_LOCK:
            self._check()
            fd, name = tempfile.mkstemp(prefix=".AudioSequencer-", suffix=".partial", dir=folder)
            path = Path(name)
            self.temps.append(path)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            return path

    def place(self, temp: Path, final: Path) -> bool:
        """Put the complete ``temp`` at ``final`` if, and only if, nothing is there yet (atomic).
        A hard link does it in one step; drives without hard links (FAT, exFAT) claim the name
        with an exclusive create and then swap a complete copy in."""
        with _SAVES_LOCK:
            self._check()
            try:
                os.link(temp, final)
            except FileExistsError:
                return False
            except OSError:
                try:
                    os.close(os.open(final, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666))
                except FileExistsError:
                    return False
                self.placed.append(final)
                fd, name = tempfile.mkstemp(prefix=".AudioSequencer-", suffix=".partial",
                                            dir=final.parent)
                os.close(fd)
                copy = Path(name)
                self.temps.append(copy)
                shutil.copyfile(temp, copy)  # ``temp`` stays, for the next name if this one fails
                os.replace(copy, final)
                self.temps.remove(copy)
                return True
            self.placed.append(final)
            return True

    def take_back(self, final: Path) -> None:
        with _SAVES_LOCK:
            self.placed.remove(final)
            self._remove([final])

    def finish(self) -> None:
        with _SAVES_LOCK:
            self._check()
            self.finished = True

    def _check(self) -> None:
        if self.abandoned:
            raise SaveFailed("The save was stopped because the app was closing. Nothing was saved.")

    @staticmethod
    def _remove(paths: list[Path]) -> None:
        for path in paths:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass


def _cannot_save(folder: Path) -> SaveFailed:
    return SaveFailed(f"The repaired show could not be saved in {folder}. Check that the folder "
                      "exists and you can write to it.")


def save(result: RepairResult, output_path: str | Path,
         on_stage: StageListener | None = None, now: datetime | None = None) -> SaveResult:
    """Write the repaired show to ``output_path`` and the report beside it (D-034).

    Refuses to write over the original show, the Old Mix or the New Mix (D-032), and warns
    when ``output_path`` is not in the New Mix's folder (D-020). Each file is written whole
    before it replaces anything at its name. The app uses ``save_repaired``. ``on_stage`` is
    told ``Stage.SAVING``. ``now`` is as for ``save_repaired``.
    """
    output_path = Path(output_path)
    report_path = output_path.with_name(report_name(output_path.stem))

    def run() -> SaveResult:
        (on_stage or _quiet)(Stage.SAVING)
        _refuse_originals(result, output_path)
        warnings = _save_warnings(result, output_path)
        text = result._render(output_path.parent)
        try:
            with _Save() as saving:
                for data, path in ((text.encode("utf-8"), output_path),
                                   (_report(result, warnings, output_path, now or datetime.now()),
                                    report_path)):
                    temp = saving.temp(path.parent, data)
                    with _SAVES_LOCK:
                        saving._check()
                        os.replace(temp, path)
                        saving.temps.remove(temp)
                saving.finish()
        except OSError:
            raise SaveFailed(f"The repaired show could not be saved to {output_path}. Check "
                             "that the folder exists and you can write to it.") from None
        return SaveResult(output_path, warnings, report_path)
    return _plainly("saving the repaired show", SaveFailed, run)


def _report(result: RepairResult, warnings: tuple[RepairWarning, ...], output_path: Path,
            now: datetime) -> bytes:
    return render_report(result, warnings, saved_as=output_path.name,
                         repaired_at=now).encode("utf-8")


def _refuse_originals(result: RepairResult, output_path: Path) -> None:
    originals = [(result.show_path, "the original show file"), (result.new_mix_path, "the New Mix")]
    originals += [(p, "the Old Mix") for p in result.old_mix_paths]
    for original, what in originals:
        if _same_file(output_path, original):
            raise SaveOverOriginal(
                f"{output_path.name} is {what}, which is never changed. Choose another name or "
                "folder for the repaired show.")


def _save_warnings(result: RepairResult, output_path: Path) -> tuple[RepairWarning, ...]:
    if _same_file(output_path.parent, result.new_mix_path.parent):
        return ()
    return (RepairWarning(WarningKind.NOT_BESIDE_NEW_MIX, (
        f"The repaired show was saved, but not next to the New Mix ({result.new_mix_path.name}). "
        "It finds the music by a relative path, so keep the two folders where they are, or save "
        "the repaired show in the New Mix's folder.")),)


def _same_file(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:  # one of them does not exist (yet)
        return os.path.abspath(a) == os.path.abspath(b)


def _repair(show_path: Path, show_id: int, new_mix_path: Path,
            on_stage: StageListener) -> RepairResult:
    on_stage(Stage.READING_THE_SHOW)
    show_file = load_show_file(show_path)
    show = _chosen_show(show_file, show_id)
    show.raise_if_refused()
    on_stage(Stage.LOADING_THE_MUSIC)
    old, audio_spans = _old_mix(show)
    new = load_audio(new_mix_path)
    on_stage(Stage.MATCHING)
    music_map = build_music_map(old, new)
    on_stage(Stage.PLACING_CUES)
    cues = show.cues
    outcomes = place_cues(cues, audio_spans, music_map)
    new_mix_start_ms = show.audio_cues[0].start_ms  # the New Mix plays where the Old Mix began
    audio = _new_audio(new_mix_path, new_mix_start_ms, new.length_ms)
    repaired = _repaired_cues(show, outcomes)

    def render(output_dir: Path) -> str:
        return write_repaired_show(show_file, show_id, _placements(outcomes),
                                   _relative_to(audio, new_mix_path, output_dir))

    return RepairResult(
        show_path=show_path, show_id=show_id, show_name=show.name, new_mix_path=new_mix_path,
        old_mix_paths=tuple(a.path for a in show.audio_cues),
        new_mix_length_ms=new.length_ms, new_mix_start_ms=new_mix_start_ms,
        old_mix_length_ms=old.length_ms, cues=repaired,
        music_map=music_map, gaps=music_map.gaps,
        coverage_percent=100.0 * music_map.fraction_found,
        warnings=_warnings(show, outcomes, repaired, music_map),
        repaired_text=render(new_mix_path.parent), _render=render)


def _chosen_show(show_file: ShowFile, show_id: int) -> Show:
    try:
        return show_file.show(show_id)
    except KeyError:
        raise ShowNotFound(f"The chosen Show is no longer in {show_file.path.name}. Load the "
                           "show file again and pick the Show.") from None


def _old_mix(show: Show) -> tuple[LoadedAudio, list[Span]]:
    """The Old Mix and the Show-time span each Audio Cue's music fills in it (D-029).

    Each Audio Cue plays its file from the start for its length on the timeline, or until the
    file ends if that is sooner: its span ends there, so Cues after the music are placed as
    after the Old Mix (D-035) or between songs, never cut for music that was never there.
    Several Audio Cues are stitched in timeline order, each at its offset from the first, with
    silence between them. One Audio Cue is its file, cut the same way.
    """
    pieces = []
    for cue in show.audio_cues:
        audio = load_audio(cue.path)
        played_ms = min(cue.duration_ms, audio.length_ms)
        pieces.append((cue, audio, Span(cue.start_ms, cue.start_ms + played_ms)))
    spans = [span for _, _, span in pieces]
    if len(pieces) == 1:
        cue, audio, _ = pieces[0]
        if cue.duration_ms >= audio.length_ms:
            return audio, spans
        frames = int(round(cue.duration_ms * audio.rate / 1000.0))
        return LoadedAudio(samples=audio.samples[:frames], rate=audio.rate,
                           length_ms=cue.duration_ms), spans
    origin = spans[0].start_ms
    rate = pieces[0][1].rate
    length_ms = spans[-1].end_ms - origin
    samples = np.zeros(int(round(length_ms * rate / 1000.0)), dtype=np.float32)
    for cue, audio, span in pieces:
        start = int(round((cue.start_ms - origin) * rate / 1000.0))
        piece = audio.samples[:max(0, min(len(audio.samples), len(samples) - start,
                                          int(round(cue.duration_ms * rate / 1000.0))))]
        samples[start:start + len(piece)] = piece
    return LoadedAudio(samples=samples, rate=rate, length_ms=length_ms), spans


def _new_audio(new_mix_path: Path, start_ms: float, length_ms: float) -> NewAudio:
    return NewAudio(name=new_mix_path.name, source=new_mix_path.name, start_ms=start_ms,
                    duration_ms=length_ms)


def _relative_to(audio: NewAudio, new_mix_path: Path, output_dir: Path) -> NewAudio:
    source = os.path.relpath(os.path.abspath(new_mix_path), os.path.abspath(output_dir))
    return NewAudio(audio.name, Path(source).as_posix(), audio.start_ms, audio.duration_ms)


def _placements(outcomes: tuple[CueOutcome, ...]) -> dict[str, Placement | None]:
    """Moved Cues at their new times, Flagged Cues at their proposed times on the Flagged Track
    (D-037), each again wherever its music repeats (D-036); Cut Cues off the timeline (D-018)."""
    return {o.cue_id: None if o.outcome is Outcome.CUT else
            Placement(o.start_ms, o.duration_ms, flagged=o.outcome is Outcome.FLAGGED,
                      extra=o.extra_occurrences)
            for o in outcomes}


def _repaired_cues(show: Show, outcomes: tuple[CueOutcome, ...]) -> tuple[RepairedCue, ...]:
    by_id = {o.cue_id: o for o in outcomes}
    return tuple(RepairedCue(i.cue_id, i.function_name or "", t.name, i.start_ms, i.duration_ms,
                             by_id[i.cue_id])
                 for t in show.tracks for i in t.items if i.cue_id in by_id)


def _warnings(show: Show, outcomes: tuple[CueOutcome, ...],
              repaired: tuple[RepairedCue, ...], music_map: MusicMap) -> tuple[RepairWarning, ...]:
    warnings = []
    if show.has_flagged_track:
        warnings.append(RepairWarning(WarningKind.PRIOR_FLAGGED_TRACK, (
            f'The Show "{show.name}" already has a Flagged Track from an earlier repair. Its Cues '
            "were repaired like any others, and this repair's Flagged Cues are on a new Flagged "
            "Track. Review and delete the old one in QLC+.")))
    if music_map.fraction_found < LOW_MATCH_FRACTION:
        warnings.append(RepairWarning(WarningKind.LOW_MATCH, (
            f"Only {100 * music_map.fraction_found:.0f}% of the old music was found in the new "
            "mix. Is this the right New Mix? You can still save the repair.")))
    by_id = {c.cue_id: c for c in repaired}
    for a, b in (tuple(by_id[i] for i in w.cue_ids) for w in overlap_warnings(show.cues, outcomes)):
        warnings.append(RepairWarning(WarningKind.OVERLAP, (
            f"{_describe(a)} and {_describe(b)} overlap after the repair. They were left as "
            "placed; check them in QLC+.")))
    return tuple(warnings)


def _describe(cue: RepairedCue) -> str:
    return f'"{cue.function_name}" on track "{cue.track_name}" (now at {_clock(cue.outcome.start_ms)})'


def _clock(ms: float) -> str:
    """Show time as m:ss.mmm, the way a designer reads a timeline."""
    minutes, rest = divmod(round(ms), 60_000)
    return f"{minutes}:{rest // 1000:02d}.{rest % 1000:03d}"
