"""NVIDIA Parakeet TDT 0.6B v3, int8, through sherpa-onnx.

Quality mode uses this plug-in. The model is a public ONNX export. It is
downloaded once into the app's model folder. --offline reads that folder
and does not use the network.

Long recordings are split at pauses, about 20 to 30 seconds each, then
decoded one chunk at a time. Token times are turned into word times and
shifted by the chunk start so speaker labels still line up.

This engine does not bias recognition toward known terms. Corrections
still run after the transcript lines are built.
"""

from __future__ import annotations

import gc
from pathlib import Path

from transcriber_pro.audio import SAMPLE_RATE, decode_mono_16k, duration_seconds
from transcriber_pro.chunking import normalize_quiet_chunk, split_on_pauses
from transcriber_pro.engines.base import SpeechResult, SpeechSegment
from transcriber_pro.errors import TranscriberError, looks_like_offline_miss, public_error
from transcriber_pro.paths import model_cache_dir
from transcriber_pro.progress import ProgressReporter, run_with_heartbeat
from transcriber_pro.repetition import filter_repeated_words
from transcriber_pro.settings import DOWNLOAD_HINTS, cpu_thread_count
from transcriber_pro.word_times import words_from_tokens

REPO_ID = "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
MODEL_NAME = "parakeet-tdt-0.6b-v3"
REQUIRED_FILES = (
    "encoder.int8.onnx",
    "decoder.int8.onnx",
    "joiner.int8.onnx",
    "tokens.txt",
)
_ALLOW = list(REQUIRED_FILES)


class ParakeetEngine:
    name = "parakeet"

    def __init__(self, *, model_name: str, offline: bool) -> None:
        self.model_name = model_name or MODEL_NAME
        self.offline = offline
        self._recognizer = None

    def transcribe(
        self,
        audio_path: Path,
        *,
        language: str,
        on_progress: ProgressReporter | None = None,
        hotwords: str | None = None,
    ) -> SpeechResult:
        # language and hotwords are accepted so this plug-in matches the
        # speech-engine slot. Parakeet does not take a language code, and
        # this version does not turn on engine-side biasing.
        del language, hotwords
        recognizer = self._load(on_progress)
        say(on_progress, "Reading the recording.")
        samples = decode_mono_16k(audio_path)
        duration = duration_seconds(samples, SAMPLE_RATE)
        chunks = split_on_pauses(samples, SAMPLE_RATE)
        say(on_progress, "Transcribing. Progress is how much of the recording is done.")
        segments: list[SpeechSegment] = []
        try:
            for chunk in chunks:
                words = self._decode_chunk(recognizer, chunk)
                if words:
                    kept = filter_repeated_words(words)
                    if kept:
                        text = " ".join(word.text.strip() for word in kept if word.text.strip())
                        if text:
                            segments.append(
                                SpeechSegment(
                                    start=kept[0].start,
                                    end=kept[-1].end,
                                    text=text,
                                    words=kept,
                                )
                            )
                if on_progress is not None and duration:
                    on_progress.fraction(chunk.end, duration, "Transcribing")
        except TranscriberError:
            raise
        except Exception as exc:
            raise TranscriberError(
                "Transcription stopped before the end of the file. "
                f"Reason: {public_error(exc)}"
            ) from exc
        if on_progress is not None and duration:
            on_progress.fraction(duration, duration, "Transcribing")
        return SpeechResult(
            segments=segments,
            duration_seconds=duration,
            language="en",
        )

    def close(self) -> None:
        recognizer = self._recognizer
        self._recognizer = None
        del recognizer
        gc.collect()

    def _decode_chunk(self, recognizer, chunk) -> list:
        stream = recognizer.create_stream()
        prepared = normalize_quiet_chunk(chunk.samples)
        stream.accept_waveform(SAMPLE_RATE, prepared)
        recognizer.decode_stream(stream)
        result = stream.result
        tokens = list(getattr(result, "tokens", None) or [])
        timestamps = list(getattr(result, "timestamps", None) or [])
        durations = getattr(result, "durations", None)
        words = words_from_tokens(
            tokens,
            timestamps,
            None if durations is None else list(durations),
            offset=chunk.start,
            chunk_end=chunk.end,
        )
        if words:
            return words
        text = " ".join(str(getattr(result, "text", "") or "").split())
        if not text:
            return []
        from transcriber_pro.transcript import TimedWord

        return [TimedWord(chunk.start, chunk.end, text)]

    def _load(self, on_progress: ProgressReporter | None):
        if self._recognizer is not None:
            return self._recognizer
        hint = DOWNLOAD_HINTS.get(self.model_name, "about 641 MB")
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
        model_dir = download_parakeet_model(offline=self.offline)
        say(
            on_progress,
            "Loading the speech model into memory. This can take a minute, "
            "and the next line may not appear until it finishes.",
        )

        def load():
            import sherpa_onnx

            return sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=str(model_dir / "encoder.int8.onnx"),
                decoder=str(model_dir / "decoder.int8.onnx"),
                joiner=str(model_dir / "joiner.int8.onnx"),
                tokens=str(model_dir / "tokens.txt"),
                num_threads=cpu_thread_count(),
                sample_rate=SAMPLE_RATE,
                decoding_method="greedy_search",
                provider="cpu",
                model_type="nemo_transducer",
            )

        try:
            self._recognizer = run_with_heartbeat(
                load,
                "Still loading the speech model.",
                on_progress,
            )
        except ImportError as exc:
            raise TranscriberError(
                "The Quality speech engine is not installed. Open the project folder, "
                "turn on the virtual environment, and run: python -m pip install -e ."
            ) from exc
        except Exception as exc:
            raise TranscriberError(
                f"Could not load the {self.model_name} speech model. "
                f"Reason: {public_error(exc)}"
            ) from exc
        say(on_progress, "Speech model is ready.")
        return self._recognizer


def download_parakeet_model(*, offline: bool) -> Path:
    """Fetch the four required files, or reuse the copy already on disk."""
    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise TranscriberError(
            "The model downloader is not installed. Open the project folder, "
            "turn on the virtual environment, and run: python -m pip install -e ."
        ) from exc
    cache = model_cache_dir() / "hub"
    try:
        model_path = Path(
            snapshot_download(
                repo_id=REPO_ID,
                cache_dir=str(cache),
                local_files_only=offline,
                allow_patterns=_ALLOW,
            )
        )
    except Exception as exc:
        if offline and looks_like_offline_miss(exc):
            raise TranscriberError(
                f"Offline mode could not find the {MODEL_NAME} speech model on this computer. "
                "Connect to the network, run the same command without --offline once so it can download, "
                "then try --offline again."
            ) from exc
        raise TranscriberError(
            f"Could not download the {MODEL_NAME} speech model. "
            "Check the network connection and run the command again. "
            "A download that stopped part way can continue on the next run. "
            f"Reason: {public_error(exc)}"
        ) from exc
    missing = [name for name in REQUIRED_FILES if not (model_path / name).is_file()]
    if missing:
        raise TranscriberError(
            "The Parakeet speech model on this computer is incomplete. "
            f"Missing: {', '.join(missing)}. "
            "Connect to the network and run the command again without --offline."
        )
    return model_path


def say(progress: ProgressReporter | None, text: str) -> None:
    if progress is not None:
        progress.message(text)
