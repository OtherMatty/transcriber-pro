"""Plain progress lines for a job that can run for hours.

Lines go to stderr so the transcript file stays the only result.
A percent that does not move still reprints every 15 seconds, so a long
stretch does not look frozen.
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Callable, TextIO


def format_clock(seconds: float) -> str:
    """Hours, minutes, and seconds. 3661 -> 01:01:01."""
    if seconds < 0:
        seconds = 0
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


class ProgressReporter:
    def __init__(
        self,
        stream: TextIO | None = None,
        clock: Callable[[], float] | None = None,
        heartbeat_seconds: float = 15.0,
    ) -> None:
        self.stream = stream if stream is not None else sys.stderr
        self._clock = clock or time.monotonic
        self._heartbeat = heartbeat_seconds
        self._last_key: tuple[str, int] | None = None
        self._last_time = 0.0

    def message(self, text: str) -> None:
        print(text, file=self.stream, flush=True)

    def fraction(self, done: float, total: float, label: str) -> None:
        if total <= 0:
            return
        percent = min(100, max(0, int((done / total) * 100)))
        now = self._clock()
        key = (label, percent)
        changed = key != self._last_key
        stale = (now - self._last_time) >= self._heartbeat
        if not changed and not stale:
            return
        self._last_key = key
        self._last_time = now
        self.message(
            f"{label}  {format_clock(done)} / {format_clock(total)}  ({percent}%)"
        )


def run_with_heartbeat(
    action: Callable[[], object],
    still_message: str,
    progress: ProgressReporter | None,
    interval: float = 20.0,
) -> object:
    """Run action. If it stays quiet, print still_message every interval."""
    if progress is None:
        return action()
    stop = threading.Event()

    def beat() -> None:
        while not stop.wait(interval):
            progress.message(still_message)

    thread = threading.Thread(target=beat, name="transcriber-progress", daemon=True)
    thread.start()
    try:
        return action()
    finally:
        stop.set()
        thread.join(timeout=1)
