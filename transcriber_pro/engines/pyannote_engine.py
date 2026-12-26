"""pyannote speaker-diarization-community-1.

CUDA is used when the run asks for it and PyTorch can see a GPU. A CPU-only
PyTorch build stays on the CPU. The library's telemetry is turned off in
runtime.prepare_runtime before this module is imported. This engine never
imports or calls the pyannoteAI cloud client. Voice embeddings are not kept.
"""

from __future__ import annotations

import array
import gc
import shutil
import subprocess
from pathlib import Path

from transcriber_pro.engines.base import DiarizationResult
from transcriber_pro.errors import TranscriberError, looks_like_offline_miss, public_error
from transcriber_pro.progress import ProgressReporter, run_with_heartbeat
from transcriber_pro.settings import PYANNOTE_MODEL, cpu_thread_count
from transcriber_pro.transcript import SpeakerTurn

# pyannote's own file reader asks for a fixed number of samples and can get
# fewer from AAC in an m4a (477888 instead of 480000 for 10 seconds at
# 48 kHz). Decoding the whole file to 16 kHz mono first avoids that.
DIARIZATION_SAMPLE_RATE = 16000


class PreparedAudio:
    """One mono waveform at DIARIZATION_SAMPLE_RATE. samples is float32."""

    def __init__(self, samples: array.array, sample_rate: int) -> None:
        self.samples = samples
        self.sample_rate = sample_rate

    @property
    def sample_count(self) -> int:
        return len(self.samples)


def prepare_diarization_audio(audio_path: Path) -> PreparedAudio:
    """Decode the whole recording to 16 kHz mono float32.

    Ten seconds of this buffer is exactly 160000 samples, because the
    samples are already in memory. The reader is not asked to pull a
    time range back out of an AAC file.
    """
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise TranscriberError(
            "Speaker recognition needs ffmpeg. The steps are in docs/SETUP-WINDOWS.md."
        )
    completed = subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(audio_path),
            "-ac",
            "1",
            "-ar",
            str(DIARIZATION_SAMPLE_RATE),
            "-f",
            "f32le",
            "-acodec",
            "pcm_f32le",
            "pipe:1",
        ],
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        detail = " ".join(detail.split())
        if len(detail) > 300:
            detail = detail[:300] + "..."
        raise TranscriberError(
            "Could not decode this file for speaker recognition. "
            f"Reason: {detail or 'ffmpeg failed'}"
        )
    samples = array.array("f")
    if len(completed.stdout) % samples.itemsize != 0:
        raise TranscriberError(
            "Speaker recognition got a broken audio buffer from ffmpeg."
        )
    samples.frombytes(completed.stdout)
    if not samples:
        raise TranscriberError(
            "Speaker recognition found no audio in this file."
        )
    return PreparedAudio(samples, DIARIZATION_SAMPLE_RATE)


class PyannoteCommunityEngine:
    name = "pyannote"

    def __init__(self, *, token: str, offline: bool, device: str = "cpu") -> None:
        self.token = token
        self.offline = offline
        self.device = device if device in {"cpu", "cuda"} else "cpu"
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
            target = self.device
            if target == "cuda" and not torch.cuda.is_available():
                target = "cpu"
                self.device = "cpu"
                say(
                    on_progress,
                    "Speaker recognition is using the CPU because this PyTorch "
                    "build does not have CUDA.",
                )
            try:
                pipeline.to(torch.device(target))
            except Exception:
                if target != "cuda":
                    raise
                pipeline.to(torch.device("cpu"))
                self.device = "cpu"
                say(
                    on_progress,
                    "Speaker recognition is using the CPU because the GPU "
                    "could not load the speaker model.",
                )
            else:
                self.device = target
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
        prepared = prepare_diarization_audio(audio_path)
        payload = _waveform_payload(prepared)
        try:
            from pyannote.audio.pipelines.utils.hook import ProgressHook

            with ProgressHook() as hook:
                return pipeline(payload, hook=hook)
        except TranscriberError:
            raise
        except TypeError as exc:
            if "hook" not in str(exc):
                raise
            return pipeline(payload)
        except Exception as exc:
            raise TranscriberError(_speaker_run_message(exc)) from exc


def _waveform_payload(prepared: PreparedAudio) -> dict:
    """The in-memory audio pyannote accepts. Shape is (1, samples)."""
    import torch

    waveform = torch.tensor(prepared.samples, dtype=torch.float32).unsqueeze(0)
    if waveform.shape[0] != 1 or waveform.shape[1] != prepared.sample_count:
        raise TranscriberError("Speaker recognition built an unexpected audio buffer.")
    return {"waveform": waveform, "sample_rate": prepared.sample_rate}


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
