"""The store on SQLite: every function is one transaction."""
import json

from app import db
from app.store import WrongState, account_id

FAMILY = {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": "", "setup_saved_at": None,
          "child_phone": "", "relation": ""}


def get_family() -> dict:
    """parent_name, child_name, lang, phone, setup_saved_at, child_phone, relation."""
    rows = _rows(f"SELECT {', '.join(FAMILY)} FROM families WHERE account_id = ?", account_id())
    return rows[0] if rows else dict(FAMILY)


def get_medicines() -> list[dict]:
    """The medicines in the order they were saved."""
    return _rows(
        "SELECT name, dose, purpose, times, notes FROM medicines WHERE account_id = ? ORDER BY id",
        account_id(),
    )


def save_setup(family: dict, medicines: list[dict], saved_at: str | None) -> None:
    """Replace the family and medicines. The first `saved_at` given is the one kept."""
    mine = account_id()
    with db.connect() as conn:
        conn.execute("INSERT OR IGNORE INTO families (account_id) VALUES (?)", (mine,))
        conn.execute(
            "UPDATE families SET parent_name = :parent_name, child_name = :child_name, lang = :lang, "
            "phone = :phone, child_phone = COALESCE(:child_phone, child_phone), "
            "relation = COALESCE(:relation, relation) WHERE account_id = :account_id",
            {"child_phone": None, "relation": None, **family, "account_id": mine},  # not given: keep them
        )
        conn.execute(
            "UPDATE families SET setup_saved_at = COALESCE(setup_saved_at, ?) WHERE account_id = ?",
            (saved_at, mine),
        )
        conn.execute("DELETE FROM medicines WHERE account_id = ?", (mine,))
        conn.executemany(
            "INSERT INTO medicines (account_id, name, dose, purpose, times, notes) "
            "VALUES (:account_id, :name, :dose, :purpose, :times, :notes)",
            [{**_encoded(medicine), "account_id": mine} for medicine in medicines],
        )


def create_call(call: dict, callback_of: int | None = None) -> int:
    """Insert a ringing call, using up `callback_of`'s callback. WrongState if the line is busy."""
    mine = account_id()
    row = {**_encoded(call), "account_id": mine}
    with db.connect() as conn:
        if callback_of is not None:
            claimed = conn.execute(
                "UPDATE calls SET callback_at = NULL "
                "WHERE account_id = ? AND id = ? AND callback_at IS NOT NULL",
                (mine, callback_of),
            )
            if not claimed.rowcount:
                raise WrongState(f"Call {callback_of} has no pending callback.")
        inserted = conn.execute(
            f"INSERT INTO calls ({', '.join(row)}) SELECT {', '.join('?' * len(row))} WHERE NOT EXISTS "
            "(SELECT 1 FROM calls WHERE account_id = ? AND status IN ('ringing', 'active'))",
            (*row.values(), mine),
        )
        if not inserted.rowcount:
            raise WrongState("A call is already in progress.")  # rolls back the callback claim
    return inserted.lastrowid


def update_call(call_id: int, changes: dict, updated_by: str | None = None, **expected: object) -> bool:
    """Change a call only if its columns still equal `expected` (and it was last updated at or
    before `updated_by`). Whether it did."""
    where, params = ["account_id = ?", "id = ?"], [account_id(), call_id]
    for column, value in expected.items():
        if value is None:
            where.append(f"{column} IS NULL")
            continue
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
    return next(iter(_mine("calls", "AND id = ?", call_id)), None)


def open_calls() -> list[dict]:
    """The calls ringing or being talked on: at most one."""
    return _mine("calls", "AND status IN ('ringing', 'active')")


def has_call(date: str, dose_time: str) -> bool:
    """Whether a call exists for this dose on this date."""
    return bool(_mine("calls", "AND date = ? AND dose_time = ?", date, dose_time))


def calls_since(date: str) -> list[dict]:
    """Calls dated `date` or later, newest first."""
    return _mine("calls", "AND date >= ? ORDER BY created_at DESC, id DESC", date)


def recent_calls(limit: int) -> list[dict]:
    """The latest calls, newest first."""
    return _mine("calls", "ORDER BY id DESC LIMIT ?", limit)


def due_callbacks(oldest: str, latest: str) -> list[dict]:
    """Calls whose callback time is between the two, earliest first."""
    return _mine("calls", "AND callback_at BETWEEN ? AND ? ORDER BY callback_at", oldest, latest)


def add_event(event: dict) -> None:
    """Keep one timing event."""
    row = {**event, "account_id": account_id()}
    with db.connect() as conn:
        conn.execute(
            f"INSERT INTO call_events ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
            tuple(row.values()),
        )


def events_for(call_id: int) -> list[dict]:
    """One call's events, in order."""
    return _mine("call_events", "AND call_id = ? ORDER BY id", call_id)


def recent_events(limit: int) -> list[dict]:
    """The latest events, newest first."""
    return _mine("call_events", "ORDER BY id DESC LIMIT ?", limit)


def recent_errors(limit: int) -> list[dict]:
    """The latest failed events, newest first."""
    return _mine("call_events", "AND ok = 0 ORDER BY id DESC LIMIT ?", limit)


def delete_data(keep_ids: bool = False) -> None:
    """Everything the current space saved and every call made for it. Call ids are never reused
    here (AUTOINCREMENT), so `keep_ids` has nothing to do."""
    mine = account_id()
    with db.connect() as conn:
        for table in ("families", "medicines", "calls", "call_events"):
            conn.execute(f"DELETE FROM {table} WHERE account_id = ?", (mine,))


# --- records: rows outside any account, found by (kind, key) ---------------------------------

def add_record(kind: str, key: str, data: dict) -> bool:
    """Insert unless it is there already. Whether it did."""
    with db.connect() as conn:
        return conn.execute(
            "INSERT OR IGNORE INTO records (kind, key, data) VALUES (?, ?, ?)",
            (kind, key, json.dumps(data)),
        ).rowcount > 0


def get_record(kind: str, key: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute("SELECT data FROM records WHERE kind = ? AND key = ?", (kind, key)).fetchone()
    return json.loads(row["data"]) if row else None


def update_record(kind: str, key: str, changes: dict) -> None:
    """Set fields of a record that exists."""
    with db.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")  # read and write as one, so no change is lost
        row = conn.execute("SELECT data FROM records WHERE kind = ? AND key = ?", (kind, key)).fetchone()
        if row:
            conn.execute(
                "UPDATE records SET data = ? WHERE kind = ? AND key = ?",
                (json.dumps(json.loads(row["data"]) | changes), kind, key),
            )


def delete_record(kind: str, key: str) -> None:
    with db.connect() as conn:
        conn.execute("DELETE FROM records WHERE kind = ? AND key = ?", (kind, key))


def records(kind: str, since: str = "") -> list[tuple[str, dict]]:
    """Every (key, data) of a kind from key `since` on, in key order."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT key, data FROM records WHERE kind = ? AND key >= ? ORDER BY key", (kind, since)
        ).fetchall()
    return [(row["key"], json.loads(row["data"])) for row in rows]


def swap_record(kind: str, key: str, name: str, was: object, value: object) -> bool:
    """Set one field only if it still equals `was` (None: is not there). Whether it did."""
    with db.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT data FROM records WHERE kind = ? AND key = ?", (kind, key)).fetchone()
        data = json.loads(row["data"]) if row else None
        if data is None or data.get(name) != was:
            return False
        conn.execute(
            "UPDATE records SET data = ? WHERE kind = ? AND key = ?",
            (json.dumps(data | {name: value}), kind, key),
        )
    return True


def take(counters: list[tuple[str, int]]) -> int | None:
    """Add one to every (key, limit) counter, or to none: the index of the first one full."""
    with db.connect() as conn:
        for index, (key, limit) in enumerate(counters):
            conn.execute("INSERT OR IGNORE INTO records (kind, key) VALUES ('COUNT', ?)", (key,))
            added = conn.execute(
                "UPDATE records SET n = n + 1 WHERE kind = 'COUNT' AND key = ? AND n < ?", (key, limit)
            )
            if not added.rowcount:
                conn.rollback()
                return index
    return None


def give_back(keys: list[str]) -> None:
    """Undo `take` for something that did not happen."""
    with db.connect() as conn:
        conn.executemany(
            "UPDATE records SET n = n - 1 WHERE kind = 'COUNT' AND key = ? AND n > 0",
            [(key,) for key in keys],
        )


def count(key: str) -> int:
    with db.connect() as conn:
        row = conn.execute("SELECT n FROM records WHERE kind = 'COUNT' AND key = ?", (key,)).fetchone()
    return row["n"] if row else 0


def _mine(table: str, clause: str = "", *params: object) -> list[dict]:
    return _rows(f"SELECT * FROM {table} WHERE account_id = ? {clause}", account_id(), *params)


def _rows(sql: str, *params: object) -> list[dict]:
    with db.connect() as conn:
        return [db.to_dict(row) for row in conn.execute(sql, params).fetchall()]


def _encoded(values: dict) -> dict:
    return {column: db.encode(column, value) for column, value in values.items()}
