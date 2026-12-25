"""Every test gets its own database; call tests get a fake Sarvam and a clock they control."""
from datetime import datetime, timedelta

import pytest

from app import calls, config, conversation, db, sarvam_stream

ITEMS = [{"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}]


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """A throwaway database, and no background thread preparing openings (it would outlive the test)."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "STORE", "sqlite")
    monkeypatch.setattr(config, "SERVERLESS", False)
    monkeypatch.setattr(calls, "_in_background", lambda work, *args: None)
    for name in ("API_KEY", "ORG_ID", "WORKSPACE_ID", "APP_ID", "APP_VERSION", "CONNECTION_ID"):
        monkeypatch.setattr(config, f"VA_{name}", "")  # a developer's .env must not ring anyone
    calls._prepared.clear()
    db.init()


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

    def reply(
        lang, items, transcript, parent_name="Your parent", callback_allowed=True,
        child_name="", now="",
    ):
        state["seen"] = {"child_name": child_name, "now": now}
        return {
            "say": "theek hai",
            "done": state["done"],
            "outcome": state["outcome"],
            "callback_minutes": state["callback_minutes"],
            "message": f"{parent_name}: {state['outcome']}",
        }

    monkeypatch.setattr(sarvam_stream, "tts_pcm", lambda text, lang: b"\x01\x00" * 80)
    monkeypatch.setattr(
        conversation, "opening", lambda name, lang, items, child_name="": f"{name}? {items[0]['purpose']}"
    )
    monkeypatch.setattr(conversation, "reply", reply)
    return state


@pytest.fixture
def say(agent):
    """One turn of an answered call: the parent says something and the reply is kept."""
    return lambda call_id, heard="haan": calls.commit(call_id, heard, calls.think(call_id, heard))


@pytest.fixture
def ring():
    """Start a call the way the scheduler does."""
    return lambda dose_time="08:00": calls.start(dose_time, ITEMS)
