"""Pick the speech device and precision for this computer.

Speech uses CTranslate2 (the library under faster-whisper). Speakers use
PyTorch. Those two CUDA checks are separate: a machine can run speech on
an NVIDIA card while PyTorch is still the CPU build.

``ctranslate2.get_cuda_device_count()`` only proves that an NVIDIA driver
can see a GPU. Speech also needs the CUDA 12 runtime library
(``cublas64_12.dll`` on Windows, ``libcublas.so.12`` on Linux). On Windows,
pip packages such as ``nvidia-cublas-cu12`` put that library under
site-packages, so those folders are registered before the runtime check.

Detection is lazy. Importing this module does not import CTranslate2 or
PyTorch. Tests replace the detect functions.
"""

from __future__ import annotations

import ctypes
import os
import site
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path

from transcriber_pro.errors import TranscriberError

DEVICE_CHOICES = ("auto", "gpu", "cpu")
PRECISION_CHOICES = ("auto", "float16", "int8", "float32")

# GPU auto prefers float32. A 15-run study found float16 non-deterministic
# and dropping passages; float32 was deterministic and drop-free. Explicit
# --precision float16 still uses _GPU_FLOAT16_ORDER for anyone who wants speed.
# See docs/benchmarks/2026-12-27-precision-study.md
_GPU_AUTO_ORDER = ("float32", "float16", "int8_float16")
_GPU_FLOAT16_ORDER = ("float16", "int8_float16", "float32")
_GPU_INT8_ORDER = ("int8_float16", "int8", "int8_float32", "float16", "float32")
_GPU_FLOAT32_ORDER = ("float32", "float16", "int8_float16")
_CPU_INT8_ORDER = ("int8", "int8_float32", "float32")
_CPU_FLOAT32_ORDER = ("float32",)
_CPU_FLOAT16_ORDER = ("float16", "float32")

# Relative to a site-packages folder. nvidia-* wheels use bin; torch uses lib.
_WINDOWS_CUDA_DLL_RELATIVE = (
    Path("nvidia") / "cublas" / "bin",
    Path("nvidia") / "cudnn" / "bin",
    Path("torch") / "lib",
)

_DLL_HANDLES: list[object] = []
_REGISTERED_DLL_DIRS: set[str] = set()


@dataclass(frozen=True)
class CudaSupport:
    """What this process can see. Missing libraries count as no CUDA."""

    speech_cuda: bool
    speaker_cuda: bool
    speech_compute_types: tuple[str, ...] = ()
    cpu_compute_types: tuple[str, ...] = ()
    cuda_device_count: int = 0
    cuda_runtime_available: bool = False

    @property
    def cuda_runtime_missing(self) -> bool:
        """True when a GPU is visible but the CUDA 12 runtime library is not."""
        return self.cuda_device_count > 0 and not self.cuda_runtime_available


@dataclass(frozen=True)
class RuntimePlan:
    """The device and precision one run will use."""

    requested_device: str
    requested_precision: str
    speech_device: str
    compute_type: str
    compute_fallbacks: tuple[str, ...]
    speaker_device: str
    speaker_note: str | None
    support: CudaSupport

    @property
    def speech_label(self) -> str:
        where = "GPU" if self.speech_device == "cuda" else "CPU"
        return f"{where}, {self.compute_type}"

    @property
    def speaker_label(self) -> str:
        return "GPU" if self.speaker_device == "cuda" else "CPU"


def cuda_runtime_library_name(*, windows: bool | None = None) -> str:
    """The CUDA 12 library CTranslate2 loads for speech."""
    use_windows = os.name == "nt" if windows is None else windows
    if use_windows:
        return "cublas64_12.dll"
    return "libcublas.so.12"


def site_package_roots() -> list[Path]:
    """site-packages folders for the active Python environment."""
    roots: list[Path] = []
    seen: set[str] = set()

    def add(raw: str | None) -> None:
        if not raw:
            return
        path = Path(raw)
        key = str(path)
        if key in seen:
            return
        seen.add(key)
        roots.append(path)

    try:
        for item in site.getsitepackages():
            add(item)
    except Exception:
        pass
    try:
        add(site.getusersitepackages())
    except Exception:
        pass
    for key in ("purelib", "platlib"):
        add(sysconfig.get_paths().get(key))
    add(str(Path(sys.prefix) / "Lib" / "site-packages"))
    return roots


def windows_cuda_dll_directories(
    site_roots: list[Path] | None = None,
) -> list[Path]:
    """Existing pip CUDA folders under site-packages. Missing folders are skipped."""
    roots = site_package_roots() if site_roots is None else site_roots
    found: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        for relative in _WINDOWS_CUDA_DLL_RELATIVE:
            path = Path(root) / relative
            if not path.is_dir():
                continue
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            found.append(path)
    return found


def prepare_windows_cuda_dll_directories(
    site_roots: list[Path] | None = None,
    *,
    windows: bool | None = None,
) -> list[Path]:
    """Register pip CUDA DLL folders on Windows. Safe to call more than once.

    ``os.add_dll_directory`` is the Python 3.8+ search path. CTranslate2 also
    reads PATH, so each folder is prepended there when it is not already present.
    """
    use_windows = os.name == "nt" if windows is None else windows
    if not use_windows:
        return []
    registered: list[Path] = []
    for path in windows_cuda_dll_directories(site_roots):
        key = str(path)
        registered.append(path)
        if key in _REGISTERED_DLL_DIRS:
            continue
        if hasattr(os, "add_dll_directory"):
            _DLL_HANDLES.append(os.add_dll_directory(key))
        current = os.environ.get("PATH", "")
        parts = current.split(os.pathsep) if current else []
        if key not in parts:
            os.environ["PATH"] = key + os.pathsep + current
        _REGISTERED_DLL_DIRS.add(key)
    return registered


def cuda_runtime_loadable(*, windows: bool | None = None) -> bool:
    """True when the CUDA 12 runtime library CTranslate2 needs can be loaded."""
    prepare_windows_cuda_dll_directories(windows=windows)
    name = cuda_runtime_library_name(windows=windows)
    try:
        ctypes.CDLL(name)
    except OSError:
        return False
    except Exception:
        return False
    return True


def detect_cuda_support() -> CudaSupport:
    """Best-effort CUDA facts. A missing library is treated as no CUDA."""
    prepare_windows_cuda_dll_directories()
    speech_cuda = False
    speech_types: tuple[str, ...] = ()
    cpu_types: tuple[str, ...] = ()
    device_count = 0
    runtime_ok = False
    try:
        import ctranslate2

        device_count = int(ctranslate2.get_cuda_device_count())
        cpu_types = tuple(sorted(ctranslate2.get_supported_compute_types("cpu")))
        runtime_ok = cuda_runtime_loadable() if device_count > 0 else False
        speech_cuda = device_count > 0 and runtime_ok
        if speech_cuda:
            speech_types = tuple(sorted(ctranslate2.get_supported_compute_types("cuda")))
    except Exception:
        speech_cuda = False
        speech_types = ()
        cpu_types = ()
        device_count = 0
        runtime_ok = False
    speaker_cuda = False
    try:
        import torch

        speaker_cuda = bool(torch.cuda.is_available())
    except Exception:
        speaker_cuda = False
    return CudaSupport(
        speech_cuda=speech_cuda,
        speaker_cuda=speaker_cuda,
        speech_compute_types=speech_types,
        cpu_compute_types=cpu_types,
        cuda_device_count=device_count,
        cuda_runtime_available=runtime_ok,
    )


def resolve_runtime(
    device: str = "auto",
    precision: str = "auto",
    support: CudaSupport | None = None,
) -> RuntimePlan:
    """Turn the user's choice into a speech device, compute type, and speaker device."""
    requested_device = _choice(device, DEVICE_CHOICES, "device")
    requested_precision = _choice(precision, PRECISION_CHOICES, "precision")
    facts = support if support is not None else detect_cuda_support()

    if requested_device == "gpu" and not facts.speech_cuda:
        raise TranscriberError(_gpu_unavailable_message(facts))

    use_gpu = requested_device == "gpu" or (
        requested_device == "auto" and facts.speech_cuda
    )
    speech_device = "cuda" if use_gpu else "cpu"
    compute_type, fallbacks = _pick_compute_type(
        speech_device,
        requested_precision,
        facts,
    )
    speaker_device, speaker_note = _pick_speaker_device(
        requested_device,
        speech_device,
        facts,
    )
    return RuntimePlan(
        requested_device=requested_device,
        requested_precision=requested_precision,
        speech_device=speech_device,
        compute_type=compute_type,
        compute_fallbacks=fallbacks,
        speaker_device=speaker_device,
        speaker_note=speaker_note,
        support=facts,
    )


def describe_runtime(plan: RuntimePlan, *, speakers: bool) -> str:
    """One run line: where speech runs, and where speakers run when they are on."""
    line = f"Speech: {plan.speech_label}."
    if not speakers:
        return line
    speakers_line = f" Speakers: {plan.speaker_label}."
    if plan.speaker_note:
        speakers_line = f" Speakers: {plan.speaker_label}. {plan.speaker_note}"
    return line + speakers_line


def auto_choice_summary(support: CudaSupport | None = None) -> str:
    """What --device auto --precision auto will pick on this computer."""
    plan = resolve_runtime("auto", "auto", support=support)
    speakers = plan.speaker_label
    if plan.speaker_note:
        speakers = f"{speakers} ({plan.speaker_note.rstrip('.')})"
    return f"speech {plan.speech_label}, speakers {speakers}"


def cuda_runtime_missing_note(*, windows: bool | None = None) -> str:
    """Plain note for capability when a GPU is present but the runtime is not."""
    library = cuda_runtime_library_name(windows=windows)
    return (
        f"NVIDIA GPU is present, but the CUDA 12 runtime library {library} "
        "is missing. Speech needs that library, plus cuDNN 9. A system CUDA "
        "Toolkit is not required if those libraries are installed with pip "
        "(nvidia-cublas-cu12 and nvidia-cudnn-cu12) or come with a CUDA "
        "PyTorch build. Until then, auto uses the CPU."
    )


def _gpu_unavailable_message(facts: CudaSupport) -> str:
    if facts.cuda_runtime_missing:
        library = cuda_runtime_library_name()
        return (
            "Speech was asked to use the GPU, but the CUDA 12 runtime library "
            f"{library} is missing. CTranslate2 can see an NVIDIA GPU, but it "
            "cannot load that library. Use --device cpu, or install the CUDA 12 "
            "runtime libraries (a system CUDA Toolkit is not required if you "
            "install nvidia-cublas-cu12 and nvidia-cudnn-cu12 with pip). "
            "The steps are in docs/SETUP-WINDOWS.md."
        )
    return (
        "Speech was asked to use the GPU, but CTranslate2 did not find CUDA "
        "on this computer. Use --device cpu, or --device auto, or install "
        "the NVIDIA libraries listed in docs/SETUP-WINDOWS.md."
    )


def _choice(value: str, allowed: tuple[str, ...], name: str) -> str:
    key = (value or "").strip().lower()
    if key not in allowed:
        known = ", ".join(allowed)
        raise TranscriberError(f"Unknown {name} '{value}'. Choose one of: {known}.")
    return key


def _pick_compute_type(
    speech_device: str,
    precision: str,
    facts: CudaSupport,
) -> tuple[str, tuple[str, ...]]:
    if speech_device == "cpu":
        if precision in {"auto", "int8"}:
            order = _CPU_INT8_ORDER
        elif precision == "float32":
            order = _CPU_FLOAT32_ORDER
        else:
            order = _CPU_FLOAT16_ORDER
        supported = set(facts.cpu_compute_types)
    else:
        if precision == "auto":
            order = _GPU_AUTO_ORDER
        elif precision == "float16":
            order = _GPU_FLOAT16_ORDER
        elif precision == "int8":
            order = _GPU_INT8_ORDER
        else:
            order = _GPU_FLOAT32_ORDER
        supported = set(facts.speech_compute_types)

    chosen = _first_supported(order, supported)
    if chosen is None:
        chosen = order[0]
    fallbacks = tuple(item for item in order if item != chosen)
    return chosen, fallbacks


def _first_supported(order: tuple[str, ...], supported: set[str]) -> str | None:
    if not supported:
        return order[0]
    for item in order:
        if item in supported:
            return item
    return None


def _pick_speaker_device(
    requested_device: str,
    speech_device: str,
    facts: CudaSupport,
) -> tuple[str, str | None]:
    if requested_device == "cpu" or speech_device == "cpu":
        return "cpu", None
    if facts.speaker_cuda:
        return "cuda", None
    note = (
        "Speaker recognition is using the CPU because this PyTorch build "
        "does not have CUDA."
    )
    return "cpu", note
