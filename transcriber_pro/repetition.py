"""Drop or trim a segment that is the same short phrase over and over.

Quality mode once wrote "you don't," about a hundred times after the
real speech had ended. Voice-activity detection is the first defense.
This filter is the second: a 1- to 3-word phrase repeated more than
four times in a row is cut back, and a segment that is only that
phrase is removed. Previous-text conditioning stays on, because a
public AMI-SDM check scored better with it.
"""

from __future__ import annotations

import re
import zlib

MAX_REPEATS = 4
MAX_PHRASE_WORDS = 3
# Same limit faster-whisper uses for a segment that looks like a loop.
COMPRESSION_RATIO_LIMIT = 2.4

_WORD = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)?", re.IGNORECASE)


def word_key(text: str) -> str:
    match = _WORD.search(text.lower())
    return match.group(0) if match else ""


def compression_ratio(text: str) -> float:
    """How much the text shrinks when compressed. Higher means more repetition."""
    raw = text.encode("utf-8")
    if len(raw) < 32:
        return 1.0
    packed = zlib.compress(raw, 9)
    return len(raw) / max(1, len(packed))


def _heavy_run(keys: list[str]) -> tuple[int, int, int] | None:
    """First 1- to 3-word phrase that repeats more than MAX_REPEATS times.

    Returns (start, phrase_length, count). The earliest start wins. A
    longer phrase at that same start wins over a shorter one.
    """
    chosen: tuple[int, int, int] | None = None
    total = len(keys)
    for length in range(1, MAX_PHRASE_WORDS + 1):
        index = 0
        while index + length * (MAX_REPEATS + 1) <= total:
            phrase = tuple(keys[index : index + length])
            if any(not part for part in phrase):
                index += 1
                continue
            count = 1
            cursor = index + length
            while cursor + length <= total and tuple(keys[cursor : cursor + length]) == phrase:
                count += 1
                cursor += length
            if count > MAX_REPEATS:
                if chosen is None or index < chosen[0] or (index == chosen[0] and length > chosen[1]):
                    chosen = (index, length, count)
            index += 1
    return chosen


def filter_repeated_text(text: str) -> str:
    """Cleaned text. An empty string means the segment should be left out."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return ""
    parts = cleaned.split()
    keys = [word_key(part) for part in parts]
    run = _heavy_run(keys)
    if run is not None:
        start, length, count = run
        end = start + length * count
        if start == 0 and end == len(parts):
            return ""
        kept = parts[:start] + parts[start : start + length] + parts[end:]
        return " ".join(kept)
    if compression_ratio(cleaned) > COMPRESSION_RATIO_LIMIT:
        return ""
    return cleaned


def filter_repeated_words(words: list) -> list:
    """Same rule as filter_repeated_text, on timestamped words.

    An empty list means the segment should be left out. Words with no
    letters are ignored.
    """
    kept_words = [word for word in words if word_key(getattr(word, "text", ""))]
    if not kept_words:
        return []
    keys = [word_key(word.text) for word in kept_words]
    run = _heavy_run(keys)
    if run is not None:
        start, length, count = run
        end = start + length * count
        if start == 0 and end == len(kept_words):
            return []
        return kept_words[:start] + kept_words[start : start + length] + kept_words[end:]
    joined = " ".join(word.text.strip() for word in kept_words)
    if compression_ratio(joined) > COMPRESSION_RATIO_LIMIT:
        return []
    return kept_words
