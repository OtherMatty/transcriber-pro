"""Mode and model names. Changing speed is a setting, not a code change.

This app transcribes English. small.en is the default. large-v3-turbo stays
as an optional Quality choice. large-v3 is intentionally absent. It is slower,
uses much more memory, and one published test saw it write words that were
not spoken.

The speech device and precision are chosen per run. See hardware.py.
CPU int8 stays the fast default when the run is on the CPU.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from transcriber_pro.errors import TranscriberError

# Kept as the CPU defaults. A GPU run picks its own device and compute type.
DEVICE = "cpu"
COMPUTE_TYPE = "int8"
BEAM_SIZE = 5
# Silence is skipped. Meetings have pauses, and this keeps the job shorter.
# A public AMI-SDM check found that threshold 0.5 dropped too much speech.
# 0.25, a 200 ms minimum, and 400 ms of pad recovered those passages.
# The silence gap stays 500 ms.
VAD_FILTER = True
VAD_PARAMETERS = {
    "threshold": 0.25,
    "min_speech_duration_ms": 200,
    "min_silence_duration_ms": 500,
    "speech_pad_ms": 400,
}
# Whisper's default. Turning this off cost about 10 WER points on AMI-SDM.
# The repetition filter still drops a stuck short phrase.
CONDITION_ON_PREVIOUS_TEXT = True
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
DOWNLOAD_HINTS = {
    "small.en": "about 484 MB",
    "large-v3-turbo": "about 1.6 GB",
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
    """One speed the user can pick. Both modes use the same speech engine."""

    name: str
    label: str
    model: str
    summary: str


MODES: dict[str, Mode] = {
    "quality": Mode(
        name="quality",
        label="Quality",
        model="large-v3-turbo",
        summary="Optional. Slower, and a larger download. Not recommended for English CPU runs.",
    ),
    "fast": Mode(
        name="fast",
        label="Fast",
        model="small.en",
        summary="English. Quicker, and a smaller download. This is the default.",
    ),
}

DEFAULT_MODE = "fast"
ENGLISH_LANGUAGE = "en"


def get_mode(name: str) -> Mode:
    key = (name or "").strip().lower()
    mode = MODES.get(key)
    if mode is None:
        known = ", ".join(MODES)
        raise TranscriberError(
            f"Unknown mode '{name}'. Choose one of: {known}. "
            "Fast is the default English model. Quality is optional."
        )
    return mode


def validate_language(mode: Mode, language: str) -> str:
    """This app transcribes English. The command line has no language switch."""
    del mode
    code = (language or ENGLISH_LANGUAGE).strip().lower()
    if code in {"english", "en-us", "en-gb"}:
        code = ENGLISH_LANGUAGE
    if code != ENGLISH_LANGUAGE:
        raise TranscriberError("This version transcribes English only.")
    return code


def cpu_thread_count() -> int:
    """Logical processors. The dev laptop has 8. Fall back to 4."""
    count = os.cpu_count() or 4
    return max(1, count)
