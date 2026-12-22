"""What a speech engine and a speaker engine must provide.

The pipeline talks to these shapes only. faster-whisper and pyannote are the
first implementations. A later plug-in (Parakeet, Senko, Nemotron) is another
class behind the same methods, registered by name. See engines/registry.py.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from transcriber_pro.progress import ProgressReporter


class SpeechSegment:
    """One block of words from the speech engine, with times in seconds.

    `words` is set when the engine has a time for each word. The pipeline
    uses those times to start a new line when the speaker changes.
    """

    def __init__(self, start: float, end: float, text: str, words: list | None = None) -> None:
        self.start = start
        self.end = end
        self.text = text
        self.words = words


class SpeechResult:
    def __init__(
        self,
        segments: list[SpeechSegment],
        duration_seconds: float | None,
        language: str | None,
    ) -> None:
        self.segments = segments
        self.duration_seconds = duration_seconds
        self.language = language


class DiarizationResult:
    """Who spoke when. Embeddings are not stored.

    `embeddings_available` records that the engine produced voice
    measurements in memory. This prototype does not keep them and does not
    write them to disk. A later "remember this voice" feature can ask for
    them. They are personal data.
    """

    def __init__(
        self,
        turns: list[SpeakerTurn],
        embeddings_available: bool = False,
    ) -> None:
        self.turns = turns
        self.embeddings_available = embeddings_available


class SpeechToTextEngine(Protocol):
    name: str

    def transcribe(
        self,
        audio_path: Path,
        *,
        language: str,
        on_progress: ProgressReporter | None = None,
        hotwords: str | None = None,
        vad_filter: bool = True,
    ) -> SpeechResult: ...

    def close(self) -> None: ...


class SpeakerRecognizer(Protocol):
    name: str

    def diarize(
        self,
        audio_path: Path,
        *,
        on_progress: ProgressReporter | None = None,
    ) -> DiarizationResult: ...

    def close(self) -> None: ...
