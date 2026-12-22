"""Pipeline and command line, with stand-in engines. No model downloads."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from transcriber_pro.cli import main
from transcriber_pro.engines.base import DiarizationResult, SpeechResult, SpeechSegment
from transcriber_pro.engines.registry import SPEAKER_ENGINES, SPEECH_ENGINES, load_engine_class
from transcriber_pro.errors import TranscriberError
from transcriber_pro.pipeline import decide_speakers, transcribe_file
from transcriber_pro.progress import ProgressReporter
from transcriber_pro.transcript import SpeakerTurn


TOKEN = "hf_unit_test_not_a_real_token_123456"


class Speech:
    name = "fake-speech"

    def __init__(self, state):
        self.state = state

    def transcribe(self, audio_path, *, language, on_progress=None, hotwords=None, vad_filter=True):
        self.state["language"] = language
        self.state["vad_filter"] = vad_filter
        return SpeechResult(
            segments=[
                SpeechSegment(0.0, 1.5, "Hello from the test."),
                SpeechSegment(1.5, 3.0, "Second line."),
            ],
            duration_seconds=3.0,
            language=language,
        )

    def close(self):
        self.state["speech_closed"] = True


class Speakers:
    name = "fake-speakers"

    def __init__(self, state, turns=None, error=None):
        self.state = state
        self.turns = turns
        self.error = error
        self.called = False

    def diarize(self, audio_path, *, on_progress=None):
        self.called = True
        assert self.state.get("speech_closed"), "speech model must be released first"
        if self.error:
            raise self.error
        return DiarizationResult(turns=self.turns or [], embeddings_available=False)

    def close(self):
        self.state["speakers_closed"] = True


def _audio(tmp_path: Path) -> Path:
    path = tmp_path / "clip.wav"
    path.write_bytes(b"not-a-real-wav")
    return path


def _token_file():
    Path(__import__("os").environ["TRANSCRIBER_PRO_CONFIG"]).write_text(
        f"hf_token={TOKEN}\n",
        encoding="utf-8",
    )


def test_importing_the_app_does_not_load_the_engines():
    import sys

    import transcriber_pro.cli  # noqa: F401

    assert "faster_whisper" not in sys.modules
    assert "torch" not in sys.modules
    assert "pyannote" not in sys.modules
    assert "pyannote.audio" not in sys.modules


def test_registry_keeps_later_plugins_unregistered():
    assert "faster-whisper" in SPEECH_ENGINES
    assert "pyannote" in SPEAKER_ENGINES
    assert "senko" not in SPEAKER_ENGINES
    assert "parakeet" not in SPEECH_ENGINES
    with pytest.raises(TranscriberError) as caught:
        load_engine_class(SPEAKER_ENGINES, "senko", "speaker")
    assert "later plug-in" in str(caught.value)


def test_no_token_skips_speakers_and_explains(tmp_path):
    state: dict = {}
    speakers = Speakers(state)
    buffer = io.StringIO()
    result = transcribe_file(
        _audio(tmp_path),
        mode="fast",
        speech_engine=Speech(state),
        speaker_engine=speakers,
        progress=ProgressReporter(stream=buffer),
    )
    assert speakers.called is False
    assert result.speakers_used is False
    text = result.output_path.read_text(encoding="utf-8")
    assert "Hello from the test." in text
    assert "Mode: Fast (small.en)" in text
    assert "Speaker 1" not in text
    assert "Hugging Face token" in (result.note or "")
    assert "Hugging Face token" in buffer.getvalue()


def test_speakers_are_numbered_and_the_token_is_not_written(tmp_path):
    _token_file()
    state: dict = {}
    speakers = Speakers(
        state,
        turns=[
            SpeakerTurn(0.0, 1.4, "SPEAKER_01"),
            SpeakerTurn(1.4, 3.0, "SPEAKER_00"),
        ],
    )
    buffer = io.StringIO()
    result = transcribe_file(
        _audio(tmp_path),
        mode="quality",
        speech_engine=Speech(state),
        speaker_engine=speakers,
        progress=ProgressReporter(stream=buffer),
    )
    assert state["speech_closed"] is True
    assert speakers.called is True
    text = result.output_path.read_text(encoding="utf-8")
    assert "[00:00:00] Speaker 1: Hello from the test." in text
    assert "[00:00:01] Speaker 2: Second line." in text
    assert "SPEAKER_" not in text
    assert TOKEN not in text
    assert TOKEN not in buffer.getvalue()
    assert result.transcript.speakers[0].engine_id == "SPEAKER_01"
    assert "Quality (distil-large-v3.5)" in text
    assert "Source: clip.wav" in text


def test_speaker_failure_still_saves_the_words(tmp_path):
    _token_file()
    state: dict = {}
    speakers = Speakers(state, error=RuntimeError(f"gated {TOKEN}"))
    result = transcribe_file(
        _audio(tmp_path),
        mode="fast",
        speakers=True,
        speech_engine=Speech(state),
        speaker_engine=speakers,
        progress=ProgressReporter(stream=io.StringIO()),
    )
    text = result.output_path.read_text(encoding="utf-8")
    assert "Hello from the test." in text
    assert "Speaker 1" not in text
    assert result.speakers_used is False
    assert TOKEN not in (result.note or "")
    assert "hf_[hidden]" in (result.note or "")
    assert "saved anyway" in (result.note or "")


def test_requesting_speakers_without_a_token_does_not_start(tmp_path):
    with pytest.raises(TranscriberError):
        transcribe_file(
            _audio(tmp_path),
            mode="fast",
            speakers=True,
            speech_engine=Speech({}),
            progress=ProgressReporter(stream=io.StringIO()),
        )


def test_missing_file_is_a_user_error(tmp_path, capsys):
    code = main(["transcribe", str(tmp_path / "missing.wav"), "--mode", "fast"])
    assert code == 2
    assert "Could not find the file" in capsys.readouterr().err


def test_language_flag_is_gone_and_help_is_english_only(tmp_path, capsys):
    audio = str(tmp_path / "talk.wav")
    with pytest.raises(SystemExit) as caught:
        main(["transcribe", audio, "--language", "en"])
    assert caught.value.code == 2
    err = capsys.readouterr().err
    assert "--language" in err
    with pytest.raises(SystemExit) as help_exit:
        main(["transcribe", "--help"])
    assert help_exit.value.code == 0
    help_text = capsys.readouterr().out
    assert "--language" not in help_text
    assert "--no-vad" in help_text
    assert "distil-large-v3.5" in help_text
    assert "large-v3-turbo" not in help_text


def test_default_run_keeps_the_silence_filter_on(tmp_path):
    state: dict = {}
    buffer = io.StringIO()
    transcribe_file(
        _audio(tmp_path),
        mode="fast",
        speakers=False,
        speech_engine=Speech(state),
        progress=ProgressReporter(stream=buffer),
    )
    assert state["language"] == "en"
    assert state["vad_filter"] is True
    assert "--no-vad" not in buffer.getvalue()
    assert "Language: English." in buffer.getvalue()


def test_no_vad_turns_the_silence_filter_off_and_says_so(tmp_path):
    state: dict = {}
    buffer = io.StringIO()
    transcribe_file(
        _audio(tmp_path),
        mode="quality",
        speakers=False,
        vad_filter=False,
        speech_engine=Speech(state),
        progress=ProgressReporter(stream=buffer),
    )
    assert state["language"] == "en"
    assert state["vad_filter"] is False
    text = buffer.getvalue()
    assert "Silence filter is off (--no-vad)." in text
    assert "Quality (distil-large-v3.5)" in text


def test_cli_defaults_to_quality_and_can_switch_to_fast(monkeypatch, tmp_path):
    seen = {}

    def fake(path, **kwargs):
        seen["path"] = path
        seen.update(kwargs)

    monkeypatch.setattr("transcriber_pro.cli.transcribe_file", fake)
    audio = tmp_path / "talk.wav"
    assert main(["transcribe", str(audio)]) == 0
    assert seen["mode"] == "quality"
    assert seen["speakers"] is None
    assert seen["offline"] is False
    assert seen["vad_filter"] is True
    assert "language" not in seen
    assert main(["transcribe", str(audio), "--mode", "fast", "--no-speakers", "--offline"]) == 0
    assert seen["mode"] == "fast"
    assert seen["speakers"] is False
    assert seen["offline"] is True
    assert seen["vad_filter"] is True
    assert main(["transcribe", str(audio), "--no-vad"]) == 0
    assert seen["vad_filter"] is False


def test_verbose_after_the_command_is_accepted(monkeypatch, tmp_path):
    monkeypatch.setattr("transcriber_pro.cli.transcribe_file", lambda *args, **kwargs: None)
    audio = str(tmp_path / "talk.wav")
    assert main(["transcribe", audio, "--verbose"]) == 0
    assert main(["--verbose", "transcribe", audio]) == 0
    with pytest.raises(SystemExit) as caught:
        main(["transcribe", "--help"])
    assert caught.value.code == 0


def test_capability_command_prints_verdicts(capsys):
    code = main(["capability"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Quality (distil-large-v3.5)" in out
    assert "Fast (small.en)" in out
    assert "OK" in out or "slow" in out or "won't fit" in out


def test_decide_speakers():
    assert decide_speakers(False, TOKEN)[0] is False
    assert decide_speakers(None, None)[0] is False
    assert "docs/SETUP-WINDOWS.md" in (decide_speakers(None, None)[1] or "")
    assert decide_speakers(None, TOKEN) == (True, None)
    with pytest.raises(TranscriberError):
        decide_speakers(True, None)


def test_output_folder_flag(tmp_path):
    state: dict = {}
    folder = tmp_path / "chosen"
    folder.mkdir()
    result = transcribe_file(
        _audio(tmp_path),
        mode="fast",
        output=folder,
        speakers=False,
        speech_engine=Speech(state),
        progress=ProgressReporter(stream=io.StringIO()),
    )
    assert result.output_path == folder / "clip.txt"
    assert result.output_path.is_file()


def test_rename_command_rewrites_the_saved_transcript(tmp_path, capsys):
    from transcriber_pro.transcript import Speaker, Transcript, TranscriptLine, write_transcript

    destination = tmp_path / "clip.txt"
    write_transcript(
        Transcript(
            source_name="clip.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=2.0,
            lines=[
                TranscriptLine(0.0, 1.0, "Hello from the test.", speaker_engine_id="A"),
                TranscriptLine(1.0, 2.0, "Second line.", speaker_engine_id="B"),
            ],
            speakers=[Speaker("A", "Speaker 1"), Speaker("B", "Speaker 2")],
        ),
        destination,
    )
    code = main(
        [
            "rename",
            str(destination),
            "--name",
            "Speaker 1=Alex",
            "--name",
            "Speaker 2=Jordan",
        ]
    )
    assert code == 0
    text = destination.read_text(encoding="utf-8")
    assert "[00:00:00] Alex: Hello from the test." in text
    assert "[00:00:01] Jordan: Second line." in text
    assert "Speakers: Alex, Jordan" in text
    assert "SPEAKER_" not in text
    out = capsys.readouterr().out
    assert "Renamed Speaker 1 to Alex." in out
    assert f"Saved {destination}" in out
    other = tmp_path / "copy.txt"
    assert main(["rename", str(destination), "--name", "Alex=Pat", "--out", str(other)]) == 0
    assert "Pat: Hello from the test." in other.read_text(encoding="utf-8")
    assert "Alex: Hello from the test." in destination.read_text(encoding="utf-8")


def test_rename_command_reports_a_missing_speaker(tmp_path, capsys):
    from transcriber_pro.transcript import Speaker, Transcript, TranscriptLine, write_transcript

    destination = tmp_path / "clip.txt"
    write_transcript(
        Transcript(
            source_name="clip.wav",
            mode_label="Fast",
            model="small.en",
            language="en",
            duration_seconds=1.0,
            lines=[TranscriptLine(0.0, 1.0, "Hello.", speaker_engine_id="A")],
            speakers=[Speaker("A", "Speaker 1")],
        ),
        destination,
    )
    code = main(["rename", str(destination), "--name", "Speaker 9=Alex"])
    assert code == 2
    assert "No speaker labeled Speaker 9" in capsys.readouterr().err
    assert "Speaker 1: Hello." in destination.read_text(encoding="utf-8")
    missing = main(["rename", str(tmp_path / "missing.txt"), "--name", "Speaker 1=Alex"])
    assert missing == 2
    with pytest.raises(SystemExit) as caught:
        main(["rename", "--help"])
    assert caught.value.code == 0


def test_turns_parser_prefers_exclusive_and_ignores_embeddings():
    from transcriber_pro.engines.pyannote_engine import (
        embeddings_were_returned,
        turns_from_output,
    )

    class Turn:
        def __init__(self, start, end):
            self.start = start
            self.end = end

    class Annotation:
        def __init__(self, rows):
            self.rows = rows

        def itertracks(self, yield_label=False):
            for start, end, speaker in self.rows:
                yield Turn(start, end), 0, speaker

    class Output:
        exclusive_speaker_diarization = Annotation([(0.0, 1.0, "EX")])
        speaker_diarization = Annotation([(0.0, 1.0, "REG")])
        speaker_embeddings = [[0.1, 0.2]]

    turns = turns_from_output(Output())
    assert turns[0].speaker_id == "EX"
    assert embeddings_were_returned(Output()) is True
    assert embeddings_were_returned(object()) is False

    class RegularOnly:
        speaker_diarization = Annotation([(0.2, 0.4, "REG")])

    assert turns_from_output(RegularOnly())[0].speaker_id == "REG"
    plain = [(Turn(0.0, 0.5), "LIST")]
    assert turns_from_output(plain)[0].speaker_id == "LIST"
