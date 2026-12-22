"""Capability verdicts from mocked hardware. No model downloads and no audio."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from transcriber_pro.capability import (
    FIVE_MINUTE_SECONDS,
    NVIDIA_GPU_TIME_FACTOR,
    QUALITY_VS_FAST_HIGH,
    QUALITY_VS_FAST_LOW,
    REFERENCE_CLIP_SECONDS,
    REFERENCE_FAST_SECONDS,
    REFERENCE_LOGICAL_CPUS,
    VERDICT_OK,
    VERDICT_SLOW,
    VERDICT_WONT_FIT,
    MachineFacts,
    assess_mode,
    assess_modes,
    check_mode_fits,
    format_machine_report,
)
from transcriber_pro.cli import main
from transcriber_pro.engines.base import SpeechResult, SpeechSegment
from transcriber_pro.errors import TranscriberError
from transcriber_pro.pipeline import transcribe_file
from transcriber_pro.progress import ProgressReporter

_GIB = 1024 ** 3


def _facts(**overrides) -> MachineFacts:
    values = dict(
        logical_cpus=8,
        physical_cores=4,
        ram_bytes=32 * _GIB,
        available_ram_bytes=16 * _GIB,
        nvidia_gpu=False,
        gpu_names=(),
    )
    values.update(overrides)
    return MachineFacts(**values)


class _Speech:
    def __init__(self) -> None:
        self.calls = 0

    def transcribe(self, audio_path, *, language, on_progress=None, hotwords=None, vad_filter=True):
        self.calls += 1
        return SpeechResult(
            segments=[SpeechSegment(0.0, 1.0, "Hello.")],
            duration_seconds=1.0,
            language=language,
        )

    def close(self) -> None:
        return None


def _clip(tmp_path: Path) -> Path:
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")
    return audio


def test_constants_match_the_measured_run():
    assert REFERENCE_LOGICAL_CPUS == 8
    assert REFERENCE_CLIP_SECONDS == 5 * 60 + 44
    assert REFERENCE_FAST_SECONDS == 2 * 60 + 46
    assert FIVE_MINUTE_SECONDS == 5 * 60
    assert QUALITY_VS_FAST_LOW == 3
    assert QUALITY_VS_FAST_HIGH == 5
    assert NVIDIA_GPU_TIME_FACTOR == 1


def test_reference_laptop_is_ok_for_both_modes():
    quality, fast = assess_modes(_facts())
    assert (quality.verdict, fast.verdict) == (VERDICT_OK, VERDICT_OK)
    assert quality.reason == "" and fast.reason == ""
    assert quality.model == "distil-large-v3.5"
    assert fast.model == "small.en"
    # 5:00 * (2:46 / 5:44) = 300 * 166 / 344 = 144.77, rounded to 145 seconds.
    assert fast.seconds_low == fast.seconds_high == 145
    assert quality.seconds_low == 145 * QUALITY_VS_FAST_LOW
    assert quality.seconds_high == 145 * QUALITY_VS_FAST_HIGH
    text = format_machine_report(_facts())
    assert "Quality (distil-large-v3.5): OK" in text
    assert "Fast (small.en): OK" in text
    assert "About 2 minutes 25 seconds" in text
    assert "About 7 minutes 15 seconds to 12 minutes 5 seconds" in text
    assert "estimate: not timed, about 3 to 5 times Fast" in text
    assert "scaled from 2:46 for a 5:44 recording" in text
    assert "won't fit" not in text


def test_nvidia_gpu_does_not_change_the_estimate_or_the_verdict():
    plain = assess_modes(_facts())
    with_gpu = assess_modes(_facts(nvidia_gpu=True, gpu_names=("Example GPU",)))
    assert plain[0].seconds_low == with_gpu[0].seconds_low
    assert plain[0].seconds_high == with_gpu[0].seconds_high
    assert plain[1].seconds_low == with_gpu[1].seconds_low
    assert plain[0].verdict == with_gpu[0].verdict == VERDICT_OK
    text = format_machine_report(_facts(nvidia_gpu=True, gpu_names=("Example GPU",)))
    assert "NVIDIA graphics card: yes (Example GPU)" in text
    assert "does not change these times" in text


def test_half_the_logical_processors_doubles_the_time():
    fast = assess_mode("fast", _facts(logical_cpus=4, physical_cores=4))
    assert fast.verdict == VERDICT_OK
    # (8 / 4) * 144.77 = 289.53, rounded to 290 seconds.
    assert fast.seconds_low == 290


def test_two_cores_is_slow_and_the_job_still_runs(monkeypatch, tmp_path):
    facts = _facts(logical_cpus=8, physical_cores=2)
    assert assess_mode("fast", facts).verdict == VERDICT_SLOW
    assert assess_mode("quality", facts).verdict == VERDICT_SLOW
    assert "2 cores" in assess_mode("fast", facts).reason
    # Time follows logical processors, so 8 logical stays at the reference 145.
    assert assess_mode("fast", facts).seconds_low == 145
    check_mode_fits("quality", facts)

    monkeypatch.setattr("transcriber_pro.capability.read_machine_facts", lambda: facts)
    engine = _Speech()
    buf = io.StringIO()
    result = transcribe_file(
        _clip(tmp_path),
        mode="fast",
        speakers=False,
        speech_engine=engine,
        progress=ProgressReporter(stream=buf),
    )
    assert engine.calls == 1
    assert result.output_path.is_file()
    warning = buf.getvalue().splitlines()[0]
    assert warning.startswith("Warning:")
    assert "2 cores" in warning


def test_low_free_memory_will_not_fit_and_suggests_fast():
    cramped = _facts(available_ram_bytes=_GIB)
    quality = assess_mode("quality", cramped)
    fast = assess_mode("fast", cramped)
    assert quality.verdict == VERDICT_WONT_FIT
    assert fast.verdict == VERDICT_WONT_FIT
    assert "Try Fast" in quality.reason
    assert "3.0 GB" in quality.reason
    assert "1.0 GB" in quality.reason
    assert "Try Fast" not in fast.reason
    assert "Close other programs" in fast.reason
    with pytest.raises(TranscriberError, match="Try Fast"):
        check_mode_fits("quality", cramped)
    with pytest.raises(TranscriberError, match="--force"):
        check_mode_fits("fast", cramped)

    # 2.5 GB free: Quality will not fit, Fast is only tight.
    tight = _facts(available_ram_bytes=int(2.5 * _GIB))
    assert assess_mode("quality", tight).verdict == VERDICT_WONT_FIT
    assert "Try Fast" in assess_mode("quality", tight).reason
    assert assess_mode("fast", tight).verdict == VERDICT_SLOW


def test_ram_a_little_under_the_sticker_does_not_flip_the_verdict():
    # A 16 GB PC often reports about 15.6 GB. That should still count as enough.
    sixteen = _facts(ram_bytes=int(15.6 * _GIB), available_ram_bytes=10 * _GIB)
    assert assess_mode("quality", sixteen).verdict == VERDICT_OK
    assert assess_mode("fast", sixteen).verdict == VERDICT_OK
    # An 8 GB PC often reports about 7.7 GB. Fast still fits. Quality is tight.
    eight = _facts(ram_bytes=int(7.7 * _GIB), available_ram_bytes=6 * _GIB)
    assert assess_mode("fast", eight).verdict == VERDICT_OK
    quality = assess_mode("quality", eight)
    assert quality.verdict == VERDICT_SLOW
    assert "7.7 GB" in quality.reason


def test_tiny_installed_memory_will_not_fit_quality():
    facts = _facts(ram_bytes=3 * _GIB, available_ram_bytes=None)
    quality = assess_mode("quality", facts)
    assert quality.verdict == VERDICT_WONT_FIT
    assert "3.0 GB of memory" in quality.reason
    assert assess_mode("fast", facts).verdict == VERDICT_SLOW


def test_missing_hardware_facts_do_not_refuse():
    facts = MachineFacts(None, None, None, None, False, ())
    quality, fast = assess_modes(facts)
    assert quality.verdict == VERDICT_OK
    assert fast.verdict == VERDICT_OK
    assert fast.seconds_low == 145


def test_force_runs_when_the_mode_will_not_fit(monkeypatch, tmp_path):
    facts = _facts(available_ram_bytes=_GIB)
    monkeypatch.setattr("transcriber_pro.capability.read_machine_facts", lambda: facts)
    engine = _Speech()
    buf = io.StringIO()
    with pytest.raises(TranscriberError, match="Try Fast"):
        transcribe_file(
            _clip(tmp_path),
            mode="quality",
            speakers=False,
            speech_engine=engine,
            progress=ProgressReporter(stream=buf),
        )
    assert engine.calls == 0

    result = transcribe_file(
        _clip(tmp_path),
        mode="quality",
        speakers=False,
        force=True,
        speech_engine=engine,
        progress=ProgressReporter(stream=buf),
    )
    assert engine.calls == 1
    assert result.output_path.is_file()
    assert "continuing because --force was set" in buf.getvalue()


def test_cli_stops_and_force_overrides(monkeypatch, tmp_path, capsys):
    facts = _facts(available_ram_bytes=int(2.5 * _GIB))
    monkeypatch.setattr("transcriber_pro.capability.read_machine_facts", lambda: facts)
    built = {"n": 0}

    def builder(*args, **kwargs):
        built["n"] += 1
        return _Speech()

    monkeypatch.setattr("transcriber_pro.pipeline.build_speech_engine", builder)
    audio = str(_clip(tmp_path))
    stopped = main(["transcribe", audio, "--mode", "quality", "--no-speakers"])
    err = capsys.readouterr().err
    assert stopped == 2
    assert built["n"] == 0
    assert "Try Fast" in err
    assert "--force" in err

    forced = main(["transcribe", audio, "--mode", "quality", "--no-speakers", "--force"])
    forced_err = capsys.readouterr().err
    assert forced == 0
    assert built["n"] == 1
    assert "continuing because --force was set" in forced_err
