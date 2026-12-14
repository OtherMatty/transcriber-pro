"""Failures we can explain in one plain sentence."""

from __future__ import annotations

import re

# Hugging Face tokens look like hf_... Never print one.
_SECRET = re.compile(r"hf_[A-Za-z0-9_\-]{8,}", re.IGNORECASE)


class TranscriberError(Exception):
    """A problem the user can act on. The message is safe to print."""


def public_error(exc: BaseException) -> str:
    """One short line, with any token removed."""
    text = " ".join(str(exc).split())
    text = _SECRET.sub("hf_[hidden]", text)
    if not text:
        text = exc.__class__.__name__
    if len(text) > 400:
        text = text[:400] + "..."
    return text


def looks_like_offline_miss(exc: BaseException) -> bool:
    """True when a download was refused because offline mode has no local copy."""
    name = type(exc).__name__
    if name in {"LocalEntryNotFoundError", "OfflineModeIsEnabled"}:
        return True
    text = str(exc).lower()
    return "offline" in text or "local entry" in text or "cannot find an appropriate cached snapshot" in text
