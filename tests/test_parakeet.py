"""Parakeet helpers: word times, chunking, offline download, known terms.

No model download and no real recording. sherpa-onnx is mocked.
"""

from __future__ import annotations

import array
import io
import sys
import types
from pathlib import Path

import pytest

from transcriber_pro.chunking import split_on_pauses
from transcriber_pro.cli import main
from transcriber_pro.engines.base import SpeechResult, SpeechSegment
from transcriber_pro.engines.parakeet_engine import (
    REQUIRED_FILES,
    ParakeetEngine,
    download_parakeet_model,
)
from transcriber_pro.errors import TranscriberError
from transcriber_pro.pipeline import transcribe_file
from transcriber_pro.progress import ProgressReporter
from transcriber_pro.terms import describe_for_run, known_from_text
from transcriber_pro.transcript import TimedWord
from transcriber_pro.word_times import words_from_tokens


def _tone(seconds: float, amplitude: float = 0.2, sample_rate: int = 16000) -> array.array:
    count = int(seconds * sample_rate)
    return array.array("f", (amplitude if (index // 40) % 2 == 0 else -amplitude for index in range(count)))


def _silence(seconds: float, sample_rate: int = 16000) -> array.array:
    return array.array("f", [0.0] * int(seconds * sample_rate))


def _quiet(seconds: float, sample_rate: int = 16000) -> array.array:
    return _tone(seconds, amplitude=0.012, sample_rate=sample_rate)


def test_sentencepiece_tokens_become_words_with_times():
    words = words_from_tokens(
        ["▁Hello", "▁wor", "ld", ",", "▁again"],
        [0.10, 0.40, 0.55, 0.70, 0.90],
        [0.20, 0.12, 0.10, 0.05, 0.25],
    )
    assert [word.text for word in words] == ["Hello", "world,", "again"]
    assert words[0].start == pytest.approx(0.10)
    assert words[0].end == pytest.approx(0.30)
    assert words[1].start == pytest.approx(0.40)
    assert words[1].end == pytest.approx(0.75)
    assert words[2].start == pytest.approx(0.90)
    assert words[2].end == pytest.approx(1.15)


def test_special_tokens_are_skipped_and_plain_spaces_start_words():
    words = words_from_tokens(
        ["<|nospeech|>", " Hello", " there"],
        [0.0, 0.2, 0.6],
        [0.1, 0.3, 0.2],
    )
    assert [word.text for word in words] == ["Hello", "there"]
    assert words[0].start == pytest.approx(0.2)


def test_chunk_offset_moves_word_times_onto_the_recording():
    words = words_from_tokens(
        ["▁Later"],
        [0.25],
        [0.20],
        offset=20.0,
        chunk_end=25.0,
    )
    assert words == [TimedWord(20.25, 20.45, "Later")]


def test_short_audio_stays_one_chunk():
    samples = _tone(8.0)
    chunks = split_on_pauses(samples)
    assert len(chunks) == 1
    assert chunks[0].start == 0.0
    assert chunks[0].end == pytest.approx(8.0)
    assert len(chunks[0].samples) == len(samples)


def test_long_audio_splits_on_a_pause_and_keeps_every_sample():
    samples = _tone(18.0) + _silence(0.8) + _tone(18.0) + _silence(0.8) + _tone(10.0)
    chunks = split_on_pauses(samples)
    assert len(chunks) >= 2
    rebuilt = array.array("f")
    for chunk in chunks:
        rebuilt.extend(chunk.samples)
        assert chunk.end - chunk.start <= 30.0 + 1e-6
    assert rebuilt == samples
    assert chunks[0].start == 0.0
    assert chunks[-1].end == pytest.approx(len(samples) / 16000)
    for earlier, later in zip(chunks, chunks[1:]):
        assert later.start == pytest.approx(earlier.end)


def test_quiet_speech_is_not_dropped():
    samples = _quiet(12.0) + _silence(0.6) + _quiet(12.0)
    chunks = split_on_pauses(samples)
    rebuilt = array.array("f")
    for chunk in chunks:
        rebuilt.extend(chunk.samples)
    assert rebuilt == samples
    assert any(abs(value) > 0.0 for chunk in chunks for value in chunk.samples)


def test_no_pause_still_caps_chunk_length():
    samples = _tone(75.0)
    chunks = split_on_pauses(samples)
    assert len(chunks) >= 3
    rebuilt = array.array("f")
    for chunk in chunks:
        rebuilt.extend(chunk.samples)
        assert chunk.end - chunk.start <= 30.0 + 1e-6
    assert rebuilt == samples


def _install_fake_hub(monkeypatch, download):
    fake = types.ModuleType("huggingface_hub")
    fake.snapshot_download = download
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)


def test_offline_download_asks_for_local_files_only(monkeypatch, tmp_path):
    seen = {}
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    for name in REQUIRED_FILES:
        (model_dir / name).write_text("x", encoding="utf-8")

    def fake_download(**kwargs):
        seen.update(kwargs)
        return str(model_dir)

    _install_fake_hub(monkeypatch, fake_download)
    path = download_parakeet_model(offline=True)
    assert path == model_dir
    assert seen["local_files_only"] is True
    assert seen["repo_id"] == "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
    assert set(seen["allow_patterns"]) == set(REQUIRED_FILES)


def test_offline_miss_is_a_plain_error(monkeypatch):
    def fake_download(**kwargs):
        raise RuntimeError("Cannot find an appropriate cached snapshot")

    _install_fake_hub(monkeypatch, fake_download)
    with pytest.raises(TranscriberError) as caught:
        download_parakeet_model(offline=True)
    assert "Offline mode could not find" in str(caught.value)
    assert "--offline" in str(caught.value)


def test_incomplete_cache_is_refused(monkeypatch, tmp_path):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "tokens.txt").write_text("x", encoding="utf-8")
    _install_fake_hub(monkeypatch, lambda **kwargs: str(model_dir))
    with pytest.raises(TranscriberError) as caught:
        download_parakeet_model(offline=True)
    assert "incomplete" in str(caught.value)
    assert "encoder.int8.onnx" in str(caught.value)


def test_parakeet_engine_offsets_chunk_words(monkeypatch, tmp_path):
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"not-a-real-wav")
    samples = _tone(22.0) + _silence(0.8) + _tone(8.0)

    class Result:
        def __init__(self, tokens, timestamps, durations, text):
            self.tokens = tokens
            self.timestamps = timestamps
            self.durations = durations
            self.text = text

    class Stream:
        def __init__(self):
            self.result = None

        def accept_waveform(self, sample_rate, samples):
            self.sample_rate = sample_rate
            self.samples = samples

    class Recognizer:
        def __init__(self):
            self.calls = 0

        def create_stream(self):
            return Stream()

        def decode_stream(self, stream):
            self.calls += 1
            if self.calls == 1:
                stream.result = Result(["▁Hello"], [0.2], [0.3], "Hello")
            else:
                stream.result = Result(["▁there"], [0.1], [0.2], "there")

    engine = ParakeetEngine(model_name="parakeet-tdt-0.6b-v3", offline=True)
    engine._recognizer = Recognizer()
    monkeypatch.setattr(
        "transcriber_pro.engines.parakeet_engine.decode_mono_16k",
        lambda path: samples,
    )
    buffer = io.StringIO()
    speech = engine.transcribe(
        audio,
        language="en",
        on_progress=ProgressReporter(stream=buffer),
    )
    words = [word for segment in speech.segments for word in (segment.words or [])]
    assert [word.text for word in words] == ["Hello", "there"]
    assert words[0].start == pytest.approx(0.2)
    assert words[1].start > 20.0
    assert speech.language == "en"
    assert "Transcribing" in buffer.getvalue()
    engine.close()
    assert engine._recognizer is None


def test_language_flag_is_removed(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["transcribe", "--help"])
    assert caught.value.code == 0
    help_text = capsys.readouterr().out
    assert "--language" not in help_text
    assert "--no-vad" not in help_text
    with pytest.raises(SystemExit) as rejected:
        main(["transcribe", "clip.wav", "--language", "en"])
    assert rejected.value.code != 0


def test_quality_known_terms_do_not_claim_engine_bias(tmp_path):
    known = known_from_text("format: 1\nACMEX\nMax -> ACMEX\n", tmp_path / "terms.txt")
    note = describe_for_run(known, biasing=False)
    assert note is not None
    assert "does not listen for extra words" in note
    assert "will be applied after" in note
    assert "listening for" not in note

    terms = tmp_path / "terms.txt"
    terms.write_text("format: 1\nACMEX\nMax -> ACMEX\n", encoding="utf-8")
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"not-a-real-wav")

    class Speech:
        def __init__(self) -> None:
            self.hotwords = "unset"

        def transcribe(self, audio_path, *, language, on_progress=None, hotwords=None):
            self.hotwords = hotwords
            return SpeechResult(
                segments=[
                    SpeechSegment(
                        0.0,
                        1.0,
                        "Max spoke.",
                        words=[TimedWord(0.0, 1.0, "Max")],
                    )
                ],
                duration_seconds=1.0,
                language=language,
            )

        def close(self) -> None:
            return None

    speech = Speech()
    buffer = io.StringIO()
    result = transcribe_file(
        audio,
        mode="quality",
        speakers=False,
        speech_engine=speech,
        terms_file=terms,
        progress=ProgressReporter(stream=buffer),
    )
    text = result.output_path.read_text(encoding="utf-8")
    assert speech.hotwords is None
    assert "ACMEX spoke." in text
    assert "does not listen for extra words" in buffer.getvalue()
    assert "Mode: Quality (parakeet-tdt-0.6b-v3)" in text
