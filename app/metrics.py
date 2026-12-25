"""How long each step of a call took, and what failed."""
import logging
import math
import time
from collections.abc import Iterator
from contextlib import contextmanager

from app import config, db

log = logging.getLogger(__name__)


def record(call_id: int | None, turn: int, step: str, ms: float, ok: bool = True, detail: str = "") -> None:
    """Store one event. Never raises: measuring must not break a call."""
    try:
        log.info("call %s turn %s step=%s %sms ok=%s", call_id, turn, step, round(ms), ok)
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO call_events (call_id, turn, step, ms, ok, detail, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    call_id, turn, step, round(ms), ok, detail[:config.MAX_EVENT_DETAIL_LENGTH],
                    config.now().strftime(config.TIMESTAMP),
                ),
            )
    except Exception:
        log.exception("could not record step=%s of call %s", step, call_id)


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
    return _events("WHERE call_id = ? ORDER BY id", call_id)


def recent_errors() -> list[dict]:
    """The latest failures, newest first."""
    return _events("WHERE ok = 0 ORDER BY id DESC LIMIT ?", config.METRICS_ERRORS)


def summary() -> list[dict]:
    """Count, errors and latency percentiles per step over the recent events."""
    steps: dict[str, list[dict]] = {}
    for event in _events("ORDER BY id DESC LIMIT ?", config.METRICS_EVENTS):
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


def _events(clause: str, *params: object) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(f"SELECT * FROM call_events {clause}", params).fetchall()
    # call_id 0 = outside a call: the client's CallEvent type has no null.
    return [{**dict(row), "call_id": row["call_id"] or 0, "ok": bool(row["ok"])} for row in rows]
