"""faster-whisper. Model name comes from the mode setting.

The device and compute type come from the run's hardware plan: CUDA with
float32 when a GPU is available, otherwise the CPU with int8 unless the
user asked for float32. Explicit --precision float16 still uses float16
on the GPU. Speech defaults are gentler VAD, previous-text
conditioning on, and word timestamps on. See settings.py.

The download bar is shown here because faster-whisper hides its own bar.
After the files are on disk, the model loads from that folder, so a second
run with --offline does not ask the network.
"""

from __future__ import annotations

import gc
import threading
from pathlib import Path

from transcriber_pro.engines.base import SpeechResult, SpeechSegment
from transcriber_pro.errors import TranscriberError, looks_like_offline_miss, public_error
from transcriber_pro.hardware import prepare_windows_cuda_dll_directories
from transcriber_pro.paths import model_cache_dir
from transcriber_pro.progress import ProgressReporter, run_with_heartbeat
from transcriber_pro.repetition import filter_repeated_text, filter_repeated_words
from transcriber_pro.settings import (
    BEAM_SIZE,
    COMPRESSION_RATIO_THRESHOLD,
    CONDITION_ON_PREVIOUS_TEXT,
    DOWNLOAD_HINTS,
    LOG_PROB_THRESHOLD,
    NO_SPEECH_THRESHOLD,
    NUM_WORKERS,
    VAD_FILTER,
    VAD_PARAMETERS,
    WORD_TIMESTAMPS,
    cpu_thread_count,
)
from transcriber_pro.transcript import TimedWord


def open_without_removed_metadata_args(original):
    """PyAV 19 removed metadata_errors. faster-whisper 1.2.1 still passes it.

    The fix is on faster-whisper's main branch and is not in the 1.2.1
    release on PyPI. This wrapper drops the removed arguments so a normal
    install can open a recording.
    """

    def open_audio(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        kwargs.pop("metadata_encoding", None)
        return original(*args, **kwargs)

    return open_audio


def _patch_pyav_for_released_faster_whisper() -> None:
    import av

    if getattr(av.open, "_transcriber_pro_patched", False):
        return
    major_text = str(getattr(av, "__version__", "0")).split(".", 1)[0]
    try:
        major = int(major_text)
    except ValueError:
        major = 0
    if major < 19:
        return
    patched = open_without_removed_metadata_args(av.open)
    patched._transcriber_pro_patched = True
    av.open = patched


_ALLOW = [
    "config.json",
    "preprocessor_config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.*",
]

# Used if the installed faster-whisper does not expose its model table.
_REPOS = {
    "small.en": "Systran/faster-whisper-small.en",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}


class FasterWhisperEngine:
    name = "faster-whisper"

    def __init__(
        self,
        *,
        model_name: str,
        offline: bool,
        device: str = "cpu",
        compute_type: str = "int8",
        compute_fallbacks: tuple[str, ...] = (),
        allow_cpu_fallback: bool = False,
    ) -> None:
        self.model_name = model_name
        self.offline = offline
        self.device = device
        self.compute_type = compute_type
        self.compute_fallbacks = compute_fallbacks
        self.allow_cpu_fallback = allow_cpu_fallback
        self._model = None

    def transcribe(
        self,
        audio_path: Path,
        *,
        language: str,
        on_progress: ProgressReporter | None = None,
    ) -> SpeechResult:
        model = self._load(on_progress)
        say(on_progress, "Transcribing. Progress is how much of the recording is done.")
        try:
            segments_iter, info = model.transcribe(
                str(audio_path),
                language=language,
                beam_size=BEAM_SIZE,
                vad_filter=VAD_FILTER,
                vad_parameters=VAD_PARAMETERS,
                condition_on_previous_text=CONDITION_ON_PREVIOUS_TEXT,
                compression_ratio_threshold=COMPRESSION_RATIO_THRESHOLD,
                log_prob_threshold=LOG_PROB_THRESHOLD,
                no_speech_threshold=NO_SPEECH_THRESHOLD,
                word_timestamps=WORD_TIMESTAMPS,
                log_progress=False,
            )
        except Exception as exc:
            raise TranscriberError(
                "Could not read this file as audio or video. "
                f"Reason: {public_error(exc)}"
            ) from exc

        duration = float(info.duration) if getattr(info, "duration", None) else None
        detected = getattr(info, "language", None) or language
        segments: list[SpeechSegment] = []
        state = {"done": 0.0}
        stop = threading.Event()

        def beat() -> None:
            while not stop.wait(20):
                if on_progress is None:
                    continue
                if duration:
                    on_progress.fraction(state["done"], duration, "Transcribing")
                else:
                    on_progress.message("Still transcribing.")

        thread = threading.Thread(target=beat, name="transcriber-progress", daemon=True)
        thread.start()
        try:
            for segment in segments_iter:
                state["done"] = float(segment.end)
                kept = _segment_after_repetition_filter(segment)
                if kept is None:
                    continue
                segments.append(kept)
                if on_progress is not None and duration:
                    on_progress.fraction(state["done"], duration, "Transcribing")
        except Exception as exc:
            raise TranscriberError(
                "Transcription stopped before the end of the file. "
                f"Reason: {public_error(exc)}"
            ) from exc
        finally:
            stop.set()
            thread.join(timeout=1)
        if on_progress is not None and duration:
            on_progress.fraction(duration, duration, "Transcribing")
        return SpeechResult(
            segments=segments,
            duration_seconds=duration,
            language=str(detected) if detected else None,
        )

    def close(self) -> None:
        self._model = None
        gc.collect()

    def _load(self, on_progress: ProgressReporter | None):
        if self._model is not None:
            return self._model
        hint = DOWNLOAD_HINTS.get(self.model_name, "a large file")
        if self.offline:
            say(
                on_progress,
                f"Speech model: {self.model_name} ({hint}). Offline: using the copy on this computer.",
            )
        else:
            say(
                on_progress,
                f"Speech model: {self.model_name} ({hint}). "
                "The first run downloads it and shows a bar. Later runs use the copy on this computer.",
            )
        try:
            from faster_whisper import WhisperModel
            from faster_whisper.utils import _MODELS
            from huggingface_hub import snapshot_download
        except ImportError as exc:
            raise TranscriberError(
                "The speech engine is not installed. Open the project folder, "
                "turn on the virtual environment, and run: python -m pip install -e ."
            ) from exc

        prepare_windows_cuda_dll_directories()
        _patch_pyav_for_released_faster_whisper()
        table = _MODELS if isinstance(_MODELS, dict) else {}
        repo_id = table.get(self.model_name) or _REPOS.get(self.model_name)
        if not repo_id:
            raise TranscriberError(
                f"This version does not know the speech model '{self.model_name}'."
            )
        cache = model_cache_dir() / "hub"
        try:
            model_path = snapshot_download(
                repo_id=repo_id,
                cache_dir=str(cache),
                local_files_only=self.offline,
                allow_patterns=_ALLOW,
            )
        except Exception as exc:
            if self.offline and looks_like_offline_miss(exc):
                raise TranscriberError(
                    f"Offline mode could not find the {self.model_name} speech model on this computer. "
                    "Connect to the network, run the same command without --offline once so it can download, "
                    "then try --offline again."
                ) from exc
            raise TranscriberError(
                f"Could not download the {self.model_name} speech model. "
                "Check the network connection and run the command again. "
                "A download that stopped part way can continue on the next run. "
                f"Reason: {public_error(exc)}"
            ) from exc

        say(
            on_progress,
            "Loading the speech model into memory. This can take a minute, "
            "and the next line may not appear until it finishes.",
        )

        attempts = _load_attempts(
            self.device,
            self.compute_type,
            self.compute_fallbacks,
            allow_cpu_fallback=self.allow_cpu_fallback,
        )
        last_error: Exception | None = None
        for device, compute_type in attempts:
            def load(device=device, compute_type=compute_type):
                return WhisperModel(
                    model_path,
                    device=device,
                    compute_type=compute_type,
                    cpu_threads=cpu_thread_count(),
                    num_workers=NUM_WORKERS,
                )

            try:
                self._model = run_with_heartbeat(
                    load,
                    "Still loading the speech model.",
                    on_progress,
                )
            except Exception as exc:
                last_error = exc
                continue
            if device != self.device or compute_type != self.compute_type:
                say(
                    on_progress,
                    f"Speech is using {_device_word(device)}, {compute_type}.",
                )
            self.device = device
            self.compute_type = compute_type
            say(on_progress, "Speech model is ready.")
            return self._model

        reason = public_error(last_error) if last_error is not None else "unknown error"
        raise TranscriberError(
            f"Could not load the {self.model_name} speech model. "
            f"Reason: {reason}"
        )


def _segment_after_repetition_filter(segment) -> SpeechSegment | None:
    """Keep a segment whose words are not a stuck phrase."""
    raw_words = []
    for word in getattr(segment, "words", None) or []:
        raw = getattr(word, "word", None)
        if raw is None:
            raw = getattr(word, "text", "") or ""
        raw_words.append(
            TimedWord(start=float(word.start), end=float(word.end), text=str(raw))
        )
    if raw_words:
        kept_words = filter_repeated_words(raw_words)
        if not kept_words:
            return None
        text = " ".join(word.text.strip() for word in kept_words if word.text.strip())
        if not text:
            return None
        return SpeechSegment(
            start=kept_words[0].start,
            end=kept_words[-1].end,
            text=text,
            words=kept_words,
        )
    text = filter_repeated_text(getattr(segment, "text", "") or "")
    if not text:
        return None
    return SpeechSegment(
        start=float(segment.start),
        end=float(segment.end),
        text=text,
    )


def _load_attempts(
    device: str,
    compute_type: str,
    fallbacks: tuple[str, ...],
    *,
    allow_cpu_fallback: bool,
) -> list[tuple[str, str]]:
    """Preferred pair first, then safer compute types, then CPU if allowed."""
    seen: set[tuple[str, str]] = set()
    attempts: list[tuple[str, str]] = []
    for item in (compute_type, *fallbacks):
        pair = (device, item)
        if pair in seen:
            continue
        seen.add(pair)
        attempts.append(pair)
    if allow_cpu_fallback and device != "cpu":
        for item in ("int8", "float32"):
            pair = ("cpu", item)
            if pair in seen:
                continue
            seen.add(pair)
            attempts.append(pair)
    return attempts


def _device_word(device: str) -> str:
    return "GPU" if device == "cuda" else "CPU"


def say(progress: ProgressReporter | None, text: str) -> None:
    if progress is not None:
        progress.message(text)
