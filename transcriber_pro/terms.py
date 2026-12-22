"""Known words and names, kept in the user's own folder.

Two kinds of line:

- A word on its own is one to listen for. faster-whisper is biased toward it.
- ``wrong -> right`` fixes a mishearing after the lines are built.

The file is created only when it is missing. An existing file is never
replaced with this starter. Nothing here uses the network.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from transcriber_pro.errors import TranscriberError
from transcriber_pro.paths import terms_path

FORMAT_VERSION = 1
# A hand-edited line longer than this is rejected, so a pasted paragraph
# cannot become a hint or a replacement.
MAX_ENTRY_LENGTH = 80
# faster-whisper keeps at most half the text context (223 tokens on these
# models) and cuts the rest in the middle of the list, which can slice a
# word. 200 characters stays under that even if each character were its own
# token. Stopping at 40 words is the other guard. A long hint list can also
# make the model write a word that was not said. Corrections are not capped.
HOTWORD_CHAR_BUDGET = 200
HOTWORD_TERM_CAP = 40

_FORMAT_RE = re.compile(r"^format\s*[:=]\s*(\d+)\s*$", re.IGNORECASE)

STARTER_TEXT = """\
# Transcriber Pro known terms
# This file is yours. It stays in your user folder.
# Updating or reinstalling the app does not change it.
# You can edit it in Notepad. Save, and the next transcription uses it.
#
# A word on a line by itself is one to listen for.
# A line with -> fixes a mishearing: the wrong spelling, then the right one.
# Lines that start with # are notes. Blank lines are fine.
# The line "format: 1" is the layout version. Leave it as it is.
# The speech engine listens for a short list, the words at the top. Put the important ones first.
#
# Examples, as notes only (not real entries):
# ACMEX
# Max -> ACMEX
# cue are ess tee gee -> QRSTG

format: 1
"""


@dataclass(frozen=True)
class KnownTerms:
    """The list after comments, blanks, and duplicate lines are folded in."""

    plain: tuple[str, ...] = ()
    corrections: tuple[tuple[str, str], ...] = ()
    # Canonical spellings in file order: plain words, then the right-hand
    # side of each correction. The last spelling wins when only the case differs.
    hotwords: tuple[str, ...] = ()

    @staticmethod
    def empty() -> KnownTerms:
        return KnownTerms()

    def bias_terms(self) -> list[str]:
        """The leading words that fit in the hint budget. None are sliced."""
        chosen: list[str] = []
        used = 0
        for term in self.hotwords:
            if len(chosen) >= HOTWORD_TERM_CAP:
                break
            extra = len(term) if not chosen else len(term) + 2
            if extra > HOTWORD_CHAR_BUDGET or used + extra > HOTWORD_CHAR_BUDGET:
                break
            chosen.append(term)
            used += extra
        return chosen

    def hotwords_prompt(self) -> str | None:
        """Comma-separated hint text, or None when there is nothing to send."""
        chosen = self.bias_terms()
        if not chosen:
            return None
        return ", ".join(chosen)


@dataclass(frozen=True)
class _Row:
    kind: str
    line_index: int
    heard: str
    written: str


def resolve_terms_path(explicit: str | Path | None = None) -> Path:
    """``--terms-file`` wins, then TRANSCRIBER_PRO_TERMS, then the user folder."""
    if explicit is not None and str(explicit).strip():
        return Path(explicit)
    return terms_path()


def load_terms_if_present(path: Path) -> KnownTerms:
    """Read the list. A missing file means no terms, and is not created."""
    if not path.exists():
        return KnownTerms.empty()
    if not path.is_file():
        raise TranscriberError(f"The known terms path is a folder, not a file: {path}")
    return known_from_text(read_terms_text(path), path)


def describe_for_run(known: KnownTerms, *, biasing: bool = True) -> str | None:
    """One progress line, or None when the list will not change this run.

    biasing is True only when the chosen speech engine actually listens
    for the hint list. Quality's Parakeet plug-in does not, so the line
    says corrections will be applied after transcription.
    """
    if not known.hotwords and not known.corrections:
        return None
    count = len(known.corrections)
    label = "correction" if count == 1 else "corrections"
    if not biasing:
        if count == 0:
            return (
                "Known terms: this Quality engine does not listen for extra words "
                "during recognition. Post-transcription corrections will be applied "
                "when a correction is on the list."
            )
        return (
            "Known terms: this Quality engine does not listen for extra words "
            f"during recognition. {count} {label} will be applied after."
        )
    bias = known.bias_terms()
    total = len(known.hotwords)
    if total == 0:
        listen = "no words to listen for"
    elif len(bias) == total == 1:
        listen = "listening for 1 word"
    elif len(bias) == total:
        listen = f"listening for {total} words"
    else:
        listen = f"listening for {len(bias)} of {total} words"
    if count == 0:
        return f"Known terms: {listen}."
    return f"Known terms: {listen}. {count} {label} will be applied after."


def format_terms_list(path: Path) -> str:
    """The text for ``terms list``. Does not create the file."""
    if not path.exists():
        return _empty_list(path, exists=False)
    if not path.is_file():
        raise TranscriberError(f"The known terms path is a folder, not a file: {path}")
    known = known_from_text(read_terms_text(path), path)
    if not known.plain and not known.corrections:
        return _empty_list(path, exists=True)
    lines = [f"File: {path}", "", "Listen for:"]
    if known.plain:
        lines.extend(f"  {term}" for term in known.plain)
    else:
        lines.append("  (none)")
    lines.extend(["", "Corrections:"])
    if known.corrections:
        lines.extend(f"  {heard} -> {written}" for heard, written in known.corrections)
    else:
        lines.append("  (none)")
    prompt = known.hotwords_prompt()
    lines.append("")
    if prompt is None:
        lines.append("Speech engine listens for: (none)")
    elif len(known.bias_terms()) == len(known.hotwords):
        lines.append(f"Speech engine listens for: {prompt}")
    else:
        lines.append(
            f"Speech engine listens for the first {len(known.bias_terms())} "
            f"of {len(known.hotwords)}: {prompt}"
        )
        if known.corrections:
            lines.append("Every correction is still applied.")
    return "\n".join(lines) + "\n"


def apply_corrections(
    lines: Sequence[object],
    corrections: Sequence[tuple[str, str]],
) -> list[tuple[str, str, int]]:
    """Replace mishearings in each line's spoken text.

    Whole word or whole phrase only, so "Max" does not change "Maximum".
    The match ignores case. The replacement is the spelling from the file.
    Longer phrases are tried first. One pass: a replacement is not corrected
    again. ``lines`` are objects with a ``text`` attribute. The header,
    the recording name, and speaker labels are not in that text.
    """
    pairs = [(heard, written) for heard, written in corrections if heard and written]
    if not pairs or not lines:
        return []
    ordered = sorted(
        enumerate(pairs),
        key=lambda item: (-len(item[1][0].split()), -len(item[1][0]), item[0]),
    )
    patterns = [f"({_bounded(heard)})" for _, (heard, _written) in ordered]
    regex = re.compile("|".join(patterns), re.IGNORECASE)
    counts = [0] * len(ordered)

    def replace(match: re.Match[str]) -> str:
        index = (match.lastindex or 1) - 1
        counts[index] += 1
        return ordered[index][1][1]

    for line in lines:
        line.text = regex.sub(replace, line.text)  # type: ignore[attr-defined]
    by_key: dict[str, int] = {}
    for position, (_origin, (heard, _written)) in enumerate(ordered):
        by_key[heard.casefold()] = counts[position]
    changes: list[tuple[str, str, int]] = []
    for heard, written in pairs:
        count = by_key.get(heard.casefold(), 0)
        if count:
            changes.append((heard, written, count))
            by_key[heard.casefold()] = 0
    return changes


def ensure_terms_file(path: Path) -> bool:
    """Create the starter if the path is missing. Never rewrite an existing file.

    Returns True when a new file was created.
    """
    if path.exists():
        if not path.is_file():
            raise TranscriberError(f"The known terms path is a folder, not a file: {path}")
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise TranscriberError(
            f"Could not create the folder for the known terms file: {path.parent}. "
            f"Reason: {exc.strerror or exc}"
        ) from exc
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(STARTER_TEXT)
    except FileExistsError:
        return False
    return True


def add_plain(path: Path, term: str) -> str:
    """Add a word to listen for, or refresh its spelling. Returns a message."""
    cleaned = _validate_cli(term)
    _reject_format_word(cleaned)
    _prepare(path)
    original, newline = _read_for_edit(path)
    lines = original.splitlines()
    rows = _rows(lines, path)
    key = cleaned.casefold()
    conflict = next(
        (row for row in rows if row.kind == "correction" and row.heard.casefold() == key),
        None,
    )
    if conflict is not None:
        raise TranscriberError(
            f'"{cleaned}" is the misheard side of a correction that writes "{conflict.written}". '
            "Remove that correction first if you want the speech engine to listen for it:\n"
            f"transcriber-pro terms remove {conflict.heard}\n"
            f"File: {path}"
        )
    hits = [row for row in rows if row.kind == "plain" and row.heard.casefold() == key]
    if len(hits) == 1 and hits[0].heard == cleaned:
        return f"{cleaned} is already on the list.\nFile: {path}"
    if hits:
        lines[hits[0].line_index] = cleaned
        drop = {row.line_index for row in hits[1:]}
        lines = [line for index, line in enumerate(lines) if index not in drop]
        if hits[0].heard != cleaned:
            message = f"Updated the spelling to {cleaned}."
        else:
            message = f"{cleaned} is already on the list. Removed a duplicate line."
    else:
        _ensure_format_line(lines)
        lines.append(cleaned)
        message = f"Added {cleaned}."
    _write_lines(path, lines, newline)
    return f"{message}\nFile: {path}"


def add_correction(path: Path, heard: str, written: str) -> str:
    """Map a mishearing to the right spelling. The right spelling is also a hint."""
    heard_text = _validate_cli(heard)
    written_text = _validate_cli(written)
    _reject_format_word(heard_text)
    _reject_format_word(written_text)
    if heard_text == written_text:
        raise TranscriberError(
            "Those are the same word. A correction needs the spelling you get "
            "and the spelling you want, for example:\n"
            "transcriber-pro terms add Max ACMEX"
        )
    _prepare(path)
    original, newline = _read_for_edit(path)
    lines = original.splitlines()
    rows = _rows(lines, path)
    key = heard_text.casefold()
    plain_hits = [row for row in rows if row.kind == "plain" and row.heard.casefold() == key]
    corr_hits = [row for row in rows if row.kind == "correction" and row.heard.casefold() == key]
    new_line = f"{heard_text} -> {written_text}"
    already = (
        len(corr_hits) == 1
        and not plain_hits
        and corr_hits[0].heard == heard_text
        and corr_hits[0].written == written_text
    )
    if already:
        return f'Already changing "{heard_text}" to "{written_text}".\nFile: {path}'
    if corr_hits:
        lines[corr_hits[0].line_index] = new_line
        drop = {row.line_index for row in corr_hits[1:]} | {row.line_index for row in plain_hits}
        drop.discard(corr_hits[0].line_index)
        lines = [line for index, line in enumerate(lines) if index not in drop]
        message = f'Updated "{heard_text}". It now changes to "{written_text}".'
    else:
        drop = {row.line_index for row in plain_hits}
        lines = [line for index, line in enumerate(lines) if index not in drop]
        _ensure_format_line(lines)
        lines.append(new_line)
        message = f'Will change "{heard_text}" to "{written_text}".'
    if plain_hits:
        message += (
            f' "{heard_text}" was taken off the listen-for list '
            "so the wrong spelling is not hinted."
        )
    _write_lines(path, lines, newline)
    return f"{message}\nFile: {path}"


def remove_term(path: Path, text: str) -> str:
    """Remove a listen-for word, or a correction, by the misheard spelling."""
    cleaned = _validate_cli(text)
    if not path.exists():
        raise TranscriberError(f'"{cleaned}" is not in the known terms list.\nFile: {path}')
    if not path.is_file():
        raise TranscriberError(f"The known terms path is a folder, not a file: {path}")
    original, newline = _read_for_edit(path)
    lines = original.splitlines()
    rows = _rows(lines, path)
    key = cleaned.casefold()
    plain_hits = [row for row in rows if row.kind == "plain" and row.heard.casefold() == key]
    corr_hits = [row for row in rows if row.kind == "correction" and row.heard.casefold() == key]
    if not plain_hits and not corr_hits:
        targets = [row for row in rows if row.kind == "correction" and row.written.casefold() == key]
        if targets:
            heard = targets[0].heard
            raise TranscriberError(
                f'"{cleaned}" is the spelling a correction writes, not a word to remove. '
                "To drop that correction, remove the misheard word:\n"
                f"transcriber-pro terms remove {heard}\n"
                f"File: {path}"
            )
        raise TranscriberError(f'"{cleaned}" is not in the known terms list.\nFile: {path}')
    drop = {row.line_index for row in plain_hits + corr_hits}
    kept = [line for index, line in enumerate(lines) if index not in drop]
    _write_lines(path, kept, newline)
    parts: list[str] = []
    if plain_hits:
        parts.append(f"Removed {plain_hits[0].heard}.")
    seen: set[str] = set()
    for row in corr_hits:
        marker = row.heard.casefold()
        if marker in seen:
            continue
        seen.add(marker)
        parts.append(f'Removed the correction "{row.heard}" -> "{row.written}".')
    return "\n".join(parts) + f"\nFile: {path}"


def known_from_text(text: str, path: Path) -> KnownTerms:
    rows = _rows(text.splitlines(), path)
    plain_order: list[str] = []
    plain_spelling: dict[str, str] = {}
    corr_order: list[str] = []
    corr_value: dict[str, tuple[str, str]] = {}
    for row in rows:
        if row.kind == "plain":
            key = row.heard.casefold()
            if key not in plain_spelling:
                plain_order.append(key)
            plain_spelling[key] = row.heard
            continue
        key = row.heard.casefold()
        if key not in corr_value:
            corr_order.append(key)
        corr_value[key] = (row.heard, row.written)

    # Hints use the winning spelling only. An earlier correction that a later
    # line replaced must not leave its old target in the hint list.
    hot_order: list[str] = []
    hot_spelling: dict[str, str] = {}

    def note(spelling: str) -> None:
        key = spelling.casefold()
        if key not in hot_spelling:
            hot_order.append(key)
        hot_spelling[key] = spelling

    seen_plain: set[str] = set()
    seen_corr: set[str] = set()
    for row in rows:
        if row.kind == "plain":
            key = row.heard.casefold()
            if key in corr_value or key in seen_plain:
                # A mishearing is not a hint, and a repeated word is one hint.
                continue
            seen_plain.add(key)
            note(plain_spelling[key])
            continue
        key = row.heard.casefold()
        if key in seen_corr:
            continue
        seen_corr.add(key)
        note(corr_value[key][1])
    return KnownTerms(
        plain=tuple(plain_spelling[key] for key in plain_order),
        corrections=tuple(corr_value[key] for key in corr_order),
        hotwords=tuple(hot_spelling[key] for key in hot_order),
    )


def read_terms_text(path: Path) -> str:
    """UTF-8, with or without a BOM. Notepad's Unicode save is UTF-16."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise TranscriberError(
            f"Could not read the known terms file: {path}. Reason: {exc.strerror or exc}"
        ) from exc
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeError as exc:
            raise TranscriberError(_utf8_message(path)) from exc
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise TranscriberError(_utf8_message(path)) from exc


def _empty_list(path: Path, *, exists: bool) -> str:
    if exists:
        lead = "No terms yet."
    else:
        lead = "No terms yet. The file is created when you add the first word."
    return (
        f"File: {path}\n"
        "\n"
        f"{lead}\n"
        "Add a word to listen for:\n"
        "transcriber-pro terms add ACMEX\n"
        "Fix a mishearing (wrong spelling, then the right one):\n"
        "transcriber-pro terms add Max ACMEX\n"
    )


def _utf8_message(path: Path) -> str:
    return (
        f"The known terms file is not UTF-8 text: {path}. "
        "Open it in Notepad, choose Save as, and pick UTF-8. The file was not changed."
    )


def _unknown_format(path: Path, number: int) -> str:
    return (
        f"The known terms file uses format {number}. "
        f"This version of Transcriber Pro reads format {FORMAT_VERSION}. "
        "The file was not changed, so a newer app can still read it. "
        f"Path: {path}"
    )


def _normalize_phrase(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    return " ".join(text.split())


def _problem(cleaned: str) -> str | None:
    if not cleaned:
        return "A word or phrase cannot be empty."
    if "->" in cleaned:
        return (
            'A term cannot contain "->". '
            "To fix a mishearing, run: transcriber-pro terms add Max ACMEX"
        )
    if len(cleaned) > MAX_ENTRY_LENGTH:
        return f"Keep each word or phrase under {MAX_ENTRY_LENGTH} characters."
    if any(ord(char) < 32 for char in cleaned):
        return "A term cannot contain a line break or other control character."
    return None


def _validate_cli(value: str) -> str:
    cleaned = _normalize_phrase(value)
    problem = _problem(cleaned)
    if problem:
        raise TranscriberError(problem)
    return cleaned


def _reject_format_word(cleaned: str) -> None:
    if _FORMAT_RE.match(cleaned):
        raise TranscriberError(
            '"format: 1" is the layout version, not a term. Leave that line as it is.'
        )


def _classify_line(
    raw: str,
    path: Path,
    line_number: int,
) -> tuple[str, ...] | None:
    stripped = raw.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if "->" in stripped:
        heard_raw, _arrow, written_raw = stripped.partition("->")
        if "->" in written_raw:
            raise _line_error(path, line_number, raw, "Use only one -> on a line.")
        heard = _normalize_phrase(heard_raw)
        written = _normalize_phrase(written_raw)
        for side in (heard, written):
            problem = _problem(side)
            if problem:
                raise _line_error(path, line_number, raw, problem)
            if _FORMAT_RE.match(side):
                raise _line_error(
                    path,
                    line_number,
                    raw,
                    '"format: 1" is the layout version, not a term.',
                )
        if heard == written:
            raise _line_error(path, line_number, raw, "The two sides are the same word.")
        return ("correction", heard, written)
    if match := _FORMAT_RE.match(stripped):
        return ("format", match.group(1))
    cleaned = _normalize_phrase(stripped)
    problem = _problem(cleaned)
    if problem:
        raise _line_error(path, line_number, raw, problem)
    return ("plain", cleaned)


def _line_error(path: Path, line_number: int, raw: str, detail: str) -> TranscriberError:
    shown = raw.strip()
    if len(shown) > 80:
        shown = shown[:77] + "..."
    return TranscriberError(
        f"The known terms file has a line I could not read (line {line_number}): {shown}. "
        f"{detail} The file was not changed. Path: {path}"
    )


def _rows(lines: list[str], path: Path) -> list[_Row]:
    rows: list[_Row] = []
    for index, raw in enumerate(lines):
        item = _classify_line(raw, path, index + 1)
        if item is None:
            continue
        if item[0] == "format":
            number = int(item[1])
            if number != FORMAT_VERSION:
                raise TranscriberError(_unknown_format(path, number))
            continue
        if item[0] == "plain":
            rows.append(_Row("plain", index, item[1], item[1]))
            continue
        rows.append(_Row("correction", index, item[1], item[2]))
    return rows


def _prepare(path: Path) -> None:
    if path.exists() and not path.is_file():
        raise TranscriberError(f"The known terms path is a folder, not a file: {path}")
    if not path.exists():
        ensure_terms_file(path)


def _read_for_edit(path: Path) -> tuple[str, str]:
    text = read_terms_text(path)
    newline = "\r\n" if "\r\n" in text else "\n"
    return text, newline


def _ensure_format_line(lines: list[str]) -> None:
    for line in lines:
        if _FORMAT_RE.match(line.strip()):
            return
    marker = f"format: {FORMAT_VERSION}"
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            lines.insert(index, marker)
            return
    lines.append(marker)


def _write_lines(path: Path, lines: list[str], newline: str) -> None:
    body = newline.join(lines)
    if not body.endswith(("\n", "\r\n")):
        body += newline
    partial = path.with_name(path.name + ".partial")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with partial.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(body)
        partial.replace(path)
    except OSError as exc:
        partial.unlink(missing_ok=True)
        raise TranscriberError(
            f"Could not save the known terms file: {path}. Reason: {exc.strerror or exc}"
        ) from exc


def _bounded(phrase: str) -> str:
    """A whole-word or whole-phrase pattern. Punctuation in the phrase stays literal."""
    words = phrase.split()
    body = r"\s+".join(re.escape(word) for word in words)
    return rf"(?<!\w){body}(?!\w)"
