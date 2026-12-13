"""Read the Hugging Face token from the environment or a local file.

The token is never printed and never written into the transcript.
Environment variables win over the file when they hold a real token.
"""

from __future__ import annotations

import os

from transcriber_pro.paths import config_path

_ENV_KEYS = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
_FILE_KEYS = {"hf_token", "huggingface_token", "token"}


def _usable(value: str) -> bool:
    if not value:
        return False
    lowered = value.strip().lower()
    if lowered in {"changeme", "hf_...", "hf_xxx", "none", "null"}:
        return False
    if "paste" in lowered or "your_token" in lowered or "your-token" in lowered:
        return False
    return True


def _clean(value: str) -> str:
    return value.strip().strip('"').strip("'")


def read_hf_token() -> str | None:
    """Return the token, or None when speaker labels should stay off."""
    for key in _ENV_KEYS:
        value = _clean(os.environ.get(key, ""))
        if _usable(value):
            return value

    path = config_path()
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return None

    found: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep:
            continue
        if key.strip().lower() in _FILE_KEYS:
            found = _clean(value)
    if found and _usable(found):
        return found
    return None
