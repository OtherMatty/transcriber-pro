"""Transcript text, speaker numbering, and rename. No model downloads."""

from __future__ import annotations

from pathlib import Path

import pytest

from transcriber_pro.errors import TranscriberError
from transcriber_pro.progress import ProgressReporter, format_clock
from transcriber_pro.transcript import (
    Speaker,
    TimedWord,
    Transcript,
    TranscriptLine,
    SpeakerTurn,
    assign_speakers,
    group_words_into_lines,
    parse_rename_spec,
    rename_mapping,
    rename_speaker,
    rename_transcript_file,
    rename_transcript_text,
    render_transcript,
    resolve_output_path,
    speaker_labels,
    write_transcript,
)


def _sample() -> Transcript:
    lines = [
        TranscriptLine(0.2, 1.0, "  Hello there.  "),
        TranscriptLine(1.2, 2.4, "Good to see you."),
        TranscriptLine(5.0, 6.0, "No one overlaps this."),
    ]
    turns = [
        # The second engine id speaks first. Speaker 1 must follow that, not the id.
        SpeakerTurn(1.0, 2.5, "SPEAKER_00"),
        SpeakerTurn(0.0, 1.1, "SPEAKER_01"),
    ]
    speakers = assign_speakers(lines, turns)
    return Transcript(
        source_name="meeting.m4a",
        mode_label="Quality",
        model="parakeet-tdt-0.6b-v3",
        language="en",
        duration_seconds=6.0,
        lines=lines,
        speakers=speakers,
    )


def test_speaker_numbers_follow_who_spoke_first():
    transcript = _sample()
    by_id = {speaker.engine_id: speaker.label for speaker in transcript.speakers}
    assert by_id["SPEAKER_01"] == "Speaker 1"
    assert by_id["SPEAKER_00"] == "Speaker 2"
    # The last line overlaps nobody. It still gets the nearest speaker.
    assert transcript.lines[2].speaker_engine_id == "SPEAKER_00"
    text = render_transcript(transcript)
    assert "[00:00:00] Speaker 1: Hello there." in text
    assert "[00:00:01] Speaker 2: Good to see you." in text
    assert "[00:00:05] Speaker 2: No one overlaps this." in text
    assert "SPEAKER_" not in text
    assert "meeting.m4a" in text
    assert "Quality (parakeet-tdt-0.6b-v3)" in text
    assert "C:\\Users" not in text


def test_rename_changes_the_label_and_keeps_the_engine_id():
    transcript = _sample()
    rename_speaker(transcript, "SPEAKER_01", "Alex\nRivera")
    assert transcript.speakers[0].engine_id == "SPEAKER_01"
    assert transcript.speakers[0].label == "Alex Rivera"
    text = render_transcript(transcript)
    assert "Alex Rivera: Hello there." in text
    assert "Speaker 1:" not in text
    with pytest.raises(TranscriberError):
        rename_speaker(transcript, "SPEAKER_01", "   ")
    with pytest.raises(TranscriberError):
        rename_speaker(transcript, "missing", "Pat")


def test_empty_audio_is_a_plain_sentence():
    text = render_transcript(
        Transcript(
            source_name="silence.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=1.0,
            lines=[TranscriptLine(0.0, 1.0, "   ")],
            speakers=[],
        )
    )
    assert "No speech was found in this file." in text
    assert "Speaker" not in text


def test_output_path_beside_the_file_or_in_a_folder(tmp_path):
    audio = tmp_path / "talk.m4a"
    assert resolve_output_path(audio, None) == tmp_path / "talk.txt"
    folder = tmp_path / "out"
    folder.mkdir()
    assert resolve_output_path(audio, folder) == folder / "talk.txt"
    assert resolve_output_path(audio, Path(str(folder) + "/")) == folder / "talk.txt"
    assert resolve_output_path(audio, tmp_path / "custom.txt") == tmp_path / "custom.txt"


def test_write_replaces_a_partial_file(tmp_path):
    transcript = Transcript(
        source_name="talk.wav",
        mode_label="Fast",
        model="small.en",
        language="en",
        duration_seconds=None,
        lines=[TranscriptLine(0.0, 1.0, "Hello.")],
        speakers=[Speaker("SPEAKER_00", "Speaker 1")],
    )
    transcript.lines[0].speaker_engine_id = "SPEAKER_00"
    destination = tmp_path / "nested" / "talk.txt"
    write_transcript(transcript, destination)
    assert destination.read_text(encoding="utf-8") == render_transcript(transcript)
    assert not destination.with_suffix(".txt.partial").exists()
    assert "\r" not in destination.read_text(encoding="utf-8")


def test_progress_percent_and_heartbeat():
    import io

    assert format_clock(3661) == "01:01:01"
    clock = {"now": 0.0}
    buffer = io.StringIO()
    reporter = ProgressReporter(stream=buffer, clock=lambda: clock["now"], heartbeat_seconds=15)
    reporter.fraction(0, 100, "Transcribing")
    reporter.fraction(10, 100, "Transcribing")
    reporter.fraction(10.4, 100, "Transcribing")
    clock["now"] = 20
    reporter.fraction(10.4, 100, "Transcribing")
    text = buffer.getvalue()
    assert text.count("Transcribing") == 3
    assert "(0%)" in text
    assert "(10%)" in text


def test_a_gap_gets_the_nearest_speaker():
    # 00:03:10 is 190 seconds. The word sits in a gap and takes the nearer turn.
    lines = [TranscriptLine(190.0, 190.4, "Yep.")]
    turns = [
        SpeakerTurn(0.0, 180.0, "SPEAKER_A"),
        SpeakerTurn(200.0, 220.0, "SPEAKER_B"),
    ]
    speakers = assign_speakers(lines, turns)
    assert lines[0].speaker_engine_id == "SPEAKER_B"
    assert speakers[0].label == "Speaker 1"
    text = render_transcript(
        Transcript(
            source_name="talk.m4a",
            mode_label="Quality",
            model="parakeet-tdt-0.6b-v3",
            language="en",
            duration_seconds=220.0,
            lines=lines,
            speakers=speakers,
        )
    )
    assert "[00:03:10] Speaker 1: Yep." in text
    assert "[00:03:10] Yep." not in text


def test_words_split_into_a_new_line_when_the_speaker_changes():
    words = [
        TimedWord(0.0, 0.4, "Hello"),
        TimedWord(0.5, 0.9, "there"),
        TimedWord(1.2, 1.5, "Yep."),
    ]
    turns = [
        SpeakerTurn(0.0, 1.05, "SPEAKER_A"),
        SpeakerTurn(1.1, 2.0, "SPEAKER_B"),
    ]
    lines = group_words_into_lines(words, turns)
    speakers = speaker_labels(lines)
    assert [(line.speaker_engine_id, line.text, line.start) for line in lines] == [
        ("SPEAKER_A", "Hello there", 0.0),
        ("SPEAKER_B", "Yep.", 1.2),
    ]
    text = render_transcript(
        Transcript(
            source_name="talk.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=2.0,
            lines=lines,
            speakers=speakers,
        )
    )
    assert "[00:00:00] Speaker 1: Hello there" in text
    assert "[00:00:01] Speaker 2: Yep." in text


def test_equal_overlap_keeps_the_earlier_turn():
    lines = [TranscriptLine(0.0, 2.0, "Both")]
    turns = [
        SpeakerTurn(0.0, 1.0, "FIRST"),
        SpeakerTurn(1.0, 2.0, "SECOND"),
    ]
    assign_speakers(lines, turns)
    assert lines[0].speaker_engine_id == "FIRST"


def _named(labels_and_lines: list[tuple[str, str, str]]) -> str:
    """labels_and_lines is (engine id, label, spoken text)."""
    lines = []
    speakers = []
    for index, (engine_id, label, spoken) in enumerate(labels_and_lines):
        lines.append(
            TranscriptLine(
                start=float(index),
                end=float(index) + 0.5,
                text=spoken,
                speaker_engine_id=engine_id,
            )
        )
        speakers.append(Speaker(engine_id, label))
    return render_transcript(
        Transcript(
            source_name="meeting.m4a",
            mode_label="Quality",
            model="parakeet-tdt-0.6b-v3",
            language="en",
            duration_seconds=6.0,
            lines=lines,
            speakers=speakers,
        )
    )


def test_rename_rewrites_labels_and_leaves_spoken_words():
    text = _named(
        [
            ("SPEAKER_01", "Speaker 1", "Hello there."),
            ("SPEAKER_00", "Speaker 2", "I heard Speaker 1."),
        ]
    )
    renamed = rename_transcript_text(
        text,
        rename_mapping(["Speaker 1=Alex Rivera", "Speaker 2=Jordan"]),
    )
    assert "Speakers: Alex Rivera, Jordan" in renamed
    assert "[00:00:00] Alex Rivera: Hello there." in renamed
    assert "[00:00:01] Jordan: I heard Speaker 1." in renamed
    assert "Speaker 2" not in renamed
    assert "Source: meeting.m4a" in renamed
    assert "Quality (parakeet-tdt-0.6b-v3)" in renamed
    # A second rename still parses, so the saved names can be changed again.
    again = rename_transcript_text(renamed, {"Alex Rivera": "Pat"})
    assert "[00:00:00] Pat: Hello there." in again
    assert "Speakers: Pat, Jordan" in again


def test_rename_does_not_change_speaker_10_when_speaker_1_changes():
    text = _named(
        [
            ("A", "Speaker 1", "First."),
            ("B", "Speaker 10", "Tenth."),
        ]
    )
    renamed = rename_transcript_text(text, {"Speaker 1": "Alex"})
    assert "[00:00:00] Alex: First." in renamed
    assert "[00:00:01] Speaker 10: Tenth." in renamed
    assert "Speakers: Alex, Speaker 10" in renamed


def test_rename_can_swap_two_labels_in_one_pass():
    text = _named(
        [
            ("A", "Speaker 1", "Hello."),
            ("B", "Speaker 2", "Yep."),
        ]
    )
    renamed = rename_transcript_text(
        text,
        {"Speaker 1": "Speaker 2", "Speaker 2": "Speaker 1"},
    )
    assert "Speakers: Speaker 2, Speaker 1" in renamed
    assert "[00:00:00] Speaker 2: Hello." in renamed
    assert "[00:00:01] Speaker 1: Yep." in renamed


def test_rename_rejects_a_missing_label_a_clash_and_a_bad_name():
    text = _named([("A", "Speaker 1", "Hello.")])
    with pytest.raises(TranscriberError, match="No speaker labeled Speaker 2"):
        rename_transcript_text(text, {"Speaker 2": "Alex"})
    two = _named(
        [
            ("A", "Speaker 1", "Hello."),
            ("B", "Speaker 2", "Yep."),
        ]
    )
    with pytest.raises(TranscriberError, match="two speakers"):
        rename_transcript_text(two, {"Speaker 1": "Alex", "Speaker 2": "Alex"})
    with pytest.raises(TranscriberError, match="comma or a colon"):
        parse_rename_spec("Speaker 1=Alex, Rivera")
    with pytest.raises(TranscriberError, match="comma or a colon"):
        parse_rename_spec("Speaker 1=Alex: Rivera")
    with pytest.raises(TranscriberError, match="empty"):
        parse_rename_spec("Speaker 1=   ")
    with pytest.raises(TranscriberError, match="equals"):
        parse_rename_spec("Speaker 1 Alex")
    with pytest.raises(TranscriberError, match="two names"):
        rename_mapping(["Speaker 1=Alex", "Speaker 1=Jordan"])
    plain = render_transcript(
        Transcript(
            source_name="silence.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=1.0,
            lines=[TranscriptLine(0.0, 1.0, "Hello.")],
            speakers=[],
        )
    )
    with pytest.raises(TranscriberError, match="no speaker labels"):
        rename_transcript_text(plain, {"Speaker 1": "Alex"})


def test_rename_file_updates_in_place_and_can_write_a_copy(tmp_path):
    text = _named(
        [
            ("A", "Speaker 1", "Hello."),
            ("B", "Speaker 2", "Yep."),
        ]
    ).replace("\n", "\r\n")
    source = tmp_path / "meeting.txt"
    source.write_bytes(text.encode("utf-8"))
    saved = rename_transcript_file(source, {"Speaker 1": "Alex"})
    assert saved == source
    written = source.read_text(encoding="utf-8")
    assert "\r" not in written
    assert "[00:00:00] Alex: Hello." in written
    assert "[00:00:01] Speaker 2: Yep." in written
    assert not source.with_suffix(".txt.partial").exists()
    folder = tmp_path / "copies"
    folder.mkdir()
    copy = rename_transcript_file(source, {"Speaker 2": "Jordan"}, folder)
    assert copy == folder / "meeting.txt"
    assert "Alex: Hello." in copy.read_text(encoding="utf-8")
    assert "Jordan: Yep." in copy.read_text(encoding="utf-8")
    assert "Speaker 2: Yep." in source.read_text(encoding="utf-8")
    with pytest.raises(TranscriberError, match="Could not find the file"):
        rename_transcript_file(tmp_path / "missing.txt", {"Speaker 1": "Alex"})
