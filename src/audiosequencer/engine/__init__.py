"""Engine: format-free timing core. Knows nothing about QLC+, XML, file formats or the GUI.

Public API: ``load_audio``, ``build_music_map``, ``place_cues``, ``overlap_warnings`` and the
contracts in ``contracts``. All times are milliseconds.
"""
from audiosequencer.engine.audio import ANALYSIS_RATE, LoadedAudio, load_audio
from audiosequencer.engine.contracts import (
    AmbiguousRegion, Cue, CueOutcome, EditPoint, Gap, MatchedSegment, MusicMap, Outcome,
    OverlapWarning, Span)
from audiosequencer.engine.music_map import build_music_map
from audiosequencer.engine.placer import overlap_warnings, place_cues

__all__ = ["ANALYSIS_RATE", "LoadedAudio", "load_audio", "AmbiguousRegion", "Cue", "CueOutcome",
           "EditPoint", "Gap", "MatchedSegment", "MusicMap", "Outcome", "OverlapWarning", "Span",
           "build_music_map", "overlap_warnings", "place_cues"]
