"""Known terms: the user file, the commands, and the correction pass.

No model downloads and no real recordings. ACMEX, Max, and QRSTG are made up.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from transcriber_pro.cli import main
from transcriber_pro.engines.base import DiarizationResult, SpeechResult, SpeechSegment
from transcriber_pro.engines.faster_whisper_engine import transcription_hints
from transcriber_pro.errors import TranscriberError
from transcriber_pro.paths import terms_path
from transcriber_pro.pipeline import transcribe_file
from transcriber_pro.progress import ProgressReporter
from transcriber_pro.terms import (
    HOTWORD_CHAR_BUDGET,
    HOTWORD_TERM_CAP,
    STARTER_TEXT,
    KnownTerms,
    add_correction,
    add_plain,
    apply_corrections,
    ensure_terms_file,
    load_terms_if_present,
    remove_term,
    resolve_terms_path,
)
from transcriber_pro.transcript import (
    Speaker,
    SpeakerTurn,
    TimedWord,
    Transcript,
    TranscriptLine,
    group_words_into_lines,
    render_transcript,
)

TOKEN = "hf_unit_test_not_a_real_token_123456"


def _active_lines(path: Path) -> list[str]:
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped and not stripped.startswith("#"):
            lines.append(stripped)
    return lines


def test_bias_uses_hotwords_on_every_window_not_the_first_only():
    hints = transcription_hints("ACMEX, QRSTG")
    assert hints == {"hotwords": "ACMEX, QRSTG"}
    assert "initial_prompt" not in hints
    assert transcription_hints(None) == {}
    assert transcription_hints("   ") == {}


def test_windows_terms_file_is_in_appdata_not_the_install_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("TRANSCRIBER_PRO_TERMS", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    path = terms_path("nt")
    assert path == tmp_path / "Roaming" / "TranscriberPro" / "terms.txt"
    assert "TranscriberPro" in path.parts
    assert "terms.txt" == path.name
    assert "site-packages" not in path.parts
    repo = Path(__file__).resolve().parents[1]
    assert repo not in path.parents


def test_posix_terms_file_follows_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("TRANSCRIBER_PRO_TERMS", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    home = tmp_path / "home"
    assert terms_path("posix", home=home) == home / ".config" / "transcriber-pro" / "terms.txt"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert terms_path("posix", home=home) == tmp_path / "xdg" / "transcriber-pro" / "terms.txt"


def test_explicit_file_wins_over_the_env_var(tmp_path):
    env_file = Path(os.environ["TRANSCRIBER_PRO_TERMS"])
    other = tmp_path / "trial-terms.txt"
    assert resolve_terms_path(other) == other
    assert resolve_terms_path(None) == env_file
    assert resolve_terms_path("  ") == env_file


def test_no_default_terms_file_is_shipped_in_the_repo():
    root = Path(__file__).resolve().parents[1]
    assert not (root / "terms.txt").exists()
    assert not (root / "transcriber_pro" / "terms.txt").exists()
    assert list(root.joinpath("transcriber_pro").rglob("terms.txt")) == []


def test_starter_is_created_once_and_its_examples_are_comments(tmp_path):
    path = tmp_path / "nested" / "terms.txt"
    assert ensure_terms_file(path) is True
    first = path.read_bytes()
    assert first.decode("utf-8") == STARTER_TEXT
    assert ensure_terms_file(path) is False
    assert path.read_bytes() == first
    known = load_terms_if_present(path)
    assert known == KnownTerms()
    assert known.hotwords_prompt() is None
    text = first.decode("utf-8")
    assert "\nACMEX\n" not in text
    assert "# ACMEX" in text
    assert "format: 1" in text


def test_an_existing_file_is_not_replaced_with_the_starter(tmp_path):
    path = tmp_path / "terms.txt"
    original = b"# mine\r\nMax -> ACMEX\r\n"
    path.write_bytes(original)
    assert ensure_terms_file(path) is False
    assert path.read_bytes() == original
    known = load_terms_if_present(path)
    assert known.corrections == (("Max", "ACMEX"),)
    assert known.hotwords == ("ACMEX",)


def test_comments_blank_lines_and_crlf_survive_an_edit(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_bytes(b"# keep me\r\n\r\nacmex\r\n")
    message = add_plain(path, "QRSTG")
    data = path.read_bytes()
    assert b"# keep me\r\n" in data
    assert b"\r\n" in data
    assert b"QRSTG" in data
    assert b"format: 1" in data
    assert "Added QRSTG." in message
    known = load_terms_if_present(path)
    assert known.plain == ("acmex", "QRSTG")


def test_later_line_wins_and_a_mishearing_is_not_a_hint(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_text(
        "# notes\n\nformat: 1\nacmex\nMax -> ACMEX\nMax -> QRSTG\n",
        encoding="utf-8",
    )
    known = load_terms_if_present(path)
    assert known.plain == ("acmex",)
    assert known.corrections == (("Max", "QRSTG"),)
    # The replaced "Max -> ACMEX" line must not leave ACMEX as a hint.
    assert known.hotwords == ("acmex", "QRSTG")
    assert "Max" not in known.hotwords
    assert "ACMEX" not in known.hotwords
    assert known.hotwords_prompt() == "acmex, QRSTG"
    both = tmp_path / "both.txt"
    both.write_text("format: 1\nMax\nMax -> ACMEX\n", encoding="utf-8")
    listed = load_terms_if_present(both)
    assert listed.plain == ("Max",)
    assert listed.hotwords == ("ACMEX",)
    assert "Max" not in listed.hotwords
    replaced = tmp_path / "replaced.txt"
    replaced.write_text("format: 1\nMax -> ACMEX\nMax -> QRSTG\n", encoding="utf-8")
    only_winner = load_terms_if_present(replaced)
    assert only_winner.corrections == (("Max", "QRSTG"),)
    assert only_winner.hotwords == ("QRSTG",)


def test_utf16_notepad_save_is_read(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_bytes("format: 1\r\nQRSTG\r\n".encode("utf-16"))
    known = load_terms_if_present(path)
    assert known.plain == ("QRSTG",)
    message = add_plain(path, "ACMEX")
    assert "Added ACMEX." in message
    text = path.read_text(encoding="utf-8")
    assert "QRSTG" in text
    assert "ACMEX" in text


def test_unknown_format_is_refused_and_the_bytes_stay(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_bytes(b"# mine\r\nformat: 2\r\nACMEX\r\n")
    before = path.read_bytes()
    with pytest.raises(TranscriberError) as caught:
        add_plain(path, "QRSTG")
    assert path.read_bytes() == before
    message = str(caught.value)
    assert "format 2" in message
    assert "not changed" in message


def test_a_broken_correction_line_does_not_rewrite_the_file(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_bytes(b"format: 1\nMax ->\n")
    before = path.read_bytes()
    with pytest.raises(TranscriberError) as caught:
        load_terms_if_present(path)
    assert path.read_bytes() == before
    assert "not changed" in str(caught.value)
    assert "line 2" in str(caught.value)


def test_adding_the_same_word_does_not_rewrite_the_file(tmp_path):
    path = tmp_path / "terms.txt"
    add_plain(path, "ACMEX")
    before = path.read_bytes()
    message = add_plain(path, "ACMEX")
    assert path.read_bytes() == before
    assert "already" in message
    assert add_correction(path, "Max", "ACMEX")
    before = path.read_bytes()
    again = add_correction(path, "Max", "ACMEX")
    assert path.read_bytes() == before
    assert "Already changing" in again


def test_a_correction_removes_the_mishearing_from_the_listen_list(tmp_path):
    path = tmp_path / "terms.txt"
    add_plain(path, "Max")
    message = add_correction(path, "Max", "ACMEX")
    text = path.read_text(encoding="utf-8")
    assert "taken off the listen-for list" in message
    assert "\nMax\n" not in text
    assert "Max -> ACMEX" in text
    known = load_terms_if_present(path)
    assert known.hotwords == ("ACMEX",)
    assert "Max" not in known.hotwords


def test_remove_matches_a_phrase_and_explains_a_target(tmp_path):
    path = tmp_path / "terms.txt"
    add_plain(path, "ACMEX")
    add_correction(path, "cue are ess tee gee", "QRSTG")
    message = remove_term(path, "cue are ess tee gee")
    assert "Removed the correction" in message
    assert "cue are ess tee gee -> QRSTG" not in _active_lines(path)
    assert "ACMEX" in _active_lines(path)
    with pytest.raises(TranscriberError) as caught:
        remove_term(path, "QRSTG")
    assert "not in the known terms list" in str(caught.value)

    add_correction(path, "Max", "ACMEX")
    remove_term(path, "ACMEX")
    kept = _active_lines(path)
    assert "Max -> ACMEX" in kept
    assert "ACMEX" not in kept
    with pytest.raises(TranscriberError) as caught:
        remove_term(path, "ACMEX")
    assert "misheard word" in str(caught.value)
    assert "Max" in str(caught.value)
    assert "Max -> ACMEX" in _active_lines(path)


def test_corrections_are_whole_words_and_keep_the_requested_spelling():
    line = TranscriptLine(
        0.0,
        1.0,
        "max, MAX and Max sat. Maximum, climax, and Maxine stayed. Max's note (Max).",
    )
    changes = apply_corrections([line], [("Max", "ACMEX"), ("PS", "QRSTG")])
    assert line.text == (
        "ACMEX, ACMEX and ACMEX sat. Maximum, climax, and Maxine stayed. "
        "ACMEX's note (ACMEX)."
    )
    assert changes == [("Max", "ACMEX", 5)]
    untouched = TranscriptLine(0.0, 1.0, "PS2 and APS and PS,")
    apply_corrections([untouched], [("PS", "QRSTG")])
    assert untouched.text == "PS2 and APS and QRSTG,"


def test_a_phrase_does_not_eat_a_longer_ordinary_word():
    line = TranscriptLine(
        0.0,
        2.0,
        "the Team met the Teams and the Teamster and The team today.",
    )
    changes = apply_corrections([line], [("the Team", "QRSTG"), ("Team", "ACMEX")])
    assert line.text == "QRSTG met the Teams and the Teamster and QRSTG today."
    assert changes[0] == ("the Team", "QRSTG", 2)
    assert all(heard != "Team" or count == 0 for heard, _written, count in changes)


def test_a_longer_phrase_wins_and_a_replacement_is_not_corrected_again():
    line = TranscriptLine(0.0, 1.0, "Max Power called Max. See A.B and AXB.")
    changes = apply_corrections(
        [line],
        [("Max", "ACMEX"), ("Max Power", "QRSTG"), ("A.B", "ACMEX")],
    )
    assert line.text == "QRSTG called ACMEX. See ACMEX and AXB."
    heard = {item[0]: item[2] for item in changes}
    assert heard["Max Power"] == 1
    assert heard["Max"] == 1
    assert heard["A.B"] == 1

    again = TranscriptLine(0.0, 1.0, "Max")
    apply_corrections([again], [("Max", "see Max")])
    assert again.text == "see Max"


def test_word_timestamps_join_before_the_phrase_is_corrected():
    words = [
        TimedWord(0.0, 0.2, " cue"),
        TimedWord(0.2, 0.4, " are"),
        TimedWord(0.4, 0.6, " ess"),
        TimedWord(0.6, 0.8, " tee"),
        TimedWord(0.8, 1.0, " gee"),
        TimedWord(1.0, 1.2, " today"),
    ]
    lines = group_words_into_lines(words, [SpeakerTurn(0.0, 2.0, "S")])
    changes = apply_corrections(lines, [("cue are ess tee gee", "QRSTG")])
    assert lines[0].text == "QRSTG today"
    assert changes == [("cue are ess tee gee", "QRSTG", 1)]


def test_corrections_do_not_change_the_header_or_the_speaker_label():
    spoken = TranscriptLine(0.0, 1.0, "Hello there.", speaker_engine_id="S")
    changes = apply_corrections(
        [spoken],
        [("Max", "ACMEX"), ("Speaker", "No"), ("Source", "No"), ("Transcriber", "No")],
    )
    assert changes == []
    text = render_transcript(
        Transcript(
            source_name="Max.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=1.0,
            lines=[spoken],
            speakers=[Speaker("S", "Max")],
            term_changes=changes,
        )
    )
    assert "Source: Max.wav" in text
    assert "Speakers: Max" in text
    assert "[00:00:00] Max: Hello there." in text
    assert "Transcriber Pro" in text
    assert "Known terms" not in text

    fixed = TranscriptLine(0.0, 1.0, "Max spoke.", speaker_engine_id="S")
    term_changes = apply_corrections([fixed], [("Max", "ACMEX")])
    rendered = render_transcript(
        Transcript(
            source_name="Max.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=1.0,
            lines=[fixed],
            speakers=[Speaker("S", "Speaker 1")],
            term_changes=term_changes,
        )
    )
    assert "[00:00:00] Speaker 1: ACMEX spoke." in rendered
    assert 'Changed "Max" to "ACMEX".' in rendered
    assert "Source: Max.wav" in rendered


def test_hint_list_stops_on_a_word_boundary():
    terms = tuple(f"QRSTG{index:02d}" for index in range(1, HOTWORD_TERM_CAP + 2))
    known = KnownTerms(plain=terms, corrections=(), hotwords=terms)
    bias = known.bias_terms()
    prompt = known.hotwords_prompt()
    assert prompt is not None
    assert len(bias) < len(terms)
    assert len(bias) <= HOTWORD_TERM_CAP
    assert len(prompt) <= HOTWORD_CHAR_BUDGET
    assert prompt.split(", ") == list(bias)
    assert terms[len(bias)] not in bias
    # A correction past the hint list still replaces its mishearing.
    heard = TranscriptLine(0.0, 1.0, "Xymax called.")
    past = terms[-1]
    changes = apply_corrections([heard], [("Xymax", past)])
    assert heard.text == f"{past} called."
    assert changes == [("Xymax", past, 1)]
    assert past not in bias


def test_transcribe_biases_hotwords_and_marks_whole_word_fixes(tmp_path):
    terms = tmp_path / "terms.txt"
    terms.write_text(
        "# notes\n\nformat: 1\nQRSTG\nMax -> ACMEX\nthe Team -> QRSTG\n",
        encoding="utf-8",
    )
    Path(os.environ["TRANSCRIBER_PRO_CONFIG"]).write_text(
        f"hf_token={TOKEN}\n",
        encoding="utf-8",
    )
    audio = tmp_path / "Max.wav"
    audio.write_bytes(b"not-a-real-wav")

    class Speech:
        def __init__(self) -> None:
            self.hotwords = None
            self.calls = 0

        def transcribe(self, audio_path, *, language, on_progress=None, hotwords=None, vad_filter=True):
            self.calls += 1
            self.hotwords = hotwords
            return SpeechResult(
                segments=[
                    SpeechSegment(
                        0.0,
                        3.0,
                        "NOT-USED",
                        words=[
                            TimedWord(0.0, 0.3, " Max"),
                            TimedWord(0.3, 0.6, " called"),
                            TimedWord(0.6, 0.8, " the"),
                            TimedWord(0.8, 1.1, " Teams"),
                            TimedWord(1.1, 1.3, " and"),
                            TimedWord(1.3, 1.6, " climax"),
                            TimedWord(1.6, 1.8, " and"),
                            TimedWord(1.8, 2.0, " the"),
                            TimedWord(2.0, 2.3, " Team"),
                            TimedWord(2.3, 2.6, " about"),
                            TimedWord(2.6, 3.0, " Maximum."),
                        ],
                    )
                ],
                duration_seconds=3.0,
                language=language,
            )

        def close(self) -> None:
            return None

    class Speakers:
        def diarize(self, audio_path, *, on_progress=None):
            return DiarizationResult(
                turns=[SpeakerTurn(0.0, 3.0, "SPEAKER_00")],
                embeddings_available=False,
            )

        def close(self) -> None:
            return None

    speech = Speech()
    buffer = __import__("io").StringIO()
    result = transcribe_file(
        audio,
        mode="fast",
        speakers=True,
        speech_engine=speech,
        speaker_engine=Speakers(),
        terms_file=terms,
        progress=ProgressReporter(stream=buffer),
    )
    text = result.output_path.read_text(encoding="utf-8")
    assert (
        "[00:00:00] Speaker 1: ACMEX called the Teams and climax and QRSTG about Maximum."
        in text
    )
    assert "NOT-USED" not in text
    assert "Source: Max.wav" in text
    assert 'Changed "Max" to "ACMEX".' in text
    assert 'Changed "the Team" to "QRSTG".' in text
    assert speech.hotwords == "QRSTG, ACMEX"
    assert "Max" not in speech.hotwords.split(", ")
    assert "the Team" not in (speech.hotwords or "")
    assert "Known terms: listening for 2 words. 2 corrections will be applied after." in buffer.getvalue()
    assert TOKEN not in text
    # The footer is not a speaker line, so a later rename still works.
    code = main(
        ["rename", str(result.output_path), "--name", "Speaker 1=QRSTG"]
    )
    assert code == 0
    renamed = result.output_path.read_text(encoding="utf-8")
    assert "[00:00:00] QRSTG: ACMEX called the Teams" in renamed
    assert 'Changed "Max" to "ACMEX".' in renamed
    assert "Speakers: QRSTG" in renamed


def test_a_fresh_template_does_not_change_ordinary_or_example_words(tmp_path):
    path = tmp_path / "terms.txt"
    ensure_terms_file(path)
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"not-a-real-wav")

    class Speech:
        def __init__(self) -> None:
            self.hotwords = "unset"

        def transcribe(self, audio_path, *, language, on_progress=None, hotwords=None, vad_filter=True):
            self.hotwords = hotwords
            return SpeechResult(
                segments=[SpeechSegment(0.0, 1.0, "Max went to the maximum.")],
                duration_seconds=1.0,
                language=language,
            )

        def close(self) -> None:
            return None

    speech = Speech()
    result = transcribe_file(
        audio,
        mode="fast",
        speakers=False,
        speech_engine=speech,
        terms_file=path,
        progress=ProgressReporter(stream=__import__("io").StringIO()),
    )
    text = result.output_path.read_text(encoding="utf-8")
    assert "Max went to the maximum." in text
    assert "Known terms" not in text
    assert "ACMEX" not in text
    assert speech.hotwords is None


def test_a_bad_format_stops_before_transcription_and_keeps_the_file(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_bytes(b"format: 2\nACMEX\n")
    before = path.read_bytes()
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"x")

    class Speech:
        def __init__(self) -> None:
            self.calls = 0

        def transcribe(self, audio_path, *, language, on_progress=None, hotwords=None, vad_filter=True):
            self.calls += 1
            raise AssertionError("transcription should not start")

        def close(self) -> None:
            return None

    speech = Speech()
    with pytest.raises(TranscriberError) as caught:
        transcribe_file(
            audio,
            mode="fast",
            speakers=False,
            speech_engine=speech,
            terms_file=path,
            progress=ProgressReporter(stream=__import__("io").StringIO()),
        )
    assert "format 2" in str(caught.value)
    assert "not changed" in str(caught.value)
    assert path.read_bytes() == before
    assert speech.calls == 0
    assert not (tmp_path / "clip.txt").exists()


def test_terms_commands_round_trip(capsys):
    path = Path(os.environ["TRANSCRIBER_PRO_TERMS"])
    assert main(["terms", "path"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == str(path)
    assert "Created a new terms file" in out
    assert "will not change this file" in out
    first = path.read_bytes()
    assert main(["terms", "path"]) == 0
    second = capsys.readouterr().out
    assert "Created" not in second
    assert path.read_bytes() == first

    assert main(["terms", "list"]) == 0
    listed = capsys.readouterr().out
    assert "No terms yet." in listed
    assert "transcriber-pro terms add ACMEX" in listed
    assert "transcriber-pro terms add Max ACMEX" in listed

    assert main(["terms", "add", "ACMEX"]) == 0
    assert main(["terms", "add", "ACMEX"]) == 0
    added = capsys.readouterr().out
    assert "already" in added
    bare = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() == "ACMEX"
    ]
    assert bare == ["ACMEX"]
    assert "# Transcriber Pro known terms" in path.read_text(encoding="utf-8")

    assert main(["terms", "add", "Max", "ACMEX"]) == 0
    assert main(["terms", "add", "cue are ess tee gee", "QRSTG"]) == 0
    capsys.readouterr()
    assert main(["terms", "list"]) == 0
    shown = capsys.readouterr().out
    assert "Max -> ACMEX" in shown
    assert "cue are ess tee gee -> QRSTG" in shown
    speech_line = next(line for line in shown.splitlines() if line.startswith("Speech engine"))
    assert "Max" not in speech_line
    assert "ACMEX" in speech_line
    assert "QRSTG" in speech_line

    before = path.read_bytes()
    assert main(["terms", "add", "cue", "are", "ess"]) == 2
    assert "quotes" in capsys.readouterr().err
    assert path.read_bytes() == before

    assert main(["terms", "remove", "Max"]) == 0
    assert "Max -> ACMEX" not in _active_lines(path)
    assert main(["terms", "remove", "cue", "are", "ess", "tee", "gee"]) == 0
    assert "cue are ess tee gee -> QRSTG" not in _active_lines(path)
    assert "ACMEX" in _active_lines(path)


def test_terms_file_flag_does_not_touch_the_user_file(tmp_path, capsys):
    env_path = Path(os.environ["TRANSCRIBER_PRO_TERMS"])
    custom = tmp_path / "trial-terms.txt"
    assert main(["terms", "add", "QRSTG", "--terms-file", str(custom)]) == 0
    assert not env_path.exists()
    assert "QRSTG" in custom.read_text(encoding="utf-8")
    assert main(["terms", "remove", "nope", "--terms-file", str(custom)]) == 2
    assert "not in the known terms list" in capsys.readouterr().err
    assert "QRSTG" in custom.read_text(encoding="utf-8")


def test_transcribe_forwards_the_terms_file(monkeypatch, tmp_path):
    seen: dict = {}

    def fake(path, **kwargs):
        seen.update(kwargs)

    monkeypatch.setattr("transcriber_pro.cli.transcribe_file", fake)
    audio = tmp_path / "talk.wav"
    custom = tmp_path / "trial.txt"
    assert main(["transcribe", str(audio)]) == 0
    assert seen["terms_file"] is None
    assert main(["transcribe", str(audio), "--terms-file", str(custom)]) == 0
    assert seen["terms_file"] == str(custom)


def test_rename_help_still_fits_beside_terms():
    with pytest.raises(SystemExit) as caught:
        main(["terms", "--help"])
    assert caught.value.code == 0
    with pytest.raises(SystemExit) as caught:
        main(["terms", "add", "--help"])
    assert caught.value.code == 0


def test_same_word_correction_is_rejected(tmp_path):
    path = tmp_path / "terms.txt"
    with pytest.raises(TranscriberError) as caught:
        add_correction(path, "Max", "Max")
    assert "same word" in str(caught.value)
    assert not path.exists()
    add_correction(path, "max", "Max")
    known = load_terms_if_present(path)
    assert known.corrections == (("max", "Max"),)


def test_case_only_fix_counts_each_whole_word():
    line = TranscriptLine(0.0, 1.0, "max and Max and MAX.")
    changes = apply_corrections([line], [("max", "Max")])
    assert line.text == "Max and Max and Max."
    assert changes == [("max", "Max", 3)]
