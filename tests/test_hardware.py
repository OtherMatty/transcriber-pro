"""Device and precision choices, with CUDA mocked on and off.

No model downloads. CTranslate2 and PyTorch are not required.
"""

from __future__ import annotations

import io
import os
from pathlib import Path

import pytest

from transcriber_pro.capability import MachineFacts, format_machine_report
from transcriber_pro.cli import main
from transcriber_pro.config import read_hf_token, read_runtime_overrides, resolve_runtime_request
from transcriber_pro.engines.base import SpeechResult, SpeechSegment
from transcriber_pro.errors import TranscriberError
from transcriber_pro.hardware import (
    CudaSupport,
    auto_choice_summary,
    describe_runtime,
    resolve_runtime,
)
from transcriber_pro.pipeline import transcribe_file
from transcriber_pro.progress import ProgressReporter

_GIB = 1024 ** 3
TOKEN = "hf_unit_test_not_a_real_token_123456"


def _cpu() -> CudaSupport:
    return CudaSupport(
        speech_cuda=False,
        speaker_cuda=False,
        speech_compute_types=(),
        cpu_compute_types=("float32", "int8", "int8_float32"),
        cuda_device_count=0,
        cuda_runtime_available=False,
    )


def _gpu(*, speakers: bool = True, float16: bool = True, float32: bool = True) -> CudaSupport:
    types = ["int8", "int8_float16", "int8_float32"]
    if float32:
        types.append("float32")
    if float16:
        types.append("float16")
    return CudaSupport(
        speech_cuda=True,
        speaker_cuda=speakers,
        speech_compute_types=tuple(sorted(types)),
        cpu_compute_types=("float32", "int8", "int8_float32"),
        cuda_device_count=1,
        cuda_runtime_available=True,
    )


def _gpu_missing_runtime() -> CudaSupport:
    return CudaSupport(
        speech_cuda=False,
        speaker_cuda=False,
        speech_compute_types=(),
        cpu_compute_types=("float32", "int8", "int8_float32"),
        cuda_device_count=1,
        cuda_runtime_available=False,
    )


def _facts() -> MachineFacts:
    return MachineFacts(
        logical_cpus=8,
        physical_cores=4,
        ram_bytes=32 * _GIB,
        available_ram_bytes=16 * _GIB,
        nvidia_gpu=False,
        gpu_names=(),
    )


class _Speech:
    def transcribe(self, audio_path, *, language, on_progress=None):
        return SpeechResult(
            segments=[SpeechSegment(0.0, 1.0, "Hello.")],
            duration_seconds=1.0,
            language=language,
        )

    def close(self) -> None:
        return None


def test_auto_on_cpu_keeps_int8():
    plan = resolve_runtime("auto", "auto", support=_cpu())
    assert plan.speech_device == "cpu"
    assert plan.compute_type == "int8"
    assert plan.speaker_device == "cpu"
    assert plan.speaker_note is None
    assert describe_runtime(plan, speakers=False) == "Speech: CPU, int8."


def test_auto_on_gpu_uses_float32_and_cuda_speakers():
    plan = resolve_runtime("auto", "auto", support=_gpu())
    assert plan.speech_device == "cuda"
    assert plan.compute_type == "float32"
    assert plan.speaker_device == "cuda"
    assert "float16" in plan.compute_fallbacks
    text = describe_runtime(plan, speakers=True)
    assert text == "Speech: GPU, float32. Speakers: GPU."


def test_gpu_auto_falls_back_to_float16_when_float32_is_missing():
    plan = resolve_runtime("auto", "auto", support=_gpu(float32=False))
    assert plan.speech_device == "cuda"
    assert plan.compute_type == "float16"


def test_gpu_auto_falls_back_to_int8_float16_when_float32_and_float16_are_missing():
    plan = resolve_runtime("auto", "auto", support=_gpu(float16=False, float32=False))
    assert plan.speech_device == "cuda"
    assert plan.compute_type == "int8_float16"


def test_explicit_gpu_float16_is_honored():
    plan = resolve_runtime("gpu", "float16", support=_gpu())
    assert plan.speech_device == "cuda"
    assert plan.compute_type == "float16"
    assert "int8_float16" in plan.compute_fallbacks
    text = describe_runtime(plan, speakers=True)
    assert text == "Speech: GPU, float16. Speakers: GPU."


def test_explicit_gpu_float32_is_honored():
    plan = resolve_runtime("gpu", "float32", support=_gpu())
    assert plan.speech_device == "cuda"
    assert plan.compute_type == "float32"


def test_cpu_float32_is_honored():
    plan = resolve_runtime("cpu", "float32", support=_gpu())
    assert plan.speech_device == "cpu"
    assert plan.compute_type == "float32"
    assert plan.speaker_device == "cpu"


def test_explicit_gpu_without_cuda_is_a_clear_error():
    with pytest.raises(TranscriberError, match="CTranslate2 did not find CUDA"):
        resolve_runtime("gpu", "auto", support=_cpu())


def test_auto_falls_back_to_cpu_when_gpu_is_present_but_cublas_is_missing():
    plan = resolve_runtime("auto", "auto", support=_gpu_missing_runtime())
    assert plan.speech_device == "cpu"
    assert plan.compute_type == "int8"
    assert plan.speaker_device == "cpu"
    assert describe_runtime(plan, speakers=False) == "Speech: CPU, int8."


def test_explicit_gpu_without_cublas_is_a_clear_error():
    from transcriber_pro.hardware import cuda_runtime_library_name

    library = cuda_runtime_library_name()
    with pytest.raises(TranscriberError, match=library) as caught:
        resolve_runtime("gpu", "auto", support=_gpu_missing_runtime())
    message = str(caught.value)
    assert "CUDA 12 runtime" in message
    assert "--device cpu" in message
    assert "CTranslate2 did not find CUDA" not in message


def test_gpu_speech_with_cpu_only_pytorch_falls_back_for_speakers():
    plan = resolve_runtime("auto", "auto", support=_gpu(speakers=False))
    assert plan.speech_device == "cuda"
    assert plan.speaker_device == "cpu"
    assert plan.speaker_note is not None
    assert "PyTorch" in plan.speaker_note
    assert "CPU" in plan.speaker_note
    text = describe_runtime(plan, speakers=True)
    assert "Speakers: CPU." in text
    assert "PyTorch" in text


def test_capability_report_shows_cuda_overrides_and_auto_choice():
    support = _gpu(speakers=False)
    from transcriber_pro.config import RuntimeOverrides

    text = format_machine_report(
        _facts(),
        support=support,
        overrides=RuntimeOverrides(device="cpu", precision="float32"),
    )
    assert "8 logical, 4 cores" in text
    assert "Speech CUDA (CTranslate2): yes" in text
    assert "Speaker CUDA (PyTorch): no" in text
    assert "config.txt: device = cpu, precision = float32" in text
    assert "auto will pick:" in text
    assert "GPU, float32" in text
    assert "PyTorch" in text
    cpu_text = format_machine_report(
        _facts(),
        support=_cpu(),
        overrides=RuntimeOverrides(),
    )
    assert "Speech CUDA (CTranslate2): no" in cpu_text
    assert "Speaker CUDA (PyTorch): no" in cpu_text
    assert "config.txt: no device or precision override" in cpu_text
    assert "CPU, int8" in cpu_text
    assert auto_choice_summary(_cpu()).startswith("speech CPU, int8")
    missing = format_machine_report(
        MachineFacts(
            logical_cpus=8,
            physical_cores=4,
            ram_bytes=32 * _GIB,
            available_ram_bytes=16 * _GIB,
            nvidia_gpu=True,
            gpu_names=("Example GPU",),
        ),
        support=_gpu_missing_runtime(),
        overrides=RuntimeOverrides(),
    )
    assert "NVIDIA graphics card: yes (Example GPU)" in missing
    assert "Speech CUDA (CTranslate2): no" in missing
    assert "CUDA 12 runtime" in missing
    assert "auto will pick: speech CPU, int8" in missing
    from transcriber_pro.hardware import cuda_runtime_library_name

    assert cuda_runtime_library_name() in missing


def test_config_txt_sets_device_and_precision_and_cli_wins(monkeypatch):
    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text(
        f"hf_token={TOKEN}\ndevice = cpu\nprecision = float32\n",
        encoding="utf-8",
    )
    assert read_hf_token() == TOKEN
    overrides = read_runtime_overrides()
    assert overrides.device == "cpu"
    assert overrides.precision == "float32"
    device, precision, _ = resolve_runtime_request(None, None)
    assert (device, precision) == ("cpu", "float32")
    device, precision, _ = resolve_runtime_request("gpu", "int8")
    assert (device, precision) == ("gpu", "int8")
    device, precision, _ = resolve_runtime_request("auto", None)
    assert (device, precision) == ("auto", "float32")


def test_invalid_config_device_is_refused():
    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text("device = tpu\n", encoding="utf-8")
    with pytest.raises(TranscriberError, match="device = tpu"):
        read_runtime_overrides()


def test_cli_forwards_device_and_precision(monkeypatch, tmp_path):
    seen: dict = {}

    def fake(path, **kwargs):
        seen.update(kwargs)

    monkeypatch.setattr("transcriber_pro.cli.transcribe_file", fake)
    audio = tmp_path / "talk.wav"
    assert main(["transcribe", str(audio), "--device", "cpu", "--precision", "float32"]) == 0
    assert seen["device"] == "cpu"
    assert seen["precision"] == "float32"


def test_transcribe_uses_config_when_cli_omits_flags(monkeypatch, tmp_path):
    Path(os.environ["TRANSCRIBER_PRO_CONFIG"]).write_text(
        "device = cpu\nprecision = float32\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(device, precision, support=_gpu()),
    )
    buf = io.StringIO()
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")
    result = transcribe_file(
        audio,
        mode="fast",
        speakers=False,
        speech_engine=_Speech(),
        progress=ProgressReporter(stream=buf),
    )
    assert "Speech: CPU, float32." in buf.getvalue()
    text = result.output_path.read_text(encoding="utf-8")
    assert "Device: CPU, float32" in text


def test_cli_flag_overrides_config_txt(monkeypatch, tmp_path):
    Path(os.environ["TRANSCRIBER_PRO_CONFIG"]).write_text(
        "device = cpu\nprecision = float32\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(device, precision, support=_gpu()),
    )
    buf = io.StringIO()
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")
    transcribe_file(
        audio,
        mode="fast",
        speakers=False,
        device="gpu",
        precision="int8",
        speech_engine=_Speech(),
        progress=ProgressReporter(stream=buf),
    )
    assert "Speech: GPU, int8_float16." in buf.getvalue()


def test_explicit_gpu_without_cublas_stops_before_transcription(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(
            device, precision, support=_gpu_missing_runtime()
        ),
    )
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")

    class Speech:
        def __init__(self) -> None:
            self.calls = 0

        def transcribe(self, audio_path, *, language, on_progress=None):
            self.calls += 1
            raise AssertionError("should not start")

        def close(self) -> None:
            return None

    speech = Speech()
    with pytest.raises(TranscriberError, match="CUDA 12 runtime"):
        transcribe_file(
            audio,
            mode="fast",
            speakers=False,
            device="gpu",
            speech_engine=speech,
            progress=ProgressReporter(stream=io.StringIO()),
        )
    assert speech.calls == 0


def test_auto_transcribe_uses_gpu_float32(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(device, precision, support=_gpu()),
    )
    buf = io.StringIO()
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")
    result = transcribe_file(
        audio,
        mode="fast",
        speakers=False,
        speech_engine=_Speech(),
        progress=ProgressReporter(stream=buf),
    )
    assert "Speech: GPU, float32." in buf.getvalue()
    text = result.output_path.read_text(encoding="utf-8")
    assert "Device: GPU, float32" in text


def test_explicit_float16_transcribe_still_uses_gpu_float16(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(device, precision, support=_gpu()),
    )
    buf = io.StringIO()
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")
    transcribe_file(
        audio,
        mode="fast",
        speakers=False,
        device="gpu",
        precision="float16",
        speech_engine=_Speech(),
        progress=ProgressReporter(stream=buf),
    )
    assert "Speech: GPU, float16." in buf.getvalue()


def test_auto_transcribe_uses_cpu_when_cublas_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(
            device, precision, support=_gpu_missing_runtime()
        ),
    )
    buf = io.StringIO()
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")
    result = transcribe_file(
        audio,
        mode="fast",
        speakers=False,
        speech_engine=_Speech(),
        progress=ProgressReporter(stream=buf),
    )
    assert "Speech: CPU, int8." in buf.getvalue()
    assert "GPU" not in buf.getvalue()
    assert result.output_path.is_file()


def test_windows_dll_directory_helper_finds_pip_cuda_folders(tmp_path, monkeypatch):
    from transcriber_pro import hardware

    site_packages = tmp_path / "site-packages"
    cublas = site_packages / "nvidia" / "cublas" / "bin"
    cudnn = site_packages / "nvidia" / "cudnn" / "bin"
    torch_lib = site_packages / "torch" / "lib"
    cublas.mkdir(parents=True)
    cudnn.mkdir(parents=True)
    torch_lib.mkdir(parents=True)
    (site_packages / "nvidia" / "cuda_runtime" / "bin").mkdir(parents=True)

    found = hardware.windows_cuda_dll_directories([site_packages])
    assert found == [cublas, cudnn, torch_lib]

    added: list[str] = []

    def fake_add(path: str):
        added.append(path)
        return object()

    monkeypatch.setattr(hardware.os, "add_dll_directory", fake_add, raising=False)
    monkeypatch.setenv("PATH", "C:\\Windows\\System32")
    registered = hardware.prepare_windows_cuda_dll_directories(
        [site_packages],
        windows=True,
    )
    assert registered == [cublas, cudnn, torch_lib]
    assert added == [str(cublas), str(cudnn), str(torch_lib)]
    path_value = os.environ["PATH"]
    assert path_value.startswith(str(torch_lib))
    assert str(cublas) in path_value
    assert str(cudnn) in path_value
    again = hardware.prepare_windows_cuda_dll_directories(
        [site_packages],
        windows=True,
    )
    assert again == registered
    assert added == [str(cublas), str(cudnn), str(torch_lib)]
    skipped = hardware.prepare_windows_cuda_dll_directories(
        [site_packages],
        windows=False,
    )
    assert skipped == []


def test_detect_cuda_support_requires_the_runtime_library(monkeypatch):
    import transcriber_pro.hardware as hardware

    class FakeCt2:
        @staticmethod
        def get_cuda_device_count():
            return 1

        @staticmethod
        def get_supported_compute_types(device):
            if device == "cuda":
                return {"float16", "int8_float16"}
            return {"int8", "float32"}

    monkeypatch.setattr(hardware, "prepare_windows_cuda_dll_directories", lambda **kwargs: [])
    monkeypatch.setattr(hardware, "cuda_runtime_loadable", lambda **kwargs: False)
    monkeypatch.setitem(__import__("sys").modules, "ctranslate2", FakeCt2)
    support = hardware.detect_cuda_support()
    assert support.cuda_device_count == 1
    assert support.cuda_runtime_available is False
    assert support.speech_cuda is False
    assert support.cuda_runtime_missing is True


def test_explicit_gpu_on_a_cpu_machine_stops_before_transcription(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "transcriber_pro.pipeline.resolve_runtime",
        lambda device, precision: resolve_runtime(device, precision, support=_cpu()),
    )
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")

    class Speech:
        def __init__(self) -> None:
            self.calls = 0

        def transcribe(self, audio_path, *, language, on_progress=None):
            self.calls += 1
            raise AssertionError("should not start")

        def close(self) -> None:
            return None

    speech = Speech()
    with pytest.raises(TranscriberError, match="did not find CUDA"):
        transcribe_file(
            audio,
            mode="fast",
            speakers=False,
            device="gpu",
            speech_engine=speech,
            progress=ProgressReporter(stream=io.StringIO()),
        )
    assert speech.calls == 0


def test_detect_cuda_support_treats_missing_libraries_as_no_cuda(monkeypatch):
    import builtins

    import transcriber_pro.hardware as hardware

    real_import = builtins.__import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name in {"ctranslate2", "torch"}:
            raise ImportError(name)
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    support = hardware.detect_cuda_support()
    assert support.speech_cuda is False
    assert support.speaker_cuda is False


def test_gpu_load_tries_safer_compute_types_then_cpu_when_auto():
    from transcriber_pro.engines.faster_whisper_engine import _load_attempts

    attempts = _load_attempts(
        "cuda",
        "float16",
        ("int8_float16", "float32"),
        allow_cpu_fallback=True,
    )
    assert attempts[0] == ("cuda", "float16")
    assert ("cuda", "int8_float16") in attempts
    assert attempts[-1][0] == "cpu"
    gpu_only = _load_attempts(
        "cuda",
        "float16",
        ("int8_float16",),
        allow_cpu_fallback=False,
    )
    assert all(device == "cuda" for device, _compute in gpu_only)


def test_transcribe_help_lists_device_and_precision(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["transcribe", "--help"])
    assert caught.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "--device" in help_text
    assert "--precision" in help_text
    assert "float16" in help_text
    assert "float32" in help_text
    assert "auto is float32 on the GPU and int8 on the CPU" in help_text
