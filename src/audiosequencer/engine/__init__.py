"""Engine: format-free timing core. Knows nothing about QLC+, XML, file formats or the GUI.

Public API: ``load_audio``, ``place_cues`` and the contracts in ``contracts``. All times are milliseconds.
"""
from audiosequencer.engine.audio import ANALYSIS_RATE, LoadedAudio, load_audio
from audiosequencer.engine.contracts import (
    AmbiguousRegion, Cue, CueOutcome, EditPoint, Gap, MatchedSegment, MusicMap, Outcome, Span)
from audiosequencer.engine.placer import place_cues

__all__ = ["ANALYSIS_RATE", "LoadedAudio", "load_audio", "AmbiguousRegion", "Cue", "CueOutcome",
           "EditPoint", "Gap", "MatchedSegment", "MusicMap", "Outcome", "Span", "place_cues"]
