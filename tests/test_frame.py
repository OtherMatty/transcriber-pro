"""Settings, paths, config, and the capability hook. No model downloads."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from transcriber_pro.capability import (
    MachineFacts,
    check_mode_fits,
    format_machine_report,
    parse_cpuinfo_physical_cores,
    parse_proc_meminfo,
    read_machine_facts,
)
from transcriber_pro.config import read_hf_token
from transcriber_pro.errors import TranscriberError, public_error
from transcriber_pro.paths import config_path, model_cache_dir
from transcriber_pro.runtime import prepare_runtime
from transcriber_pro.settings import (
    DEFAULT_MODE,
    DOWNLOAD_HINTS,
    ENGLISH,
    MODES,
    VAD_FILTER,
    english_language,
    get_mode,
)


def test_quality_is_the_default_and_large_v3_is_absent():
    assert DEFAULT_MODE == "quality"
    assert MODES["quality"].model == "medium.en"
    assert MODES["fast"].model == "small.en"
    assert {mode.model for mode in MODES.values()} == {"small.en", "medium.en"}
    assert DOWNLOAD_HINTS["medium.en"] == "about 1.5 GB"
    with pytest.raises(TranscriberError):
        get_mode("large-v3")
    with pytest.raises(TranscriberError):
        get_mode("large-v3-turbo")


def test_pyav_19_metadata_arguments_are_dropped():
    from transcriber_pro.engines.faster_whisper_engine import (
        open_without_removed_metadata_args,
    )

    seen = {}

    def original(*args, **kwargs):
        seen["args"] = args
        seen["kwargs"] = kwargs
        return "opened"

    wrapped = open_without_removed_metadata_args(original)
    assert wrapped("clip.wav", mode="r", metadata_errors="ignore", metadata_encoding="utf-8") == "opened"
    assert seen["kwargs"] == {"mode": "r"}


def test_both_modes_are_english_only():
    assert ENGLISH == "en"
    assert english_language() == "en"
    assert "English" in MODES["quality"].summary
    assert "English" in MODES["fast"].summary
    assert VAD_FILTER is True


def test_quality_model_repo_is_the_english_checkpoint():
    from transcriber_pro.engines.faster_whisper_engine import _REPOS

    assert _REPOS["medium.en"] == "Systran/faster-whisper-medium.en"
    assert _REPOS["small.en"] == "Systran/faster-whisper-small.en"
    assert "large-v3-turbo" not in _REPOS


def test_windows_config_and_model_folders(monkeypatch):
    monkeypatch.delenv("TRANSCRIBER_PRO_CACHE", raising=False)
    monkeypatch.delenv("TRANSCRIBER_PRO_CONFIG", raising=False)
    monkeypatch.setenv("APPDATA", r"C:\Users\matty\AppData\Roaming")
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\matty\AppData\Local")
    assert config_path("nt") == Path(r"C:\Users\matty\AppData\Roaming") / "TranscriberPro" / "config.txt"
    assert (
        model_cache_dir("nt")
        == Path(r"C:\Users\matty\AppData\Local") / "TranscriberPro" / "models"
    )


def test_xdg_paths(monkeypatch, tmp_path):
    monkeypatch.delenv("TRANSCRIBER_PRO_CACHE", raising=False)
    monkeypatch.delenv("TRANSCRIBER_PRO_CONFIG", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    assert config_path("posix") == tmp_path / "config" / "transcriber-pro" / "config.txt"
    assert model_cache_dir("posix") == tmp_path / "cache" / "transcriber-pro" / "models"


def test_env_token_wins_over_file(tmp_path, monkeypatch):
    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text("hf_token=hf_from_the_file_123456\n", encoding="utf-8")
    monkeypatch.setenv("HF_TOKEN", "hf_from_the_env_123456")
    assert read_hf_token() == "hf_from_the_env_123456"


def test_a_file_that_is_only_the_token_is_accepted():
    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text("hf_bare_token_value_123456\n", encoding="utf-8")
    assert read_hf_token() == "hf_bare_token_value_123456"


def test_a_file_without_a_token_key_gets_a_hint():
    from transcriber_pro.config import config_token_hint

    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text("this is not a token\n", encoding="utf-8")
    assert read_hf_token() is None
    hint = config_token_hint()
    assert hint is not None
    assert "hf_token=hf_" in hint
    path.write_text("hf_bare_token_value_123456\n", encoding="utf-8")
    assert config_token_hint() is None


def test_file_token_and_placeholders(tmp_path):
    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text(
        "# notes\nhf_token=hf_paste_your_token_here\n",
        encoding="utf-8",
    )
    assert read_hf_token() is None
    path.write_text('hf_token="hf_real_token_from_file_123"\n', encoding="utf-8")
    assert read_hf_token() == "hf_real_token_from_file_123"


def test_placeholder_env_falls_through_to_file(monkeypatch):
    path = Path(os.environ["TRANSCRIBER_PRO_CONFIG"])
    path.write_text("hf_token=hf_real_token_from_file_123\n", encoding="utf-8")
    monkeypatch.setenv("HF_TOKEN", "hf_paste_your_token_here")
    assert read_hf_token() == "hf_real_token_from_file_123"


def test_public_error_hides_a_token():
    text = public_error(RuntimeError("download failed for hf_supersecretvalue123456"))
    assert "supersecret" not in text
    assert "hf_[hidden]" in text


def test_prepare_runtime_turns_telemetry_off(monkeypatch, tmp_path):
    monkeypatch.setenv("PYANNOTE_METRICS_ENABLED", "1")
    monkeypatch.setenv("HF_HUB_DISABLE_TELEMETRY", "0")
    cache = prepare_runtime(offline=True)
    assert cache.is_dir()
    assert os.environ["PYANNOTE_METRICS_ENABLED"] == "0"
    assert os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1"
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert "hf_" not in os.environ["HF_HOME"]


def test_meminfo_and_cpuinfo_parsers():
    total, available = parse_proc_meminfo(
        "MemTotal:       32768000 kB\nMemAvailable:   16000000 kB\n"
    )
    assert total == 32768000 * 1024
    assert available == 16000000 * 1024
    cores = parse_cpuinfo_physical_cores(
        "processor\t: 0\nphysical id\t: 0\ncore id\t\t: 0\n\n"
        "processor\t: 1\nphysical id\t: 0\ncore id\t\t: 0\n\n"
        "processor\t: 2\nphysical id\t: 0\ncore id\t\t: 1\n\n"
        "processor\t: 3\nphysical id\t: 0\ncore id\t\t: 1\n"
    )
    assert cores == 2


def test_capability_report_names_the_hardware_and_a_verdict():
    facts = MachineFacts(
        logical_cpus=8,
        physical_cores=4,
        ram_bytes=32 * 1024**3,
        available_ram_bytes=16 * 1024**3,
        nvidia_gpu=False,
        gpu_names=(),
    )
    check_mode_fits("fast", facts)
    check_mode_fits("quality", facts)
    text = format_machine_report(facts)
    assert "8 logical, 4 cores" in text
    assert "32.0 GB" in text
    assert "NVIDIA graphics card: no" in text
    assert "Quality (medium.en): OK" in text
    assert "Fast (small.en): OK" in text
    assert "not built yet" not in text


def test_this_machine_reports_cpu_and_memory():
    facts = read_machine_facts()
    assert facts.logical_cpus is not None and facts.logical_cpus >= 1
    assert facts.ram_bytes is not None and facts.ram_bytes > 0
    assert isinstance(facts.nvidia_gpu, bool)
