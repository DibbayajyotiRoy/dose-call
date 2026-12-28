"""Stopping the scheduled calls to one person, for a while or until started again."""
from datetime import datetime, time, timedelta

from app import config, store

KIND = "STOP"  # one record per person: {"since", "until"}, "" until for no end


def view() -> dict | None:
    """{"until": "YYYY-MM-DD" or None for no end} while calls are stopped, else None."""
    row = store.current().get_record(KIND, store.account_id())
    if not row or not _covers(row, _now()):
        return None
    return {"until": row["until"][:10] or None}


def stop(days: int | None) -> None:
    """No scheduled calls for `days` days, today being the first, or with None until start()."""
    until = ""
    if days:
        midnight = datetime.combine(config.now().date() + timedelta(days=days), time())
        until = midnight.strftime(config.TIMESTAMP)
    row = {"since": _now(), "until": until}
    backend, person = store.current(), store.account_id()
    if not backend.add_record(KIND, person, row):
        backend.update_record(KIND, person, row)


def start() -> None:
    """Call again from now on. What came due while stopped stays uncalled."""
    if view():
        store.current().update_record(KIND, store.account_id(), {"until": _now()})


def skips() -> tuple:
    """(is a dose due at this time skipped, is this call's promised call back skipped)."""
    row = store.current().get_record(KIND, store.account_id())
    if not row:
        return (lambda due: False), (lambda call: False)
    return (
        lambda due: _covers(row, due),
        # one promised after the stop, in a call they asked for themselves, is kept
        lambda call: call["created_at"] < row["since"] and _covers(row, call["callback_at"]),
    )


def _covers(row: dict, at: str) -> bool:
    return not row["until"] or at < row["until"]


def _now() -> str:
    return config.now().strftime(config.TIMESTAMP)
