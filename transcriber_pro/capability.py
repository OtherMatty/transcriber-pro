"""Facts about this computer, and a rough verdict for Fast and Quality.

The estimate is a straight scale from one measured run. The named constants
below are the whole model.

Reference run, on the owner's Windows laptop (8 logical processors, 4 cores,
32 GB, no NVIDIA graphics card): Fast, including speaker recognition, took
2:46 for a 5:44 m4a. A 5-minute estimate is that time times (5:00 / 5:44),
then times (8 / logical processors on this computer). Quality has not been
timed. It is shown as 3 to 5 times the Fast number, and the report says so.

What each fact does:
- Logical processors scale the time. That is the thread count the speech
  engine uses. Unknown count uses the reference 8.
- Physical cores (or logical processors, if the physical count is missing)
  mark the mode slow when there are fewer than 4, the hardware floor.
- Installed RAM and free RAM mark won't fit, slow, or OK. Free memory is
  the one that stops a job. Speaker recognition runs after the speech model
  is released, so its memory is not added on top.
- An NVIDIA graphics card is recorded. The 5-minute times stay the CPU
  estimate, so NVIDIA_GPU_TIME_FACTOR stays 1. The report also says whether
  CTranslate2 and PyTorch can use CUDA, and what auto will pick.

assess_modes() is the small result a later GUI can read. Grey out a button
when verdict is "won't fit". This module does not draw anything.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from transcriber_pro.config import RuntimeOverrides, read_runtime_overrides
from transcriber_pro.errors import TranscriberError
from transcriber_pro.hardware import (
    CudaSupport,
    auto_choice_summary,
    cuda_runtime_missing_note,
    detect_cuda_support,
)
from transcriber_pro.settings import Mode, get_mode

_GIB = 1024 ** 3

# The measured clip and the machine it ran on.
REFERENCE_LOGICAL_CPUS = 8
REFERENCE_CLIP_SECONDS = 5 * 60 + 44
REFERENCE_FAST_SECONDS = 2 * 60 + 46
FIVE_MINUTE_SECONDS = 5 * 60
# Quality was slower. There is no exact timing, so the report uses this range.
QUALITY_VS_FAST_LOW = 3
QUALITY_VS_FAST_HIGH = 5
# The timed run was on the CPU. 1 means a GPU does not shorten this estimate.
NVIDIA_GPU_TIME_FACTOR = 1

# Published peaks, rounded up: small.en about 1.3 GB, large-v3-turbo about 2.8 GB.
# See docs/research/stt-engines.md, memory note in section 5.
FAST_MIN_FREE_BYTES = int(1.5 * _GIB)
QUALITY_MIN_FREE_BYTES = 3 * _GIB
FAST_MIN_TOTAL_BYTES = 2 * _GIB
QUALITY_MIN_TOTAL_BYTES = 4 * _GIB

# Free memory above the minimum, but tight.
FAST_SLOW_BELOW_FREE_BYTES = 3 * _GIB
QUALITY_SLOW_BELOW_FREE_BYTES = 6 * _GIB
# Installed memory, as the OS reports it. That number sits a little under the
# sticker: a 16 GB PC often reports about 15.6 GB. The cutoffs sit between the
# sticker sizes so that gap does not flip the verdict. Under 6 GB is tight for
# Fast (an 8 GB PC still passes). Under 12 GB is tight for Quality (a 16 GB PC
# still passes, an 8 GB PC does not).
FAST_SLOW_BELOW_TOTAL_BYTES = 6 * _GIB
QUALITY_SLOW_BELOW_TOTAL_BYTES = 12 * _GIB
# Fewer than the 4-core floor is slow. The 2-core work desktop is this case.
SLOW_BELOW_CORES = 4

VERDICT_OK = "OK"
VERDICT_SLOW = "slow"
VERDICT_WONT_FIT = "won't fit"


@dataclass(frozen=True)
class MachineFacts:
    logical_cpus: int | None
    physical_cores: int | None
    ram_bytes: int | None
    available_ram_bytes: int | None
    nvidia_gpu: bool
    gpu_names: tuple[str, ...]


@dataclass(frozen=True)
class ModeAssessment:
    """One mode, for the report and for a later GUI.

    seconds_low and seconds_high are a 5-minute recording, including speaker
    recognition. Fast uses the same number for both. Quality is the 3-to-5
    range. reason is empty when the verdict is OK.
    """

    mode: str
    label: str
    model: str
    verdict: str
    reason: str
    seconds_low: int
    seconds_high: int


def assess_mode(mode: str, facts: MachineFacts) -> ModeAssessment:
    """Verdict and 5-minute estimate for one mode. Does not read the machine."""
    selected = get_mode(mode)
    verdict, reason = _judge(selected, facts)
    fast_seconds = _five_minute_fast_seconds(facts)
    if selected.name == "fast":
        low = high = fast_seconds
    else:
        low = fast_seconds * QUALITY_VS_FAST_LOW
        high = fast_seconds * QUALITY_VS_FAST_HIGH
    return ModeAssessment(
        mode=selected.name,
        label=selected.label,
        model=selected.model,
        verdict=verdict,
        reason=reason,
        seconds_low=low,
        seconds_high=high,
    )


def assess_modes(facts: MachineFacts) -> tuple[ModeAssessment, ModeAssessment]:
    """Fast first, then Quality.

    Fast is the default. A later GUI greys out a button when
    verdict == "won't fit". "slow" stays available. Nothing here draws a button.
    """
    return (assess_mode("fast", facts), assess_mode("quality", facts))


def check_mode_fits(
    mode: str,
    facts: MachineFacts | None = None,
    *,
    force: bool = False,
) -> ModeAssessment:
    """Return the verdict. Refuse a mode that will not fit, unless force."""
    if facts is None:
        facts = read_machine_facts()
    assessment = assess_mode(mode, facts)
    if assessment.verdict == VERDICT_WONT_FIT and not force:
        raise TranscriberError(f"{assessment.reason} --force runs it anyway.")
    return assessment


def read_machine_facts() -> MachineFacts:
    """Best-effort facts. A missing source becomes None. This does not raise."""
    logical = os.cpu_count()
    physical: int | None = None
    ram: int | None = None
    available: int | None = None
    try:
        if os.name == "nt":
            ram, available = _windows_memory()
            physical = _windows_physical_cores()
        elif os.name == "posix" and Path("/proc/meminfo").is_file():
            ram, available = _linux_memory()
            physical = _linux_physical_cores()
        elif sysname() == "darwin":
            ram, available = _darwin_memory()
    except Exception:
        physical = physical or None
        ram = ram or None
        available = available or None
    names = _nvidia_gpu_names()
    return MachineFacts(
        logical_cpus=logical,
        physical_cores=physical,
        ram_bytes=ram,
        available_ram_bytes=available,
        nvidia_gpu=bool(names),
        gpu_names=tuple(names),
    )


def format_machine_report(
    facts: MachineFacts,
    *,
    support: CudaSupport | None = None,
    overrides: RuntimeOverrides | None = None,
) -> str:
    """Hardware facts, CUDA for speech and speakers, then a verdict for each mode."""
    cores = _cores_line(facts)
    memory = (
        f"Memory: {_format_bytes(facts.ram_bytes)} installed, "
        f"{_format_bytes(facts.available_ram_bytes)} free"
    )
    if facts.nvidia_gpu:
        gpu = "NVIDIA graphics card: yes (" + ", ".join(facts.gpu_names) + ")"
    else:
        gpu = "NVIDIA graphics card: no"
    cuda = support if support is not None else detect_cuda_support()
    chosen = overrides if overrides is not None else read_runtime_overrides()
    speech_cuda = "yes" if cuda.speech_cuda else "no"
    speaker_cuda = "yes" if cuda.speaker_cuda else "no"
    lines = [
        "This computer",
        f"  {cores}",
        f"  {memory}",
        f"  {gpu}",
        f"  Speech CUDA (CTranslate2): {speech_cuda}",
    ]
    if cuda.cuda_runtime_missing:
        lines.append(f"  {cuda_runtime_missing_note()}")
    lines.extend(
        [
            f"  Speaker CUDA (PyTorch): {speaker_cuda}",
            f"  {_overrides_line(chosen)}",
            f"  auto will pick: {auto_choice_summary(cuda)}",
        ]
    )
    lines.extend(
        [
            "  Integrated graphics are not used.",
            "",
            "A 5-minute recording, including speaker recognition:",
        ]
    )
    for item in assess_modes(facts):
        lines.append(_mode_line(item))
    lines.append(
        "These times are the CPU estimate. A GPU run is usually faster, "
        "and that time is not measured here yet."
    )
    return "\n".join(lines) + "\n"


def _overrides_line(overrides: RuntimeOverrides) -> str:
    if not overrides.any_set:
        return "config.txt: no device or precision override"
    parts: list[str] = []
    if overrides.device is not None:
        parts.append(f"device = {overrides.device}")
    if overrides.precision is not None:
        parts.append(f"precision = {overrides.precision}")
    return "config.txt: " + ", ".join(parts)


def _five_minute_fast_seconds(facts: MachineFacts) -> int:
    logical = facts.logical_cpus or 0
    if logical < 1:
        logical = REFERENCE_LOGICAL_CPUS
    scale = REFERENCE_LOGICAL_CPUS / logical
    if facts.nvidia_gpu:
        scale *= NVIDIA_GPU_TIME_FACTOR
    raw = FIVE_MINUTE_SECONDS * (REFERENCE_FAST_SECONDS / REFERENCE_CLIP_SECONDS) * scale
    return max(1, int(round(raw)))


def _limits(mode: str) -> tuple[int, int, int, int]:
    """Minimum free, minimum installed, slow-below free, slow-below installed."""
    if mode == "fast":
        return (
            FAST_MIN_FREE_BYTES,
            FAST_MIN_TOTAL_BYTES,
            FAST_SLOW_BELOW_FREE_BYTES,
            FAST_SLOW_BELOW_TOTAL_BYTES,
        )
    return (
        QUALITY_MIN_FREE_BYTES,
        QUALITY_MIN_TOTAL_BYTES,
        QUALITY_SLOW_BELOW_FREE_BYTES,
        QUALITY_SLOW_BELOW_TOTAL_BYTES,
    )


def _judge(selected: Mode, facts: MachineFacts) -> tuple[str, str]:
    min_free, min_total, slow_free, slow_total = _limits(selected.name)
    label = f"{selected.label} ({selected.model})"
    total = facts.ram_bytes
    free = facts.available_ram_bytes
    if total is not None and total < min_total:
        reason = (
            f"{label} will not fit in {_format_bytes(total)} of memory. "
            f"It needs a computer with about {_format_bytes(min_total)} or more."
        )
        return VERDICT_WONT_FIT, reason + _suggestion(selected.name)
    if free is not None and free < min_free:
        reason = (
            f"{label} will not fit. It needs about {_format_bytes(min_free)} free, "
            f"and this computer has {_format_bytes(free)} free."
        )
        return VERDICT_WONT_FIT, reason + _suggestion(selected.name)
    cores, core_word = _core_count(facts)
    if cores is not None and cores < SLOW_BELOW_CORES:
        reason = (
            f"This computer has {cores} {core_word}, under the "
            f"{SLOW_BELOW_CORES}-core floor, so {label} will take a while. It will still run."
        )
        return VERDICT_SLOW, reason
    if total is not None and total < slow_total:
        reason = (
            f"This computer has {_format_bytes(total)} of memory. "
            f"{label} will run, but memory will be tight."
        )
        return VERDICT_SLOW, reason
    if free is not None and free < slow_free:
        reason = (
            f"Only {_format_bytes(free)} is free. "
            f"{label} will run, but memory will be tight."
        )
        return VERDICT_SLOW, reason
    return VERDICT_OK, ""


def _suggestion(mode: str) -> str:
    if mode == "quality":
        return " Try Fast, which uses the smaller model."
    return " Close other programs and try again."


def _core_count(facts: MachineFacts) -> tuple[int | None, str]:
    if facts.physical_cores and facts.physical_cores > 0:
        word = "core" if facts.physical_cores == 1 else "cores"
        return facts.physical_cores, word
    if facts.logical_cpus and facts.logical_cpus > 0:
        word = "logical processor" if facts.logical_cpus == 1 else "logical processors"
        return facts.logical_cpus, word
    return None, "cores"


def _mode_line(item: ModeAssessment) -> str:
    if item.seconds_low == item.seconds_high:
        span = _rough_duration(item.seconds_low)
    else:
        span = f"{_rough_duration(item.seconds_low)} to {_rough_duration(item.seconds_high)}"
    if item.mode == "quality":
        note = (
            f"estimate: not timed, about {QUALITY_VS_FAST_LOW} to "
            f"{QUALITY_VS_FAST_HIGH} times Fast"
        )
    else:
        note = (
            f"scaled from {_mm_ss(REFERENCE_FAST_SECONDS)} for a "
            f"{_mm_ss(REFERENCE_CLIP_SECONDS)} recording, "
            "then adjusted for processor count"
        )
    line = f"  {item.label} ({item.model}): {item.verdict}. About {span} ({note})."
    if item.reason:
        line = f"{line} {item.reason}"
    return line


def _rough_duration(seconds: int) -> str:
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    parts: list[str] = []
    if minutes:
        parts.append("1 minute" if minutes == 1 else f"{minutes} minutes")
    if secs or not parts:
        parts.append("1 second" if secs == 1 else f"{secs} seconds")
    return " ".join(parts)


def _mm_ss(seconds: int) -> str:
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}:{secs:02d}"


def parse_proc_meminfo(text: str) -> tuple[int | None, int | None]:
    """MemTotal and MemAvailable from /proc/meminfo, in bytes."""
    values: dict[str, int] = {}
    for line in text.splitlines():
        key, sep, rest = line.partition(":")
        if not sep:
            continue
        parts = rest.split()
        if not parts:
            continue
        try:
            amount = int(parts[0])
        except ValueError:
            continue
        # The unit is kB on Linux.
        multiplier = 1024
        if len(parts) > 1 and parts[1].lower() == "b":
            multiplier = 1
        values[key.strip()] = amount * multiplier
    return values.get("MemTotal"), values.get("MemAvailable")


def parse_cpuinfo_physical_cores(text: str) -> int | None:
    """Count unique (physical id, core id) pairs. None if the file has neither."""
    pairs: set[tuple[str, str]] = set()
    physical = ""
    core = ""
    saw = False
    for line in text.splitlines():
        if not line.strip():
            if physical or core:
                pairs.add((physical or "0", core or "0"))
                saw = True
            physical = ""
            core = ""
            continue
        key, sep, value = line.partition(":")
        if not sep:
            continue
        name = key.strip().lower()
        if name == "physical id":
            physical = value.strip()
        elif name == "core id":
            core = value.strip()
    if physical or core:
        pairs.add((physical or "0", core or "0"))
        saw = True
    if not saw:
        return None
    return len(pairs)


def _cores_line(facts: MachineFacts) -> str:
    logical = "unknown" if facts.logical_cpus is None else str(facts.logical_cpus)
    if facts.physical_cores:
        return f"Processors: {logical} logical, {facts.physical_cores} cores"
    return f"Processors: {logical} logical"


def _format_bytes(amount: int | None) -> str:
    if amount is None:
        return "unknown"
    gib = amount / (1024 ** 3)
    if gib >= 1:
        return f"{gib:.1f} GB"
    return f"{amount / (1024 ** 2):.0f} MB"


def sysname() -> str:
    return os.uname().sysname.lower() if hasattr(os, "uname") else ""


def _linux_memory() -> tuple[int | None, int | None]:
    return parse_proc_meminfo(Path("/proc/meminfo").read_text(encoding="utf-8"))


def _linux_physical_cores() -> int | None:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        parsed = parse_cpuinfo_physical_cores(cpuinfo.read_text(encoding="utf-8"))
        if parsed:
            return parsed
    pairs: set[tuple[str, str]] = set()
    base = Path("/sys/devices/system/cpu")
    if not base.is_dir():
        return None
    for cpu in base.glob("cpu[0-9]*"):
        core = cpu / "topology" / "core_id"
        package = cpu / "topology" / "physical_package_id"
        if not core.is_file():
            continue
        pkg = package.read_text(encoding="utf-8").strip() if package.is_file() else "0"
        pairs.add((pkg, core.read_text(encoding="utf-8").strip()))
    return len(pairs) or None


def _windows_memory() -> tuple[int | None, int | None]:
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None, None
    return int(status.ullTotalPhys), int(status.ullAvailPhys)


def _windows_physical_cores() -> int | None:
    try:
        import ctypes

        # RelationProcessorCore is 0. Walk the buffer and count those entries.
        GetLogicalProcessorInformationEx = ctypes.windll.kernel32.GetLogicalProcessorInformationEx
        GetLogicalProcessorInformationEx.argtypes = [
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_ulong),
        ]
        length = ctypes.c_ulong(0)
        GetLogicalProcessorInformationEx(0, None, ctypes.byref(length))
        if not length.value:
            return None
        buffer = ctypes.create_string_buffer(length.value)
        if not GetLogicalProcessorInformationEx(0, buffer, ctypes.byref(length)):
            return None
        # SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX starts with a 4-byte relationship
        # and a 4-byte size. Relationship 0 is RelationProcessorCore.
        offset = 0
        cores = 0
        while offset + 8 <= length.value:
            relationship = int.from_bytes(buffer.raw[offset:offset + 4], "little")
            size = int.from_bytes(buffer.raw[offset + 4:offset + 8], "little")
            if size <= 0:
                break
            if relationship == 0:
                cores += 1
            offset += size
        return cores or None
    except Exception:
        return None


def _darwin_memory() -> tuple[int | None, int | None]:
    total = _run(["sysctl", "-n", "hw.memsize"])
    ram = int(total.strip()) if total and total.strip().isdigit() else None
    return ram, None


def _nvidia_gpu_names() -> list[str]:
    if shutil.which("nvidia-smi") is None:
        return []
    text = _run(
        ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
        timeout=5,
    )
    if not text:
        return []
    names = [line.strip() for line in text.splitlines() if line.strip()]
    return names


def _run(command: list[str], timeout: float = 5) -> str | None:
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout
