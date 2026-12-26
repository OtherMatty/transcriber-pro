"""Read the Hugging Face token and per-machine runtime choices.

The token is never printed and never written into the transcript.
Environment variables win over the file when they hold a real token.

``device`` and ``precision`` in the same file are optional. Each machine
keeps its own config.txt, so a CPU laptop and a GPU laptop can remember
different defaults. A command-line flag wins over the file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from transcriber_pro.errors import TranscriberError
from transcriber_pro.hardware import DEVICE_CHOICES, PRECISION_CHOICES
from transcriber_pro.paths import config_path

_ENV_KEYS = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
_FILE_KEYS = {"hf_token", "huggingface_token", "token"}
_DEVICE_KEYS = {"device"}
_PRECISION_KEYS = {"precision"}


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
    from_env = _env_token()
    if from_env:
        return from_env

    path = config_path()
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return None

    content = _content_lines(text)
    bare = _bare_token(content)
    if bare:
        return bare
    found: str | None = None
    for line in content:
        key, sep, value = line.partition("=")
        if not sep:
            continue
        if key.strip().lower() in _FILE_KEYS:
            found = _clean(value)
    if found and _usable(found):
        return found
    return None


def config_token_hint() -> str | None:
    """A hint when the settings file is there but has no usable token.

    A single line that is only the token, and starts with hf_, is accepted
    by read_hf_token. This hint is for a file that is neither that nor
    hf_token=hf_...
    """
    if _env_token():
        return None
    path = config_path()
    if not path.is_file():
        return None
    if read_hf_token():
        return None
    return (
        "A settings file was found, but it does not contain a usable token. "
        "The line should look like hf_token=hf_... "
        "A file that contains only the token, and starts with hf_, also works. "
        "The steps are in docs/SETUP-WINDOWS.md."
    )


def _env_token() -> str | None:
    for key in _ENV_KEYS:
        value = _clean(os.environ.get(key, ""))
        if _usable(value):
            return value
    return None


def _content_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        lines.append(line)
    return lines


def _bare_token(content: list[str]) -> str | None:
    """One non-comment line, no equals sign, starting with hf_."""
    if len(content) != 1 or "=" in content[0]:
        return None
    value = _clean(content[0])
    if value.startswith("hf_") and _usable(value):
        return value
    return None


@dataclass(frozen=True)
class RuntimeOverrides:
    """device and precision from config.txt. None means the file did not set it."""

    device: str | None = None
    precision: str | None = None

    @property
    def any_set(self) -> bool:
        return self.device is not None or self.precision is not None


def read_runtime_overrides() -> RuntimeOverrides:
    """Read optional device and precision lines. A missing file is empty."""
    path = config_path()
    if not path.is_file():
        return RuntimeOverrides()
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return RuntimeOverrides()
    device: str | None = None
    precision: str | None = None
    for line in _content_lines(text):
        key, sep, value = line.partition("=")
        if not sep:
            continue
        name = key.strip().lower()
        cleaned = _clean(value).lower()
        if name in _DEVICE_KEYS:
            device = _require_choice(cleaned, DEVICE_CHOICES, "device", path)
        elif name in _PRECISION_KEYS:
            precision = _require_choice(cleaned, PRECISION_CHOICES, "precision", path)
    return RuntimeOverrides(device=device, precision=precision)


def resolve_runtime_request(
    cli_device: str | None,
    cli_precision: str | None,
) -> tuple[str, str, RuntimeOverrides]:
    """CLI wins, then config.txt, then auto."""
    overrides = read_runtime_overrides()
    device = (cli_device or overrides.device or "auto").strip().lower()
    precision = (cli_precision or overrides.precision or "auto").strip().lower()
    return device, precision, overrides


def _require_choice(value: str, allowed: tuple[str, ...], name: str, path) -> str:
    if value not in allowed:
        known = ", ".join(allowed)
        raise TranscriberError(
            f"The settings file has {name} = {value or '(empty)'}. "
            f"Choose one of: {known}. Path: {path}"
        )
    return value
