"""Split a long recording into short pieces at natural pauses.

Parakeet is meant for short clips. A whole meeting decoded as one clip
uses more memory and the words get worse. Chunks stay around 20 seconds
and never go past 30. The split prefers a pause. If nobody pauses, the
chunk still ends at 30 seconds so a 2-hour file stays in memory.

Quiet speech is kept. The pause detector uses a low energy floor, and
every sample is sent to the recognizer, including the pauses. Nothing
is dropped because it was quiet.
"""

from __future__ import annotations

import array
from dataclasses import dataclass

SAMPLE_RATE = 16000
FRAME_MS = 30
TARGET_CHUNK_SECONDS = 20.0
MAX_CHUNK_SECONDS = 30.0
MIN_PAUSE_SECONDS = 0.40
# Absolute RMS floor. Speech quieter than this still stays in the chunk;
# the floor only decides where a pause is. A very low value keeps a
# quiet talker from being treated as silence.
PAUSE_RMS = 0.008
# If the recording is noisy, a pause is still quieter than nearby speech.
PAUSE_FRACTION_OF_SPEECH = 0.18


@dataclass(frozen=True)
class AudioChunk:
    """One slice of the recording. start and end are seconds from the file start."""

    start: float
    end: float
    samples: array.array


def split_on_pauses(
    samples: array.array,
    sample_rate: int = SAMPLE_RATE,
    *,
    target_seconds: float = TARGET_CHUNK_SECONDS,
    max_seconds: float = MAX_CHUNK_SECONDS,
    min_pause_seconds: float = MIN_PAUSE_SECONDS,
) -> list[AudioChunk]:
    """Cover the whole recording with chunks. No sample is left out."""
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    total = len(samples)
    if total == 0:
        return []
    duration = total / float(sample_rate)
    if duration <= max_seconds:
        return [AudioChunk(0.0, duration, samples)]

    frame = max(1, int(sample_rate * FRAME_MS / 1000))
    energies = _frame_rms(samples, frame)
    pause_cut = _pause_threshold(energies)
    min_pause_frames = max(1, int(round(min_pause_seconds * sample_rate / frame)))
    target_samples = max(1, int(round(target_seconds * sample_rate)))
    max_samples = max(target_samples, int(round(max_seconds * sample_rate)))

    cuts = [0]
    start = 0
    while start < total:
        remaining = total - start
        if remaining <= max_samples:
            cuts.append(total)
            break
        window_end = min(total, start + max_samples)
        search_from = min(window_end, start + target_samples)
        pause_at = _pause_sample(
            energies,
            frame,
            search_from,
            window_end,
            pause_cut,
            min_pause_frames,
        )
        if pause_at is None:
            pause_at = _pause_sample(
                energies,
                frame,
                start + max(frame, target_samples // 2),
                window_end,
                pause_cut,
                min_pause_frames,
            )
        end = pause_at if pause_at is not None else window_end
        if end <= start:
            end = min(total, start + max_samples)
        cuts.append(end)
        start = end

    chunks: list[AudioChunk] = []
    for start_sample, end_sample in zip(cuts, cuts[1:]):
        if end_sample <= start_sample:
            continue
        chunks.append(
            AudioChunk(
                start=start_sample / float(sample_rate),
                end=end_sample / float(sample_rate),
                samples=samples[start_sample:end_sample],
            )
        )
    return chunks


def normalize_quiet_chunk(
    samples: array.array,
    *,
    target_rms: float = 0.05,
    max_gain: float = 8.0,
) -> array.array:
    """Raise a quiet chunk so the model can hear it. Silence is left alone."""
    if not samples:
        return samples
    rms = _rms(samples)
    if rms < 1e-4:
        return samples
    gain = target_rms / rms
    if gain <= 1.05:
        return samples
    gain = min(max_gain, gain)
    return array.array("f", (max(-1.0, min(1.0, value * gain)) for value in samples))


def _frame_rms(samples: array.array, frame: int) -> list[float]:
    values: list[float] = []
    total = len(samples)
    for start in range(0, total, frame):
        piece = samples[start : min(total, start + frame)]
        values.append(_rms(piece))
    return values


def _rms(samples: array.array) -> float:
    if not samples:
        return 0.0
    total = 0.0
    for value in samples:
        total += float(value) * float(value)
    return (total / len(samples)) ** 0.5


def _pause_threshold(energies: list[float]) -> float:
    if not energies:
        return PAUSE_RMS
    ordered = sorted(energies)
    speech = ordered[min(len(ordered) - 1, int(len(ordered) * 0.8))]
    relative = speech * PAUSE_FRACTION_OF_SPEECH
    return max(PAUSE_RMS, min(relative, max(PAUSE_RMS, speech * 0.35)))


def _pause_sample(
    energies: list[float],
    frame: int,
    start_sample: int,
    end_sample: int,
    threshold: float,
    min_frames: int,
) -> int | None:
    """Sample index at the start of the last long pause in range."""
    start_frame = max(0, start_sample // frame)
    end_frame = min(len(energies), max(start_frame, (end_sample + frame - 1) // frame))
    run = 0
    found: int | None = None
    for index in range(start_frame, end_frame):
        if energies[index] <= threshold:
            run += 1
            if run >= min_frames:
                found = index - run + 1
        else:
            run = 0
    if found is None:
        return None
    return found * frame
