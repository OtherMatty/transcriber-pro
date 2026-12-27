"""The transcript, and the speaker labels a rename can change.

A speaker keeps two names:

- engine_id: the id from the speaker engine, such as SPEAKER_00. Stable.
  It is used while the transcript is built. The saved text file does not
  include it.
- label: what the text file shows, such as Speaker 1. A rename changes
  this and leaves engine_id alone.

Speaker 1 is whoever speaks first, then Speaker 2, and so on.
The saved file is renamed with `transcriber-pro rename`, which rewrites
those labels and saves the text again. It does not run a model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from transcriber_pro.errors import TranscriberError
from transcriber_pro.progress import format_clock

_STAMPED_LINE = re.compile(r"^\[(\d{2,}:\d{2}:\d{2})\] (.*)$")


@dataclass
class Speaker:
    engine_id: str
    label: str


@dataclass
class TranscriptLine:
    start: float
    end: float
    text: str
    speaker_engine_id: str | None = None


@dataclass
class Transcript:
    source_name: str
    mode_label: str
    model: str
    language: str | None
    duration_seconds: float | None
    lines: list[TranscriptLine] = field(default_factory=list)
    speakers: list[Speaker] = field(default_factory=list)
    # (misheard spelling, wanted spelling, how many times). Spoken text only.
    term_changes: list[tuple[str, str, int]] = field(default_factory=list)
    # "CPU, int8" or "GPU, float16". Omitted when a caller does not set it.
    device_label: str | None = None

    def label_for(self, engine_id: str | None) -> str | None:
        if not engine_id:
            return None
        for speaker in self.speakers:
            if speaker.engine_id == engine_id:
                return speaker.label
        return None


@dataclass(frozen=True)
class SpeakerTurn:
    start: float
    end: float
    speaker_id: str


def overlap(start_a: float, end_a: float, start_b: float, end_b: float) -> float:
    return max(0.0, min(end_a, end_b) - max(start_a, start_b))


@dataclass(frozen=True)
class TimedWord:
    """One word and when it was spoken. Used to split a line at a speaker change."""

    start: float
    end: float
    text: str


def speaker_for_interval(start: float, end: float, turns: list[SpeakerTurn]) -> str | None:
    """The speaker who overlaps this span most, or the nearest one.

    A short word can fall in a gap between turns. When speakers are on,
    that word still gets a label. The nearest turn in time is used.
    Equal overlap, or an equal distance, keeps the earlier turn.
    """
    if not turns or end < start:
        return None
    best_id: str | None = None
    best = 0.0
    for turn in turns:
        amount = overlap(start, end, turn.start, turn.end)
        if amount > best:
            best = amount
            best_id = turn.speaker_id
    if best_id is not None:
        return best_id
    midpoint = (start + end) / 2.0
    nearest_id: str | None = None
    nearest_distance: float | None = None
    for turn in turns:
        if midpoint < turn.start:
            distance = turn.start - midpoint
        elif midpoint > turn.end:
            distance = midpoint - turn.end
        else:
            distance = 0.0
        if nearest_distance is None or distance < nearest_distance:
            nearest_distance = distance
            nearest_id = turn.speaker_id
    return nearest_id


def speaker_labels(lines: list[TranscriptLine]) -> list[Speaker]:
    """Speaker 1 is whoever appears first, then Speaker 2, and so on."""
    order: list[str] = []
    for line in lines:
        engine_id = line.speaker_engine_id
        if engine_id and engine_id not in order:
            order.append(engine_id)
    return [
        Speaker(engine_id=engine_id, label=f"Speaker {index}")
        for index, engine_id in enumerate(order, start=1)
    ]


def assign_speakers(lines: list[TranscriptLine], turns: list[SpeakerTurn]) -> list[Speaker]:
    """Label each line. A line with no overlap still gets the nearest speaker."""
    for line in lines:
        line.speaker_engine_id = speaker_for_interval(line.start, line.end, turns)
    return speaker_labels(lines)


def group_words_into_lines(
    words: list[TimedWord],
    turns: list[SpeakerTurn],
) -> list[TranscriptLine]:
    """One line per run of the same speaker.

    Consecutive words from the same speaker stay on one line. A speaker
    change starts a new line, with the time of the first word of that run.
    """
    lines: list[TranscriptLine] = []
    for word in words:
        text = " ".join(word.text.split())
        if not text:
            continue
        speaker_id = speaker_for_interval(word.start, word.end, turns)
        if lines and lines[-1].speaker_engine_id == speaker_id:
            lines[-1].text = f"{lines[-1].text} {text}"
            lines[-1].end = max(lines[-1].end, word.end)
            continue
        lines.append(
            TranscriptLine(
                start=word.start,
                end=word.end,
                text=text,
                speaker_engine_id=speaker_id,
            )
        )
    return lines


def clean_speaker_label(raw: str) -> str:
    """One line, with no comma or colon, so the text file can be read again."""
    label = " ".join(raw.split())
    if not label:
        raise TranscriberError("A speaker label cannot be empty.")
    if "," in label or ":" in label:
        raise TranscriberError("A speaker name cannot include a comma or a colon.")
    return label


def parse_rename_spec(spec: str) -> tuple[str, str]:
    """'Speaker 1=Alex Rivera' -> ('Speaker 1', 'Alex Rivera')."""
    if "=" not in spec:
        raise TranscriberError(
            'A rename needs an equals sign, such as --name "Speaker 1=Alex".'
        )
    old_raw, new_raw = spec.split("=", 1)
    old = " ".join(old_raw.split())
    if not old:
        raise TranscriberError("A speaker label cannot be empty.")
    return old, clean_speaker_label(new_raw)


def rename_mapping(specs: list[str]) -> dict[str, str]:
    """The --name values, in the order they were given."""
    mapping: dict[str, str] = {}
    for spec in specs:
        old, new = parse_rename_spec(spec)
        if old in mapping:
            raise TranscriberError(f"{old} was given two names.")
        mapping[old] = new
    if not mapping:
        raise TranscriberError('Pass at least one --name "Speaker 1=Alex".')
    return mapping


def rename_speaker(transcript: Transcript, engine_id: str, new_label: str) -> None:
    """Change the words the file shows. The engine id stays put."""
    label = clean_speaker_label(new_label)
    for speaker in transcript.speakers:
        if speaker.engine_id == engine_id:
            speaker.label = label
            return
    raise TranscriberError(f"No speaker with id {engine_id}.")


def rename_transcript_text(text: str, renames: dict[str, str]) -> str:
    """Replace speaker labels in a saved transcript. Spoken words stay put.

    The Speakers line is the list of labels. A line such as
    `[00:00:01] Speaker 1: Hello` changes the label and keeps Hello.
    A later mention of the old label inside the spoken words is left alone.
    Speaker 1 and Speaker 10 are different labels.
    """
    if not renames:
        raise TranscriberError('Pass at least one --name "Speaker 1=Alex".')
    lines = text.splitlines()
    header_end = len(lines)
    for index, line in enumerate(lines):
        if line == "":
            header_end = index
            break
    speaker_rows = [
        index
        for index, line in enumerate(lines[:header_end])
        if line.startswith("Speakers:")
    ]
    if not speaker_rows:
        raise TranscriberError(
            "This transcript has no speaker labels to rename. "
            "Speaker names are added when a Hugging Face token is set."
        )
    if len(speaker_rows) > 1:
        raise TranscriberError("This transcript has more than one Speakers line.")
    header = lines[speaker_rows[0]]
    prefix = "Speakers: "
    if not header.startswith(prefix):
        raise TranscriberError(
            "The Speakers line could not be read. Expected names separated by a comma and a space."
        )
    labels = [part.strip() for part in header[len(prefix) :].split(",")]
    if not labels or any(not label for label in labels):
        raise TranscriberError(
            "The Speakers line could not be read. Expected names separated by a comma and a space."
        )
    missing = [old for old in renames if old not in labels]
    if missing:
        raise TranscriberError(
            f"No speaker labeled {missing[0]}. This file has: {', '.join(labels)}."
        )
    final: list[str] = []
    seen: set[str] = set()
    for label in labels:
        renamed = renames.get(label, label)
        if renamed in seen:
            raise TranscriberError(
                f"{renamed} would be used for two speakers. Choose a different name."
            )
        seen.add(renamed)
        final.append(renamed)
    lines[speaker_rows[0]] = prefix + ", ".join(final)
    by_length = sorted(labels, key=len, reverse=True)
    for index, line in enumerate(lines):
        match = _STAMPED_LINE.match(line)
        if not match:
            continue
        rest = match.group(2)
        for label in by_length:
            label_prefix = f"{label}: "
            if rest.startswith(label_prefix):
                renamed = renames.get(label, label)
                lines[index] = f"[{match.group(1)}] {renamed}: {rest[len(label_prefix):]}"
                break
    return "\n".join(lines) + "\n"


def resolve_renamed_output(source: Path, out: Path | None) -> Path:
    """In place, or the file or folder given with --out."""
    if out is None:
        return source
    raw = str(out)
    if raw.endswith(("/", "\\")) or (out.exists() and out.is_dir()):
        return out / source.name
    return out


def rename_transcript_file(
    source: Path | str,
    renames: dict[str, str],
    output: Path | str | None = None,
) -> Path:
    """Rewrite a saved transcript. No model is loaded and nothing is uploaded."""
    path = Path(source)
    if path.is_dir():
        raise TranscriberError(f"That path is a folder, not a transcript: {path}")
    if not path.is_file():
        raise TranscriberError(f"Could not find the file: {path}")
    try:
        original = path.read_text(encoding="utf-8")
    except UnicodeError as exc:
        raise TranscriberError("The transcript could not be read as a text file.") from exc
    updated = rename_transcript_text(original, renames)
    destination = resolve_renamed_output(path, None if output is None else Path(output))
    write_text_file(destination, updated)
    return destination


def render_transcript(transcript: Transcript) -> str:
    """Plain text. One spoken segment per line.

    term_changes, when set, are listed at the bottom so a correction is visible.
    """
    header = [
        "Transcriber Pro",
        f"Source: {transcript.source_name}",
        f"Mode: {transcript.mode_label} ({transcript.model})",
    ]
    if transcript.device_label:
        header.append(f"Device: {transcript.device_label}")
    if transcript.language:
        header.append(f"Language: {transcript.language}")
    if transcript.duration_seconds is not None:
        header.append(f"Duration: {format_clock(transcript.duration_seconds)}")
    if transcript.speakers:
        names = ", ".join(speaker.label for speaker in transcript.speakers)
        header.append(f"Speakers: {names}")
    header.append("")

    body: list[str] = []
    for line in transcript.lines:
        text = " ".join(line.text.split())
        if not text:
            continue
        stamp = format_clock(line.start)
        label = transcript.label_for(line.speaker_engine_id)
        if label:
            body.append(f"[{stamp}] {label}: {text}")
        else:
            body.append(f"[{stamp}] {text}")
    if not body:
        body.append("No speech was found in this file.")
    if transcript.term_changes:
        body.append("")
        body.append("Known terms")
        for heard, written, count in transcript.term_changes:
            if count == 1:
                body.append(f'Changed "{heard}" to "{written}".')
            else:
                body.append(f'Changed "{heard}" to "{written}" ({count} times).')
    return "\n".join(header + body) + "\n"


def resolve_output_path(audio: Path, out: Path | None) -> Path:
    """Next to the recording, or the file or folder given with --out.

    An existing folder, or a path that ends with a slash, receives
    `<recording name>.txt` inside it. Anything else is the file path.
    """
    if out is None:
        return audio.with_suffix(".txt")
    raw = str(out)
    if raw.endswith(("/", "\\")) or (out.exists() and out.is_dir()):
        return out / f"{audio.stem}.txt"
    return out


def write_text_file(path: Path, text: str) -> None:
    """Write text, then replace the destination. A crash does not leave a half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    with partial.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    partial.replace(path)


def write_transcript(transcript: Transcript, output_path: Path) -> None:
    write_text_file(output_path, render_transcript(transcript))
