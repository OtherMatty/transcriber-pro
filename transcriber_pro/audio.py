"""Decode a recording to 16 kHz mono float32 PCM.

Parakeet expects that shape. PyAV is already installed with faster-whisper,
and its wheel bundles the ffmpeg libraries, so this path does not need a
separate ffmpeg install. Speaker recognition still uses ffmpeg, because
that is the path that was tested with pyannote.
"""

from __future__ import annotations

import array
from pathlib import Path

from transcriber_pro.errors import TranscriberError, public_error

SAMPLE_RATE = 16000


def decode_mono_16k(audio_path: Path) -> array.array:
    """Return float32 samples at 16 kHz, one channel.

    Stereo is mixed down. Other sample rates are resampled. An empty
    result is an error the user can act on.
    """
    try:
        import av
        from av.audio.resampler import AudioResampler
    except ImportError as exc:
        raise TranscriberError(
            "The audio reader is not installed. Open the project folder, "
            "turn on the virtual environment, and run: python -m pip install -e ."
        ) from exc

    samples = array.array("f")
    try:
        container = av.open(str(audio_path))
    except Exception as exc:
        raise TranscriberError(
            "Could not read this file as audio or video. "
            f"Reason: {public_error(exc)}"
        ) from exc

    try:
        stream = next((item for item in container.streams if item.type == "audio"), None)
        if stream is None:
            raise TranscriberError("This file has no audio track.")
        resampler = AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
        for frame in container.decode(stream):
            frame.pts = None
            for converted in resampler.resample(frame):
                _extend_float32(samples, converted)
        for converted in resampler.resample(None):
            _extend_float32(samples, converted)
    except TranscriberError:
        raise
    except Exception as exc:
        raise TranscriberError(
            "Could not read this file as audio or video. "
            f"Reason: {public_error(exc)}"
        ) from exc
    finally:
        container.close()

    if not samples:
        raise TranscriberError("This file has no audio samples.")
    return samples


def duration_seconds(samples: array.array, sample_rate: int = SAMPLE_RATE) -> float:
    if sample_rate <= 0:
        return 0.0
    return len(samples) / float(sample_rate)


def _extend_float32(samples: array.array, frame) -> None:
    plane = frame.to_ndarray()
    flat = plane.reshape(-1)
    samples.extend(float(value) for value in flat)
