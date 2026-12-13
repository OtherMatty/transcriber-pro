"""The transcript, and the speaker labels a later rename can change.

A speaker keeps two names:

- engine_id: the id from the speaker engine, such as SPEAKER_00. Stable.
- label: what the text file shows, such as Speaker 1. A later rename changes
  this and leaves engine_id alone. Render the file again after a rename.

Speaker 1 is whoever speaks first, then Speaker 2, and so on.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from transcriber_pro.errors import TranscriberError
from transcriber_pro.progress import format_clock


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


def assign_speakers(lines: list[TranscriptLine], turns: list[SpeakerTurn]) -> list[Speaker]:
    """Label each line with the turn that overlaps it most.

    Numbering follows first appearance, not the engine's own order.
    Equal overlap keeps the earlier turn.
    """
    for line in lines:
        best_id: str | None = None
        best = 0.0
        for turn in turns:
            amount = overlap(line.start, line.end, turn.start, turn.end)
            if amount > best:
                best = amount
                best_id = turn.speaker_id
        line.speaker_engine_id = best_id

    order: list[str] = []
    for line in lines:
        engine_id = line.speaker_engine_id
        if engine_id and engine_id not in order:
            order.append(engine_id)
    return [
        Speaker(engine_id=engine_id, label=f"Speaker {index}")
        for index, engine_id in enumerate(order, start=1)
    ]


def rename_speaker(transcript: Transcript, engine_id: str, new_label: str) -> None:
    """Change the words the file shows. The engine id stays put."""
    label = " ".join(new_label.split())
    if not label:
        raise TranscriberError("A speaker label cannot be empty.")
    for speaker in transcript.speakers:
        if speaker.engine_id == engine_id:
            speaker.label = label
            return
    raise TranscriberError(f"No speaker with id {engine_id}.")


def render_transcript(transcript: Transcript) -> str:
    """Plain text. One spoken segment per line."""
    header = [
        "Transcriber Pro",
        f"Source: {transcript.source_name}",
        f"Mode: {transcript.mode_label} ({transcript.model})",
    ]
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


def write_transcript(transcript: Transcript, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    partial = output_path.with_suffix(output_path.suffix + ".partial")
    text = render_transcript(transcript)
    with partial.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    partial.replace(output_path)
