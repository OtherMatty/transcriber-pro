"""The filter that cuts a phrase repeated over and over."""

from transcriber_pro.repetition import filter_repeated_text, filter_repeated_words
from transcriber_pro.transcript import TimedWord


def test_a_phrase_repeated_about_a_hundred_times_is_dropped():
    text = "you don't, " * 100
    assert filter_repeated_text(text) == ""


def test_a_repeated_tail_is_trimmed_and_the_real_words_stay():
    text = "We should leave now. " + ("you don't, " * 20)
    cleaned = filter_repeated_text(text)
    assert cleaned.startswith("We should leave now.")
    assert cleaned.lower().count("you don't") == 1


def test_four_repeats_are_kept_and_five_are_not():
    assert filter_repeated_text("no no no no") == "no no no no"
    assert filter_repeated_text("no no no no no") == ""


def test_an_ordinary_sentence_is_unchanged():
    sentence = "Hello, how are you today?"
    assert filter_repeated_text(sentence) == sentence


def test_repeated_words_with_times_are_dropped():
    words = [
        TimedWord(340.0 + index * 0.3, 340.2 + index * 0.3, "you" if index % 2 == 0 else "don't,")
        for index in range(40)
    ]
    assert filter_repeated_words(words) == []
