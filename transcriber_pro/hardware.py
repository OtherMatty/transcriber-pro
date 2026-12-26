"""Pick the speech device and precision for this computer.

Speech uses CTranslate2 (the library under faster-whisper). Speakers use
PyTorch. Those two CUDA checks are separate: a machine can run speech on
an NVIDIA card while PyTorch is still the CPU build.

Detection is lazy. Importing this module does not import CTranslate2 or
PyTorch. Tests replace the detect functions.
"""

from __future__ import annotations

from dataclasses import dataclass

from transcriber_pro.errors import TranscriberError

DEVICE_CHOICES = ("auto", "gpu", "cpu")
PRECISION_CHOICES = ("auto", "float16", "int8", "float32")

# GPU auto prefers float16. A 4 GB laptop card may not hold that, so
# int8_float16 is the next try, then the other types CTranslate2 lists.
_GPU_AUTO_ORDER = ("float16", "int8_float16", "int8_float32", "float32", "int8")
_GPU_FLOAT16_ORDER = ("float16", "int8_float16", "float32")
_GPU_INT8_ORDER = ("int8_float16", "int8", "int8_float32", "float16", "float32")
_GPU_FLOAT32_ORDER = ("float32", "float16", "int8_float16")
_CPU_INT8_ORDER = ("int8", "int8_float32", "float32")
_CPU_FLOAT32_ORDER = ("float32",)
_CPU_FLOAT16_ORDER = ("float16", "float32")


@dataclass(frozen=True)
class CudaSupport:
    """What this process can see. Missing libraries count as no CUDA."""

    speech_cuda: bool
    speaker_cuda: bool
    speech_compute_types: tuple[str, ...] = ()
    cpu_compute_types: tuple[str, ...] = ()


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


def detect_cuda_support() -> CudaSupport:
    """Best-effort CUDA facts. A missing library is treated as no CUDA."""
    speech_cuda = False
    speech_types: tuple[str, ...] = ()
    cpu_types: tuple[str, ...] = ()
    try:
        import ctranslate2

        speech_cuda = int(ctranslate2.get_cuda_device_count()) > 0
        cpu_types = tuple(sorted(ctranslate2.get_supported_compute_types("cpu")))
        if speech_cuda:
            speech_types = tuple(sorted(ctranslate2.get_supported_compute_types("cuda")))
    except Exception:
        speech_cuda = False
        speech_types = ()
        cpu_types = ()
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
        raise TranscriberError(
            "Speech was asked to use the GPU, but CTranslate2 did not find CUDA "
            "on this computer. Use --device cpu, or --device auto, or install "
            "the NVIDIA libraries listed in docs/SETUP-WINDOWS.md."
        )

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
