"""Keep tests off the real token, the real model folder, the real terms list, and the network."""

from __future__ import annotations

import os

import pytest

# prepare_runtime writes these directly. Touch them first so pytest puts them back.
_RUNTIME_KEYS = (
    "HF_HOME",
    "HUGGINGFACE_HUB_CACHE",
    "HF_HUB_DISABLE_TELEMETRY",
    "HF_HUB_DISABLE_SYMLINKS_WARNING",
    "PYANNOTE_METRICS_ENABLED",
    "HF_HUB_OFFLINE",
    "TRANSFORMERS_OFFLINE",
    "HF_DATASETS_OFFLINE",
    "TOKENIZERS_PARALLELISM",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
)


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    for key in _RUNTIME_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TRANSCRIBER_PRO_CACHE", str(tmp_path / "models"))
    monkeypatch.setenv("TRANSCRIBER_PRO_CONFIG", str(tmp_path / "config.txt"))
    monkeypatch.setenv("TRANSCRIBER_PRO_TERMS", str(tmp_path / "terms.txt"))
    # A token left in the environment must not leak into a test.
    assert "HF_TOKEN" not in os.environ
    yield
