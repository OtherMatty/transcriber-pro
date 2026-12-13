"""pyannote speaker-diarization-community-1, on the CPU.

The library's telemetry is turned off in runtime.prepare_runtime before this
module is imported. This engine never imports or calls the pyannoteAI cloud
client. Voice embeddings are not kept.
"""

from __future__ import annotations

import gc
from pathlib import Path

from transcriber_pro.engines.base import DiarizationResult
from transcriber_pro.errors import TranscriberError, looks_like_offline_miss, public_error
from transcriber_pro.progress import ProgressReporter, run_with_heartbeat
from transcriber_pro.settings import PYANNOTE_MODEL, cpu_thread_count
from transcriber_pro.transcript import SpeakerTurn


class PyannoteCommunityEngine:
    name = "pyannote"

    def __init__(self, *, token: str, offline: bool) -> None:
        self.token = token
        self.offline = offline
        self._pipeline = None

    def diarize(
        self,
        audio_path: Path,
        *,
        on_progress: ProgressReporter | None = None,
    ) -> DiarizationResult:
        pipeline = self._load(on_progress)
        say(
            on_progress,
            "Recognizing speakers. On a 4-core laptop this can take about as long "
            "as the recording. A progress bar should move while it works.",
        )
        output = self._apply(pipeline, audio_path)
        turns = turns_from_output(output)
        # speaker_embeddings may be on the output. Do not store the array.
        available = embeddings_were_returned(output)
        del output
        return DiarizationResult(turns=turns, embeddings_available=available)

    def close(self) -> None:
        self._pipeline = None
        gc.collect()

    def _load(self, on_progress: ProgressReporter | None):
        if self._pipeline is not None:
            return self._pipeline
        say(
            on_progress,
            "Speaker model: pyannote community-1 (about 40 MB of model files, "
            "plus the libraries installed earlier). The first run downloads it.",
        )
        try:
            import torch
            from pyannote.audio import Pipeline
        except ImportError as exc:
            raise TranscriberError(
                "Speaker recognition is not installed. The words can still be transcribed "
                "with --no-speakers. To install speakers, turn on the virtual environment "
                "and run: python -m pip install -e ."
            ) from exc

        torch.set_num_threads(cpu_thread_count())

        def load():
            # token= is the pyannote.audio 4 argument. HF_HOME is already set.
            pipeline = Pipeline.from_pretrained(PYANNOTE_MODEL, token=self.token)
            if pipeline is None:
                raise TranscriberError(
                    "The speaker model did not load. Accept the terms at "
                    "https://huggingface.co/pyannote/speaker-diarization-community-1 "
                    "while logged into the same account as the token."
                )
            pipeline.to(torch.device("cpu"))
            return pipeline

        try:
            self._pipeline = run_with_heartbeat(
                load,
                "Still loading the speaker model.",
                on_progress,
            )
        except TranscriberError:
            raise
        except Exception as exc:
            if self.offline and looks_like_offline_miss(exc):
                raise TranscriberError(
                    "Offline mode could not find the speaker model on this computer. "
                    "Connect to the network, run once without --offline, then try again."
                ) from exc
            raise TranscriberError(_speaker_load_message(exc)) from exc
        say(on_progress, "Speaker model is ready.")
        return self._pipeline

    def _apply(self, pipeline, audio_path: Path):
        try:
            from pyannote.audio.pipelines.utils.hook import ProgressHook

            with ProgressHook() as hook:
                return pipeline(str(audio_path), hook=hook)
        except TranscriberError:
            raise
        except TypeError:
            return pipeline(str(audio_path))
        except Exception as exc:
            raise TranscriberError(_speaker_run_message(exc)) from exc


def turns_from_output(output: object) -> list[SpeakerTurn]:
    """Read exclusive turns when the model provides them, else the regular ones.

    Exclusive turns have one speaker at a time, which is what we match to
    transcript lines. Supports itertracks (the stable API) and a plain list
    of (turn, speaker) or (turn, track, speaker).
    """
    annotation = getattr(output, "exclusive_speaker_diarization", None)
    if annotation is None:
        annotation = getattr(output, "speaker_diarization", None)
    if annotation is None:
        annotation = output
    turns: list[SpeakerTurn] = []
    if hasattr(annotation, "itertracks"):
        for turn, _track, speaker in annotation.itertracks(yield_label=True):
            turns.append(
                SpeakerTurn(
                    start=float(turn.start),
                    end=float(turn.end),
                    speaker_id=str(speaker),
                )
            )
        return turns
    for item in annotation:
        if len(item) == 2:
            turn, speaker = item
        elif len(item) >= 3:
            turn, _track, speaker = item[0], item[1], item[2]
        else:
            continue
        turns.append(
            SpeakerTurn(
                start=float(turn.start),
                end=float(turn.end),
                speaker_id=str(speaker),
            )
        )
    return turns


def embeddings_were_returned(output: object) -> bool:
    """True when the engine offered voice embeddings. The array is not kept."""
    return getattr(output, "speaker_embeddings", None) is not None


def say(progress: ProgressReporter | None, text: str) -> None:
    if progress is not None:
        progress.message(text)


def _speaker_load_message(exc: BaseException) -> str:
    reason = public_error(exc)
    hint = _hint(reason)
    return f"Could not load the speaker model.{hint} Reason: {reason}"


def _speaker_run_message(exc: BaseException) -> str:
    reason = public_error(exc)
    hint = _hint(reason)
    return f"Speaker recognition stopped.{hint} Reason: {reason}"


def _hint(reason: str) -> str:
    low = reason.lower()
    if "ffmpeg" in low or "torchcodec" in low or "libav" in low:
        return (
            " Speaker recognition needs ffmpeg (the shared build). "
            "The steps are in docs/SETUP-WINDOWS.md."
        )
    if any(word in low for word in ("403", "401", "gated", "unauthorized", "restricted")):
        return (
            " Open https://huggingface.co/pyannote/speaker-diarization-community-1 "
            "while logged in, accept the terms, and check that the token is from that same account."
        )
    return ""
