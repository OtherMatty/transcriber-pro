"""Turn Parakeet SentencePiece tokens into words with start and end times.

A token that starts a word begins with the SentencePiece mark ▁. Later
pieces of the same word have no mark. timestamps[i] is the start of
tokens[i]. durations[i], when present, is how long that token lasts.
Each chunk's times are offset by the chunk start so they match the
original recording, which is what speaker alignment needs.
"""

from __future__ import annotations

from transcriber_pro.transcript import TimedWord

_SPECIAL_PREFIX = "<|"
_MARK = "▁"


def words_from_tokens(
    tokens: list[str] | tuple[str, ...],
    timestamps: list[float] | tuple[float, ...],
    durations: list[float] | tuple[float, ...] | None = None,
    *,
    offset: float = 0.0,
    chunk_end: float | None = None,
) -> list[TimedWord]:
    """Rebuild words from tokens. Times are seconds on the original recording."""
    pieces: list[tuple[str, float, float]] = []
    count = min(len(tokens), len(timestamps))
    duration_list = list(durations) if durations is not None else []
    for index in range(count):
        raw = str(tokens[index] or "")
        if not raw or _is_special(raw):
            continue
        start = float(timestamps[index]) + offset
        if index < len(duration_list) and duration_list[index] is not None:
            end = start + max(0.0, float(duration_list[index]))
        elif index + 1 < count:
            end = float(timestamps[index + 1]) + offset
        elif chunk_end is not None:
            end = max(start, float(chunk_end))
        else:
            end = start + 0.04
        if end < start:
            end = start
        pieces.append((raw, start, end))

    words: list[TimedWord] = []
    current_text = ""
    current_start = 0.0
    current_end = 0.0
    for raw, start, end in pieces:
        starts_word = raw.startswith(_MARK) or raw.startswith(" ") or not current_text
        text = raw.replace(_MARK, "").strip() if starts_word else raw.replace(_MARK, "")
        if starts_word:
            if current_text:
                words.append(TimedWord(current_start, current_end, current_text))
            current_text = text
            current_start = start
            current_end = end
            continue
        if not current_text:
            current_text = text
            current_start = start
            current_end = end
            continue
        current_text += text
        current_end = max(current_end, end)
    if current_text:
        words.append(TimedWord(current_start, current_end, current_text))
    return [word for word in words if word.text]


def _is_special(token: str) -> bool:
    stripped = token.strip()
    return stripped.startswith(_SPECIAL_PREFIX) and stripped.endswith("|>")
