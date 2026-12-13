"""Process settings that must be in place before any model library is imported.

Hugging Face and pyannote both phone home unless told not to. pyannote's
telemetry is on by default and is read when the library is imported, so this
runs first. The flags last for this process only. They do not change the
user's permanent environment.
"""

from __future__ import annotations

import os
from pathlib import Path

from transcriber_pro.paths import model_cache_dir


def prepare_runtime(*, offline: bool) -> Path:
    """Point model downloads at our folder, and turn telemetry off.

    Returns the model folder. When offline is true, libraries are told they
    must not use the network.
    """
    cache = model_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    hub = cache / "hub"
    hub.mkdir(parents=True, exist_ok=True)

    os.environ["HF_HOME"] = str(cache)
    os.environ["HUGGINGFACE_HUB_CACHE"] = str(hub)
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    # pyannote.audio reads this at import time. "0" means do not send metrics.
    os.environ["PYANNOTE_METRICS_ENABLED"] = "0"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"

    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_DATASETS_OFFLINE"] = "1"
    return cache
