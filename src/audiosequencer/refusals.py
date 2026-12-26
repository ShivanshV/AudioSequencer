"""Typed refusals: the only errors that reach the user (SPEC "Contracts").

Every module raises a ``Refusal`` subclass for a condition the user can act on. ``message`` is
plain language, shown as-is; no exception text or stack trace is ever shown instead.
This module is a leaf: it imports nothing from the package, so every module may use it.
"""
from __future__ import annotations


class Refusal(Exception):
    """A plain-language reason the app will not go ahead."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class UnsupportedAudioFormat(Refusal):
    """Audio in a format other than WAV, MP3, FLAC or OGG (D-045)."""


class AudioUnreadable(Refusal):
    """An audio file that is missing or cannot be decoded."""
