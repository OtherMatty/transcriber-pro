"""Facts about this computer, and the hook issue #11 will grow into.

Issue #11 will estimate how long Quality and Fast take on this machine and
grey out a model that will not fit in free memory. This module only collects
the facts and formats them. check_mode_fits() is the call site. It allows
every mode.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MachineFacts:
    logical_cpus: int | None
    physical_cores: int | None
    ram_bytes: int | None
    available_ram_bytes: int | None
    nvidia_gpu: bool
    gpu_names: tuple[str, ...]


def check_mode_fits(mode: str, facts: MachineFacts | None = None) -> None:
    """Hook for issue #11.

    A later version will use `facts` (or read them here) to estimate time and
    refuse a model that will not fit. This prototype does not block a mode.
    `mode` is accepted so the call site already passes the user's choice.
    """
    del mode, facts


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


def format_machine_report(facts: MachineFacts) -> str:
    """Plain-language report. It does not estimate time or disable a mode."""
    cores = _cores_line(facts)
    memory = (
        f"Memory: {_format_bytes(facts.ram_bytes)} installed, "
        f"{_format_bytes(facts.available_ram_bytes)} free"
    )
    if facts.nvidia_gpu:
        gpu = "NVIDIA graphics card: yes (" + ", ".join(facts.gpu_names) + ")"
    else:
        gpu = "NVIDIA graphics card: no"
    lines = [
        "This computer",
        f"  {cores}",
        f"  {memory}",
        f"  {gpu}",
        "  Speech and speaker recognition in this version always use the CPU.",
        "  Integrated graphics are not used.",
        "",
        "Time estimates, and greying out a mode that will not fit, are not built yet.",
        "That is issue #11. Fast and Quality both stay available.",
    ]
    return "\n".join(lines) + "\n"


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
