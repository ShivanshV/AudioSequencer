"""Engine: format-free timing core. Knows nothing about QLC+, XML, file formats or the GUI.

Public API: ``load_audio``, ``build_music_map`` and the contracts in ``contracts``. All times are milliseconds.
"""
from audiosequencer.engine.audio import ANALYSIS_RATE, LoadedAudio, load_audio
from audiosequencer.engine.contracts import (
    AmbiguousRegion, Cue, CueOutcome, EditPoint, Gap, MatchedSegment, MusicMap, Outcome, Span)
from audiosequencer.engine.music_map import build_music_map

__all__ = ["ANALYSIS_RATE", "LoadedAudio", "load_audio", "AmbiguousRegion", "Cue", "CueOutcome",
           "EditPoint", "Gap", "MatchedSegment", "MusicMap", "Outcome", "Span",
           "build_music_map"]
