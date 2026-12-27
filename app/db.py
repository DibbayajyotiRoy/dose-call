"""SQLite storage: each account's family, medicines, calls and timings, and the accounts themselves."""
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS families (
    account_id TEXT PRIMARY KEY,
    parent_name TEXT NOT NULL DEFAULT 'Ma',
    lang TEXT NOT NULL DEFAULT 'hi-IN',      -- BCP-47, the parent's language
    phone TEXT NOT NULL DEFAULT '',
    setup_saved_at TEXT,                     -- when a schedule was first saved
    child_name TEXT NOT NULL DEFAULT '',     -- who a phone call says it is calling for
    child_phone TEXT NOT NULL DEFAULT '',    -- where an emergency call is transferred
    relation TEXT NOT NULL DEFAULT ''        -- who the person called is to the user; '' = not said
);
CREATE TABLE IF NOT EXISTS medicines (
    id INTEGER PRIMARY KEY,
    account_id TEXT,
    name TEXT NOT NULL,
    dose TEXT NOT NULL DEFAULT '',
    purpose TEXT NOT NULL DEFAULT '',        -- what the family calls it, e.g. "blood pressure"
    times TEXT NOT NULL DEFAULT '[]',        -- JSON list of "HH:MM" (24h, config.TIMEZONE)
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,    -- never reused: a removed person's webhook finds nothing
    account_id TEXT,                         -- NULL only on rows from before accounts: unreachable
    date TEXT NOT NULL,                      -- YYYY-MM-DD
    dose_time TEXT NOT NULL,                 -- "HH:MM" the call is about
    medicines TEXT NOT NULL,                 -- "Amlodipine 5 mg, Metformin 500 mg"
    items TEXT NOT NULL DEFAULT '[]',        -- JSON list of {"name", "dose", "purpose", "times", "notes"}
    status TEXT NOT NULL DEFAULT 'ringing',  -- ringing | active | done | unanswered
    outcome TEXT,                            -- taken | not_yet | problem | unanswered
    message TEXT,                            -- one English line for the child
    transcript TEXT NOT NULL DEFAULT '[]',   -- JSON list of {"role", "text", "en"?}
    callback_at TEXT,                        -- ISO datetime to ring again, or NULL
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,                -- last activity; timeouts measure from it
    channel TEXT NOT NULL DEFAULT 'browser', -- browser | phone
    attempt_id TEXT,                         -- Sarvam's id for a phone call
    webhook_token TEXT,                      -- what a phone call's webhook must present
    number_hash TEXT,                        -- HMAC of the telephone number rung
    interaction_id TEXT,                     -- Sarvam's id for an answered call: its recording
    answered_at TEXT,                        -- when a phone call's agent said it was picked up
    mood TEXT,                               -- mood, intent, urgent: app/feelings.py, NULL if unsure
    intent TEXT,
    urgent INTEGER                           -- 0 | 1
);
CREATE TABLE IF NOT EXISTS call_events (
    id INTEGER PRIMARY KEY,
    account_id TEXT,
    call_id INTEGER,                         -- NULL outside a call (prescription extraction)
    turn INTEGER NOT NULL DEFAULT 0,         -- 0 = the opening, or no turn
    step TEXT NOT NULL,                      -- extract | phone_call | opening_llm | tts | stt_final | llm | tts_first | turn_total[_silent] | client
    ms INTEGER NOT NULL,
    ok INTEGER NOT NULL DEFAULT 1,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS call_events_call ON call_events (call_id);
CREATE TABLE IF NOT EXISTS records (         -- accounts, sessions, limits, usage: see app.store
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    data TEXT NOT NULL DEFAULT '{}',
    n INTEGER NOT NULL DEFAULT 0,            -- for counters
    PRIMARY KEY (kind, key)
);
"""

INDEXES = """
CREATE INDEX IF NOT EXISTS calls_account ON calls (account_id);
CREATE INDEX IF NOT EXISTS call_events_account ON call_events (account_id);
CREATE INDEX IF NOT EXISTS medicines_account ON medicines (account_id);
"""

JSON_COLUMNS = ("times", "items", "transcript")

ADDED_COLUMNS = {  # table -> columns a database made earlier may lack
    "families": {"child_phone": "TEXT NOT NULL DEFAULT ''", "relation": "TEXT NOT NULL DEFAULT ''"},
    "medicines": {"account_id": "TEXT"},
    "calls": {
        "channel": "TEXT NOT NULL DEFAULT 'browser'", "attempt_id": "TEXT", "webhook_token": "TEXT",
        "account_id": "TEXT", "number_hash": "TEXT", "interaction_id": "TEXT", "answered_at": "TEXT",
        "mood": "TEXT", "intent": "TEXT", "urgent": "INTEGER",
    },
    "call_events": {"account_id": "TEXT"},
}


def init() -> None:
    """Create the tables. Called once at startup. DynamoDB's table is made by CloudFormation."""
    if config.STORE == "dynamodb":
        return
    with connect() as conn:
        conn.executescript(SCHEMA)
        for table, columns in ADDED_COLUMNS.items():
            present = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for name in columns.keys() - present:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {columns[name]}")
        conn.executescript(INDEXES)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """One transaction: commits on success, rolls back on error, always closes."""
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def encode(column: str, value: object) -> object:
    """A value as a column holds it: the JSON columns as text."""
    return json.dumps(value) if column in JSON_COLUMNS else value


def to_dict(row: sqlite3.Row | None) -> dict | None:
    """Row -> dict with the JSON columns decoded."""
    if row is None:
        return None
    record = dict(row)
    record.pop("account_id", None)  # whose row it is, is not part of the row
    for column in JSON_COLUMNS:
        if column in record:
            record[column] = json.loads(record[column])
    return record
