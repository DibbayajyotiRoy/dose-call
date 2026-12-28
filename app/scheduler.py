"""Rings the parent at dose times and at promised callback times."""
import asyncio
import logging
from datetime import datetime, timedelta

from app import accounts, calls, config, limits, stops

log = logging.getLogger(__name__)


def tick(now: datetime) -> None:
    """Do everything that is due at `now`: expire stale calls, then start at most one new one."""
    calls.expire_unanswered(now)
    if limits.is_guest():  # a sample family is rung only when its visitor taps Call
        return
    dose_skipped, callback_skipped = stops.skips()
    schedule = calls.dose_schedule()
    saved_at = calls.family()["setup_saved_at"] or ""
    # Oldest first. Looking back covers a busy line, a sleeping laptop or a restart; the date is
    # that of the due minute, so 23:58 caught up after midnight still counts for yesterday.
    for minutes_ago in range(config.CATCH_UP_MINUTES, -1, -1):
        due = now - timedelta(minutes=minutes_ago)
        date, clock = due.date().isoformat(), due.strftime("%H:%M")
        if f"{date} {clock}" < saved_at[:16]:
            continue  # due before there was a schedule
        if dose_skipped(f"{date} {clock}"):
            continue
        if clock in schedule and not calls.has_call(date, clock):
            _ring(clock, schedule[clock], date)
    for call in calls.due_callbacks(now):
        if callback_skipped(call):
            continue
        # original date: a callback after midnight must not count as tomorrow's dose
        _ring(call["dose_time"], call["items"], call["date"], callback_of=call["id"])


def tick_all(now: datetime) -> None:
    """One tick for every person of every account."""
    def one() -> None:
        if calls.family()["setup_saved_at"]:  # never set up: nothing can be due, one read is enough
            tick(now)

    accounts.each(one)
    accounts.expire_guests()


def _ring(dose_time: str, items: list[dict], date: str, callback_of: int | None = None) -> None:
    try:
        calls.start(dose_time, items, date=date, callback_of=callback_of)
    except (calls.WrongState, limits.Limited) as error:
        log.info("not ringing dose_time=%s yet: %s", dose_time, error)


async def run() -> None:
    """Tick forever. A failing tick is logged and the loop carries on."""
    log.info("scheduler started, every %ss", config.SCHEDULER_TICK_SECONDS)
    while True:
        try:
            await asyncio.to_thread(tick_all, config.now())
        except Exception:
            log.exception("scheduler tick failed")
        await asyncio.sleep(config.SCHEDULER_TICK_SECONDS)
