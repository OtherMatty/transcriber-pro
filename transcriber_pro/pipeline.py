"""One file in, one text file out.

Speech runs first. The speech model is released. Speaker recognition runs
second, and only when a token is available. If speakers fail, the words are
still saved. The capability check runs before either model is loaded.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from transcriber_pro.capability import VERDICT_SLOW, VERDICT_WONT_FIT, check_mode_fits
from transcriber_pro.config import config_token_hint, read_hf_token, resolve_runtime_request
from transcriber_pro.engines.registry import build_speaker_engine, build_speech_engine
from transcriber_pro.errors import TranscriberError, public_error
from transcriber_pro.hardware import describe_runtime, resolve_runtime
from transcriber_pro.progress import ProgressReporter, format_clock
from transcriber_pro.runtime import prepare_runtime
from transcriber_pro.settings import (
    AUDIO_SUFFIXES,
    DEFAULT_MODE,
    DEFAULT_SPEAKER_ENGINE,
    DEFAULT_SPEECH_ENGINE,
    ENGLISH_LANGUAGE,
    get_mode,
    validate_language,
)
from transcriber_pro.terms import (
    apply_corrections,
    describe_for_run,
    load_terms_if_present,
    resolve_terms_path,
)
from transcriber_pro.transcript import (
    TimedWord,
    Transcript,
    TranscriptLine,
    assign_speakers,
    group_words_into_lines,
    resolve_output_path,
    speaker_labels,
    write_transcript,
)

_NO_TOKEN_NOTE = (
    "Speaker labels are off because no Hugging Face token was found. "
    "The words will still be transcribed. To add Speaker 1, Speaker 2, and so on, "
    "create a free Hugging Face token and accept the model terms. "
    "The steps are in docs/SETUP-WINDOWS.md."
)


@dataclass
class RunResult:
    transcript: Transcript
    output_path: Path
    speakers_used: bool
    note: str | None


def decide_speakers(choice: bool | None, token: str | None) -> tuple[bool, str | None]:
    """choice None follows the token. True requires one. False skips speakers."""
    if choice is False:
        return False, "Speaker labels are off (--no-speakers)."
    if choice is True and not token:
        raise TranscriberError(
            "Speaker labels were requested, but no Hugging Face token was found. "
            "Add one by following docs/SETUP-WINDOWS.md, or run again with --no-speakers."
        )
    if token:
        return True, None
    return False, _NO_TOKEN_NOTE


def transcribe_file(
    audio_path: Path | str,
    *,
    mode: str = DEFAULT_MODE,
    output: Path | str | None = None,
    language: str = ENGLISH_LANGUAGE,
    speakers: bool | None = None,
    offline: bool = False,
    speech_engine_name: str = DEFAULT_SPEECH_ENGINE,
    speaker_engine_name: str = DEFAULT_SPEAKER_ENGINE,
    speech_engine=None,
    speaker_engine=None,
    progress: ProgressReporter | None = None,
    force: bool = False,
    terms_file: Path | str | None = None,
    device: str | None = None,
    precision: str | None = None,
) -> RunResult:
    prepare_runtime(offline=offline)
    selected = get_mode(mode)
    source = Path(audio_path)
    if not source.is_file():
        raise TranscriberError(f"Could not find the file: {source}")
    language_code = validate_language(selected, language)
    destination = resolve_output_path(source, None if output is None else Path(output))
    if destination.resolve() == source.resolve():
        raise TranscriberError(
            "The text file would overwrite the recording. Choose a different --out path."
        )

    known = load_terms_if_present(resolve_terms_path(terms_file))
    assessment = check_mode_fits(selected.name, force=force)
    reporter = progress if progress is not None else ProgressReporter()
    if assessment.verdict == VERDICT_WONT_FIT:
        reporter.message(f"Warning: continuing because --force was set. {assessment.reason}")
    elif assessment.verdict == VERDICT_SLOW:
        reporter.message(f"Warning: {assessment.reason}")
    token = read_hf_token()
    speakers_on, note = decide_speakers(speakers, token)
    if not speakers_on and speakers is not False:
        hint = config_token_hint()
        if hint:
            note = hint

    requested_device, requested_precision, _overrides = resolve_runtime_request(
        device,
        precision,
    )
    runtime = resolve_runtime(requested_device, requested_precision)

    reporter.message("Transcriber Pro")
    reporter.message(
        f"Mode: {selected.label} ({selected.model}). "
        f"{'Offline: the network will not be used.' if offline else 'A first run may download the model.'}"
    )
    reporter.message(describe_runtime(runtime, speakers=speakers_on))
    reporter.message(f"File: {source.name}")
    suffix = source.suffix.lower()
    if suffix not in AUDIO_SUFFIXES:
        reporter.message(
            f"This file ends with {suffix or 'no extension'}. The app will still try to read it."
        )
    if note and not speakers_on:
        reporter.message(note)
    terms_note = describe_for_run(known)
    if terms_note:
        reporter.message(terms_note)

    started = time.perf_counter()
    engine = speech_engine or build_speech_engine(
        speech_engine_name,
        mode=selected,
        offline=offline,
        device=runtime.speech_device,
        compute_type=runtime.compute_type,
        compute_fallbacks=runtime.compute_fallbacks,
        allow_cpu_fallback=runtime.requested_device == "auto",
    )
    try:
        speech = engine.transcribe(
            source,
            language=language_code,
            on_progress=reporter,
        )
    finally:
        engine.close()

    turns = []
    speakers_used = False
    if speakers_on:
        reporter.message("Speech model is unloaded. Starting speaker recognition.")
        recognizer = speaker_engine or build_speaker_engine(
            speaker_engine_name,
            offline=offline,
            token=token or "",
            device=runtime.speaker_device,
        )
        try:
            try:
                diarization = recognizer.diarize(source, on_progress=reporter)
            finally:
                recognizer.close()
            turns = diarization.turns
            speakers_used = True
        except Exception as exc:
            note = _speaker_kept_words(exc)
            reporter.message(note)
            turns = []
            speakers_used = False

    lines, speaker_rows = _lines_for_transcript(speech.segments, turns)
    term_changes = apply_corrections(lines, known.corrections)
    transcript = Transcript(
        source_name=source.name,
        mode_label=selected.label,
        model=selected.model,
        language=speech.language or language_code,
        duration_seconds=speech.duration_seconds,
        lines=lines,
        speakers=speaker_rows,
        term_changes=term_changes,
        device_label=runtime.speech_label,
    )
    if speakers_used and speaker_rows:
        note = "Speaker labels are on."
    elif speakers_used:
        note = (
            "Speaker recognition ran, but no speaker labels matched the words. "
            "The words were saved."
        )
    write_transcript(transcript, destination)
    elapsed = time.perf_counter() - started
    reporter.message(f"Saved {destination}")
    reporter.message(f"Finished in {format_clock(elapsed)}.")
    if speakers_used and note:
        reporter.message(note)
    return RunResult(
        transcript=transcript,
        output_path=destination,
        speakers_used=speakers_used and bool(speaker_rows),
        note=note,
    )


def _lines_for_transcript(segments, turns):
    """Segment lines, or one line per speaker run when word times exist."""
    has_words = any(getattr(segment, "words", None) for segment in segments)
    if turns and has_words:
        words: list[TimedWord] = []
        for segment in segments:
            if segment.words:
                words.extend(segment.words)
                continue
            text = " ".join((segment.text or "").split())
            if text:
                words.append(TimedWord(segment.start, segment.end, text))
        lines = group_words_into_lines(words, turns)
        return lines, speaker_labels(lines)
    lines = [
        TranscriptLine(start=segment.start, end=segment.end, text=segment.text)
        for segment in segments
    ]
    speaker_rows = assign_speakers(lines, turns) if turns else []
    return lines, speaker_rows


def _speaker_kept_words(exc: BaseException) -> str:
    if isinstance(exc, TranscriberError):
        reason = str(exc)
    else:
        reason = public_error(exc)
    return (
        "Speaker recognition did not finish, so this transcript has no speaker labels. "
        f"The words were saved anyway. {reason}"
    )
