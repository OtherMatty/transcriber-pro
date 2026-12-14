"""Speaker audio is decoded once, so an m4a does not come back short."""

import shutil
import subprocess
from pathlib import Path

import pytest

from transcriber_pro.engines.pyannote_engine import (
    DIARIZATION_SAMPLE_RATE,
    prepare_diarization_audio,
)

# The failure on a 48 kHz stereo AAC file was a 10 second chunk that
# contained 477888 samples instead of 480000. A prepared buffer is 16 kHz,
# so 10 seconds is exactly 160000 samples.
_TEN_SECONDS = 10 * DIARIZATION_SAMPLE_RATE


def _stereo_aac(path: Path, seconds: int = 12) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.fail("ffmpeg is required for this test")
    completed = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:sample_rate=48000:duration={seconds}",
            "-ac",
            "2",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            str(path),
        ],
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace")
        pytest.fail(detail)


def test_an_aac_m4a_becomes_16khz_mono_with_exact_chunk_lengths(tmp_path):
    audio = tmp_path / "kitchen.m4a"
    _stereo_aac(audio)
    prepared = prepare_diarization_audio(audio)
    assert prepared.sample_rate == 16000
    assert prepared.sample_count >= _TEN_SECONDS
    ten_seconds = prepared.samples[:_TEN_SECONDS]
    assert len(ten_seconds) == 160000
    # The old reader expected 480000 samples at 48 kHz and got 477888.
    assert len(ten_seconds) != 477888
    duration = prepared.sample_count / prepared.sample_rate
    assert 11.0 < duration < 13.5
