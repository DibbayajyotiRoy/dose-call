"""Every test gets its own database and account; call tests get a fake Sarvam and a clock they control."""
import inspect
import sqlite3
from datetime import datetime, timedelta
from hashlib import sha256

import pytest

from app import calls, config, conversation, db, feelings, sarvam_stream, store

ITEMS = [{"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}]


ACCOUNT = "a" * 32
TOKEN = "test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def add_account(account: str = ACCOUNT, username: str = "tester", token: str = TOKEN) -> None:
    """An account with a session, without the cost of hashing a password."""
    backend = store.current()
    backend.add_record("USER", username, {"account": account})
    backend.add_record("ACCOUNT", account, {
        "username": username, "salt": "00", "password": "", "joined_at": "2026-03-10 08:00:00",
        "last_seen_at": "2026-03-10 08:00:00", "region": "", "device": "Other", "from": "",
        "parent_lang": "", "phone_masked": "",
    })
    session = {"account": account, "expires": "9999-12-31 00:00:00"}
    backend.add_record("SESSION", sha256(token.encode()).hexdigest(), session)


def faked(monkeypatch, owner, name, fake) -> None:
    """Replace owner.name with `fake`, holding every call to the real function's signature.

    The fake declares only the parameters it looks at, by their real names: a new argument in the app
    does not break it, while a call the real function would refuse, or a renamed parameter, fails.
    """
    real = inspect.signature(getattr(owner, name))
    wanted = inspect.signature(fake).parameters.keys()
    assert wanted <= real.parameters.keys(), f"fake {name} has parameters the real one lacks: {wanted}"

    def call(*args, **kwargs):
        bound = real.bind(*args, **kwargs)
        bound.apply_defaults()
        return fake(**{key: bound.arguments[key] for key in wanted})

    call.__signature__ = real  # so a fake of a fake is still held to the real one
    monkeypatch.setattr(owner, name, call)


@pytest.fixture(autouse=True, scope="session")
def no_fsync():
    """Durability is not under test, and waiting for the disk was a good part of the run time."""
    connect = sqlite3.connect

    def fast(*args, **kwargs):
        conn = connect(*args, **kwargs)
        conn.execute("PRAGMA synchronous=OFF")
        return conn

    sqlite3.connect = fast
    yield
    sqlite3.connect = connect


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """A throwaway database, and no background thread preparing openings (it would outlive the test)."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "STORE", "sqlite")
    monkeypatch.setattr(config, "SERVERLESS", False)
    monkeypatch.setattr(config, "ADMIN_KEY", "")  # a developer's .env must not decide a test
    faked(monkeypatch, calls, "_in_background", lambda: None)
    faked(monkeypatch, feelings, "read", lambda: None)  # no test classifies a call over the network
    for name in ("API_KEY", "ORG_ID", "WORKSPACE_ID", "APP_ID", "APP_VERSION", "CONNECTION_ID"):
        monkeypatch.setattr(config, f"VA_{name}", "")  # a developer's .env must not ring anyone
    calls._prepared.clear()
    db.init()
    add_account()
    with store.as_account(ACCOUNT):
        yield


@pytest.fixture
def clock(monkeypatch):
    """Freeze config.now(). `clock.set(...)` jumps, `clock.tick(minutes=1)` advances."""

    class Clock:
        now = datetime(2026, 3, 10, 8, 0, 0)

        def set(self, *when):
            self.now = datetime(*when)

        def tick(self, **delta):
            self.now += timedelta(**delta)

    fake = Clock()
    monkeypatch.setattr(config, "now", lambda: fake.now)
    return fake


@pytest.fixture
def agent(monkeypatch):
    """Fake speech and conversation. Set `agent[...]` to change what the next turn returns."""
    state = {"done": True, "outcome": "taken", "callback_minutes": None}

    def reply(parent_name, child_name, now):
        state["seen"] = {"child_name": child_name, "now": now}
        return {
            "say": "theek hai",
            "done": state["done"],
            "outcome": state["outcome"],
            "callback_minutes": state["callback_minutes"],
            "message": f"{parent_name}: {state['outcome']}",
        }

    faked(monkeypatch, sarvam_stream, "tts_pcm", lambda: b"\x01\x00" * 80)
    faked(
        monkeypatch, conversation, "opening",
        lambda parent_name, items: f"{parent_name}? {items[0]['purpose']}",
    )
    faked(monkeypatch, conversation, "reply", reply)
    return state


@pytest.fixture
def say(agent):
    """One turn of an answered call: the parent says something and the reply is kept."""
    return lambda call_id, heard="haan": calls.commit(call_id, heard, calls.think(call_id, heard))


@pytest.fixture
def ring():
    """Start a call the way the scheduler does."""
    return lambda dose_time="08:00": calls.start(dose_time, ITEMS)
