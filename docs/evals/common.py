"""Shared by run.py and extraction.py: 429 backoff, error capture and percentiles."""
import logging
import math
import time
from datetime import datetime
from pathlib import Path

from app import sarvam

RESULTS = Path(__file__).parent / "results"
BACKOFF_SECONDS = (2, 5, 15)
PACE_SECONDS = 1.0  # minimum gap between Sarvam requests, to stay under the rate limit


class Watch:
    """What went wrong underneath, including failures the app handles silently."""

    def __init__(self):
        self.errors: list[str] = []    # Sarvam calls that still failed after backoff
        self.warnings: list[str] = []  # app warnings, e.g. a model line replaced by a fixed one
        self.model: list[str] = []     # the chat model's raw replies, before the app parses them
        self.retries = 0
        self.paced = 0.0  # seconds slept for pacing, to be left out of latencies
        self.last = 0.0

    def clear(self):
        self.errors.clear()
        self.warnings.clear()
        self.model.clear()


def tap(watch: Watch) -> None:
    """Keep every raw chat reply, so a failed scenario shows what the model actually said."""
    chat = sarvam.chat

    def chatting(*args, **kwargs):
        reply = chat(*args, **kwargs)
        watch.model.append(reply)
        return reply

    sarvam.chat = chatting


def install() -> Watch:
    """Wrap the Sarvam transport and collect app warnings; returns the live collector."""
    watch = Watch()
    send = sarvam._request

    def request(method, path, what, **kwargs):
        for wait in (*BACKOFF_SECONDS, None):
            gap = max(0.0, watch.last + PACE_SECONDS - time.monotonic())
            time.sleep(gap)
            watch.paced += gap
            watch.last = time.monotonic()
            try:
                return send(method, path, what, **kwargs)
            except sarvam.SarvamError as exc:
                if "HTTP 429" in str(exc) and wait:
                    watch.retries += 1
                    time.sleep(wait)
                    continue
                watch.errors.append(f"{what}: {exc}")
                raise

    sarvam._request = request
    tap(watch)

    class Collect(logging.Handler):
        def emit(self, record):
            message = record.getMessage()
            if "rate limited, retrying" in message:  # the app's own retry: not a latency sample
                watch.retries += 1
            watch.warnings.append(message)

    logger = logging.getLogger("app")
    logger.addHandler(Collect(logging.WARNING))
    logger.propagate = False
    return watch


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def now() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
