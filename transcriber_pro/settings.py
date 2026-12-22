"""Mode, device, and model names. Changing speed is a setting, not a code change.

Both modes are English only. large-v3 is intentionally absent. It is slower,
uses much more memory, and one published test saw it write words that were
not spoken.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from transcriber_pro.errors import TranscriberError

DEVICE = "cpu"
COMPUTE_TYPE = "int8"
BEAM_SIZE = 5
# Silence is skipped. Meetings have pauses, and this keeps the job shorter.
# The silence gap is 500 ms so a tail of noise after the last word is less
# likely to be treated as speech. Pads are short so a speaker change is
# not glued to the next voice.
VAD_FILTER = True
VAD_PARAMETERS = {
    "threshold": 0.5,
    "min_speech_duration_ms": 250,
    "min_silence_duration_ms": 500,
    "speech_pad_ms": 200,
}
# Carrying the previous sentence forward makes a stuck phrase repeat.
CONDITION_ON_PREVIOUS_TEXT = False
COMPRESSION_RATIO_THRESHOLD = 2.4
LOG_PROB_THRESHOLD = -1.0
NO_SPEECH_THRESHOLD = 0.6
WORD_TIMESTAMPS = True
# One recording at a time. num_workers > 1 would hold extra copies in memory.
NUM_WORKERS = 1

DEFAULT_SPEECH_ENGINE = "faster-whisper"
DEFAULT_SPEAKER_ENGINE = "pyannote"
PYANNOTE_MODEL = "pyannote/speaker-diarization-community-1"

# Shown before a first-time download. Disk size, not RAM.
# distil-large-v3.5 weights are 1,512,927,867 bytes (about 1.5 GB), plus the
# tokenizer and vocabulary files in the same download.
DOWNLOAD_HINTS = {
    "small.en": "about 484 MB",
    "distil-large-v3.5": "about 1.5 GB",
}

# Transcription is English only. Both speech models are English models.
# faster-whisper accepts language="en" for small.en without a warning.
# distil-large-v3.5 keeps language tokens in its CTranslate2 config, so
# language="en" skips detection and matches the model card.
ENGLISH = "en"

AUDIO_SUFFIXES = {
    ".wav",
    ".mp3",
    ".m4a",
    ".mp4",
    ".mov",
    ".aac",
    ".flac",
    ".ogg",
    ".opus",
    ".webm",
    ".wma",
    ".mkv",
    ".m4v",
}


@dataclass(frozen=True)
class Mode:
    """One speed the user can pick. Both modes use the same speech engine."""

    name: str
    label: str
    model: str
    summary: str


MODES: dict[str, Mode] = {
    "quality": Mode(
        name="quality",
        label="Quality",
        model="distil-large-v3.5",
        summary="English only. Better transcript. Slower. This is the default.",
    ),
    "fast": Mode(
        name="fast",
        label="Fast",
        model="small.en",
        summary="English only. Quicker, and a smaller download.",
    ),
}

DEFAULT_MODE = "quality"


def get_mode(name: str) -> Mode:
    key = (name or "").strip().lower()
    mode = MODES.get(key)
    if mode is None:
        known = ", ".join(MODES)
        raise TranscriberError(
            f"Unknown mode '{name}'. Choose one of: {known}. "
            "Quality is the default. Fast is the quicker English model."
        )
    return mode


def english_language() -> str:
    """Language code passed to the speech engine. This app is English only."""
    return ENGLISH


def cpu_thread_count() -> int:
    """Logical processors. The dev laptop has 8. Fall back to 4."""
    count = os.cpu_count() or 4
    return max(1, count)
