"""The store on SQLite: every function is one transaction."""
from app import db
from app.store import WrongState


def get_family() -> dict:
    """parent_name, child_name, lang, phone, setup_saved_at."""
    with db.connect() as conn:
        return dict(conn.execute(
            "SELECT parent_name, child_name, lang, phone, setup_saved_at FROM family WHERE id = 1"
        ).fetchone())


def get_medicines() -> list[dict]:
    """The medicines in the order they were saved."""
    return _rows("SELECT name, dose, purpose, times, notes FROM medicines ORDER BY id")


def save_setup(family: dict, medicines: list[dict], saved_at: str | None) -> None:
    """Replace the family and medicines. The first `saved_at` given is the one kept."""
    with db.connect() as conn:
        conn.execute(
            "UPDATE family SET parent_name = :parent_name, child_name = :child_name, lang = :lang, "
            "phone = :phone WHERE id = 1",
            family,
        )
        conn.execute(
            "UPDATE family SET setup_saved_at = COALESCE(setup_saved_at, ?) WHERE id = 1", (saved_at,)
        )
        conn.execute("DELETE FROM medicines")
        conn.executemany(
            "INSERT INTO medicines (name, dose, purpose, times, notes) "
            "VALUES (:name, :dose, :purpose, :times, :notes)",
            [_encoded(medicine) for medicine in medicines],
        )


def create_call(call: dict, callback_of: int | None = None) -> int:
    """Insert a ringing call, using up `callback_of`'s callback. WrongState if the line is busy."""
    columns = ", ".join(call)
    with db.connect() as conn:
        if callback_of is not None:
            claimed = conn.execute(
                "UPDATE calls SET callback_at = NULL WHERE id = ? AND callback_at IS NOT NULL",
                (callback_of,),
            )
            if not claimed.rowcount:
                raise WrongState(f"Call {callback_of} has no pending callback.")
        inserted = conn.execute(
            f"INSERT INTO calls ({columns}) SELECT {', '.join('?' * len(call))} "
            "WHERE NOT EXISTS (SELECT 1 FROM calls WHERE status IN ('ringing', 'active'))",
            tuple(_encoded(call).values()),
        )
        if not inserted.rowcount:
            raise WrongState("A call is already in progress.")  # rolls back the callback claim
    return inserted.lastrowid


def update_call(call_id: int, changes: dict, updated_by: str | None = None, **expected: object) -> bool:
    """Change a call only if its columns still equal `expected` (and it was last updated at or
    before `updated_by`). Whether it did."""
    where, params = ["id = ?"], [call_id]
    for column, value in expected.items():
        where.append(f"json({column}) = json(?)" if column in db.JSON_COLUMNS else f"{column} = ?")
        params.append(db.encode(column, value))
    if updated_by is not None:
        where.append("updated_at <= ?")
        params.append(updated_by)
    with db.connect() as conn:
        changed = conn.execute(
            f"UPDATE calls SET {', '.join(f'{column} = ?' for column in changes)} "
            f"WHERE {' AND '.join(where)}",
            (*_encoded(changes).values(), *params),
        )
    return changed.rowcount > 0


def get_call(call_id: int) -> dict | None:
    """Every column of one call."""
    return next(iter(_rows("SELECT * FROM calls WHERE id = ?", call_id)), None)


def open_calls() -> list[dict]:
    """The calls ringing or being talked on: at most one."""
    return _rows("SELECT * FROM calls WHERE status IN ('ringing', 'active')")


def has_call(date: str, dose_time: str) -> bool:
    """Whether a call exists for this dose on this date."""
    return bool(_rows("SELECT 1 FROM calls WHERE date = ? AND dose_time = ?", date, dose_time))


def calls_since(date: str) -> list[dict]:
    """Calls dated `date` or later, newest first."""
    return _rows("SELECT * FROM calls WHERE date >= ? ORDER BY created_at DESC, id DESC", date)


def recent_calls(limit: int) -> list[dict]:
    """The latest calls, newest first."""
    return _rows("SELECT * FROM calls ORDER BY id DESC LIMIT ?", limit)


def due_callbacks(oldest: str, latest: str) -> list[dict]:
    """Calls whose callback time is between the two, earliest first."""
    return _rows(
        "SELECT * FROM calls WHERE callback_at BETWEEN ? AND ? ORDER BY callback_at", oldest, latest
    )


def add_event(event: dict) -> None:
    """Keep one timing event."""
    with db.connect() as conn:
        conn.execute(
            f"INSERT INTO call_events ({', '.join(event)}) VALUES ({', '.join('?' * len(event))})",
            tuple(event.values()),
        )


def events_for(call_id: int) -> list[dict]:
    """One call's events, in order."""
    return _rows("SELECT * FROM call_events WHERE call_id = ? ORDER BY id", call_id)


def recent_events(limit: int) -> list[dict]:
    """The latest events, newest first."""
    return _rows("SELECT * FROM call_events ORDER BY id DESC LIMIT ?", limit)


def recent_errors(limit: int) -> list[dict]:
    """The latest failed events, newest first."""
    return _rows("SELECT * FROM call_events WHERE ok = 0 ORDER BY id DESC LIMIT ?", limit)


def _rows(sql: str, *params: object) -> list[dict]:
    with db.connect() as conn:
        return [db.to_dict(row) for row in conn.execute(sql, params).fetchall()]


def _encoded(values: dict) -> dict:
    return {column: db.encode(column, value) for column, value in values.items()}
