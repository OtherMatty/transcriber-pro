"""Mode, device, and model names. Changing speed is a setting, not a code change.

Fast uses faster-whisper small.en. Quality uses NVIDIA Parakeet TDT 0.6B v3
through sherpa-onnx. The app is English-only.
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
LANGUAGE = "en"

# Shown before a first-time download. Disk size, not RAM.
# Parakeet's four required files are 671,607,391 bytes, about 641 MB.
DOWNLOAD_HINTS = {
    "small.en": "about 484 MB",
    "parakeet-tdt-0.6b-v3": "about 641 MB",
}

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
    """One speed the user can pick. Each mode names its speech engine."""

    name: str
    label: str
    model: str
    summary: str
    speech_engine: str
    supports_hotwords: bool


MODES: dict[str, Mode] = {
    "quality": Mode(
        name="quality",
        label="Quality",
        model="parakeet-tdt-0.6b-v3",
        summary="Better transcript on meetings. This is the default.",
        speech_engine="parakeet",
        supports_hotwords=False,
    ),
    "fast": Mode(
        name="fast",
        label="Fast",
        model="small.en",
        summary="English only. Quicker, and a smaller download.",
        speech_engine="faster-whisper",
        supports_hotwords=True,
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


def validate_language(language: str | None = None) -> str:
    """This app transcribes English only."""
    code = (language or LANGUAGE).strip().lower()
    if code in {"english", "en-us", "en-gb", "en"}:
        return LANGUAGE
    raise TranscriberError("This version transcribes English only.")


def cpu_thread_count() -> int:
    """Logical processors. The dev laptop has 8. Fall back to 4."""
    count = os.cpu_count() or 4
    return max(1, count)
