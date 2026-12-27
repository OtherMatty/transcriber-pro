"""Plug-in lookup. The names are settings. The classes load on use.

Not registered, on purpose, until a later issue builds them:

- speech: "parakeet" (NVIDIA Parakeet v3 through sherpa-onnx)
- speakers: "senko" (optional fast speaker plug-in), "nemotron"
"""

from __future__ import annotations

import importlib

from transcriber_pro.errors import TranscriberError
from transcriber_pro.settings import Mode

SPEECH_ENGINES: dict[str, str] = {
    "faster-whisper": "transcriber_pro.engines.faster_whisper_engine:FasterWhisperEngine",
}

SPEAKER_ENGINES: dict[str, str] = {
    "pyannote": "transcriber_pro.engines.pyannote_engine:PyannoteCommunityEngine",
}

_LATER = {
    "parakeet": "speech",
    "senko": "speaker",
    "nemotron": "speaker",
}


def load_engine_class(table: dict[str, str], name: str, kind: str) -> type:
    target = table.get(name)
    if target is None:
        known = ", ".join(sorted(table))
        extra = ""
        if _LATER.get(name) == kind:
            extra = " That engine is a possible later plug-in and is not part of this version."
        raise TranscriberError(
            f"Unknown {kind} engine '{name}'. This version includes: {known}.{extra}"
        )
    module_name, class_name = target.split(":")
    module = importlib.import_module(module_name)
    return getattr(module, class_name)


def build_speech_engine(
    name: str,
    *,
    mode: Mode,
    offline: bool,
    device: str = "cpu",
    compute_type: str = "int8",
    compute_fallbacks: tuple[str, ...] = (),
    allow_cpu_fallback: bool = False,
):
    cls = load_engine_class(SPEECH_ENGINES, name, "speech")
    return cls(
        model_name=mode.model,
        offline=offline,
        device=device,
        compute_type=compute_type,
        compute_fallbacks=compute_fallbacks,
        allow_cpu_fallback=allow_cpu_fallback,
    )


def build_speaker_engine(
    name: str,
    *,
    offline: bool,
    token: str,
    device: str = "cpu",
):
    cls = load_engine_class(SPEAKER_ENGINES, name, "speaker")
    return cls(token=token, offline=offline, device=device)
