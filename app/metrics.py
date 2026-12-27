"""How long each step of a call took, and what failed."""
import logging
import math
import time
from collections.abc import Iterator
from contextlib import contextmanager

from app import config, logs, store  # logs: importing it tags every line with its call

log = logging.getLogger(__name__)

# What happened to a call, as opposed to how long a step took. Kept out of the latency summary.
# A failed one has the detail "reason_code: plain words". Never parent speech, numbers or secrets.
MILESTONES = frozenset((
    "ringing", "answered", "session_invoked", "session_started", "session_failed",
    "browser_connected", "opening_sent", "live_error", "ended",
    "phone_placed", "phone_answered", "webhook_rejected", "webhook_ignored",
))


def record(call_id: int | None, turn: int, step: str, ms: float, ok: bool = True, detail: str = "") -> None:
    """Store one event. Never raises: measuring must not break a call."""
    try:
        log.info(
            "call %s turn %s step=%s %sms ok=%s %s", call_id, turn, step, round(ms), ok,
            "" if ok and step not in MILESTONES else detail,
        )
        store.current().add_event({
            "call_id": call_id, "turn": turn, "step": step, "ms": round(ms), "ok": ok,
            "detail": detail[:config.MAX_EVENT_DETAIL_LENGTH],
            "created_at": config.now().strftime(config.TIMESTAMP),
        })
    except Exception:
        log.exception("could not record step=%s of call %s", step, call_id)


def milestone(call_id: int, step: str, detail: str = "", ok: bool = True) -> None:
    """Record that a call got somewhere, or failed to. Never raises."""
    record(call_id, 0, step, 0, ok, detail)


@contextmanager
def timed(step: str, call_id: int | None = None, turn: int = 0) -> Iterator[dict]:
    """Time a block and record it, failed or not. The yielded dict has "ms" afterwards."""
    span = {"ms": 0}
    started = time.perf_counter()
    try:
        yield span
    except Exception as error:
        record(call_id, turn, step, (time.perf_counter() - started) * 1000, False, str(error) or repr(error))
        raise
    span["ms"] = round((time.perf_counter() - started) * 1000)
    record(call_id, turn, step, span["ms"])


def events(call_id: int) -> list[dict]:
    """One call's events, in order."""
    return _public(store.current().events_for(call_id))


def recent_errors() -> list[dict]:
    """The latest failures, newest first."""
    return _public(store.current().recent_errors(config.METRICS_ERRORS))


def summary() -> list[dict]:
    """Count, errors and latency percentiles per step over the recent events."""
    steps: dict[str, list[dict]] = {}
    for event in _public(store.current().recent_events(config.METRICS_EVENTS)):
        if event["step"] not in MILESTONES:
            steps.setdefault(event["step"], []).append(event)
    result = []
    for step, group in sorted(steps.items()):
        times = sorted(event["ms"] for event in group)
        result.append({
            "step": step,
            "count": len(group),
            "errors": sum(not event["ok"] for event in group),
            "p50_ms": _percentile(times, 50),
            "p95_ms": _percentile(times, 95),
            "max_ms": times[-1],
        })
    return result


def _percentile(ordered: list[int], percent: int) -> int:
    """Nearest-rank percentile of a sorted, non-empty list."""
    return ordered[math.ceil(len(ordered) * percent / 100) - 1]


def _public(rows: list[dict]) -> list[dict]:
    # call_id 0 = outside a call: the client's CallEvent type has no null.
    return [{**row, "call_id": row["call_id"] or 0, "ok": bool(row["ok"])} for row in rows]
