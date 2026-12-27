"""The reading of a finished call and what an urgent one changes, with Prism faked."""
import logging

import pytest

from app import calls, config, conversation, db, feelings, mcp, metrics, sarvam
from tests.conftest import faked
from tests.test_accounts import User, anyone, both_stores  # noqa: F401
from tests.test_calls import _inline
from tests.test_phone import _hook, _said, sarvam_phone  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401

READ = feelings.read  # conftest fakes it for every other test


@pytest.fixture
def prism(monkeypatch):
    """Sure of everything it says; change `prism[...]` to change the answer."""
    told = {"mood": "calm", "intent": "taken", "p": 0.9, "urgent": 0.05, "asked": [], "down": False}

    def decide(state, questions):
        if told["down"]:
            raise sarvam.SarvamError("down")
        told["asked"].append(state)
        return {
            **{name: {"choice": told[name], "probabilities": {told[name]: told["p"]}}
               for name in ("mood", "intent")},
            "urgent": {"noul": told["urgent"]},
        }

    faked(monkeypatch, sarvam, "decide", decide)
    monkeypatch.setattr(feelings, "read", READ)
    monkeypatch.setattr(calls, "_in_background", _inline)
    return told


def _talked(ring, say, heard="হ্যাঁ খেয়েছি") -> dict:
    call_id = ring()
    calls.answer(call_id)
    say(call_id, heard)
    return calls.detail(call_id)


def test_only_the_parents_words_are_sent_with_the_line_before_each(prism):
    feelings.read([
        {"role": "agent", "text": "খেয়েছেন?"}, {"role": "parent", "text": ""},
        {"role": "agent", "text": "শুনতে পাচ্ছি না।"}, {"role": "parent", "text": "হ্যাঁ"},
        {"role": "agent", "text": "ভালো। Riya says hi", "note": "Riya says hi"},
    ])
    assert prism["asked"] == [{"call": [{"assistant": "শুনতে পাচ্ছি না।", "parent": "হ্যাঁ"}]}]


def test_a_silent_call_is_not_sent(prism):
    assert feelings.read([{"role": "agent", "text": "hello"}, {"role": "parent", "text": ""}]) is None
    assert prism["asked"] == []


def test_below_confidence_is_unknown_not_a_guess(prism):
    prism.update(p=config.FEELING_MIN_CONFIDENCE - 0.01, urgent=(config.URGENT_NO + config.URGENT_YES) / 2)
    reading = feelings.read([{"role": "parent", "text": "x"}])
    assert reading == {"mood": None, "intent": None, "urgent": None}


def test_the_reading_is_kept_and_shown(prism, agent, ring, say):
    call = _talked(ring, say)
    assert (call["mood"], call["intent"], call["urgent"]) == ("calm", "taken", False)
    assert (call["outcome"], call["message"]) == ("taken", "Ma: taken")
    assert calls.week()[0]["urgent"] is False
    shown = mcp.get_week(mcp.NoArguments())["calls"][0]
    assert (shown["mood"], shown["intent"], shown["urgent"]) == ("calm", "taken", False)


def test_prism_failing_leaves_the_result_as_it_was(prism, agent, ring, say):
    prism["down"] = True
    call = _talked(ring, say)
    assert (call["status"], call["outcome"], call["message"]) == ("done", "taken", "Ma: taken")
    assert (call["mood"], call["intent"], call["urgent"]) == (None, None, None)


def test_urgent_raises_the_alarm_and_cancels_the_call_back(prism, agent, ring, say, clock):
    prism["urgent"] = 0.95
    agent.update(outcome="not_yet", callback_minutes=30)
    call = _talked(ring, say, "বুকে ব্যথা")
    assert (call["outcome"], call["urgent"], call["callback_at"]) == ("problem", True, None)
    assert call["message"] == f"{conversation.urgent_message('Ma')} Ma: not_yet"
    assert calls.due_callbacks(clock.now.replace(minute=31)) == []


def test_the_words_are_never_logged(prism, agent, ring, say, caplog):
    caplog.set_level(logging.DEBUG)
    prism["urgent"] = 0.95
    _talked(ring, say, "গোপন কথা")
    prism["down"] = True
    _talked(ring, say, "গোপন কথা")
    assert "গোপন" not in caplog.text


def test_the_live_calls_alarm_is_kept_when_prism_fails_or_disagrees(prism, agent, ring, monkeypatch):
    for down in (True, False):
        prism["down"] = down
        call_id = ring()
        calls.answer(call_id)
        said = {"say": "112", "done": True, "outcome": "problem", "callback_minutes": None,
                "message": conversation.urgent_message("Ma"), "urgent": True}
        calls.commit(call_id, "পড়ে গেছি", said)
        call = calls.detail(call_id)
        assert (call["urgent"], call["message"]) == (True, conversation.urgent_message("Ma"))


def test_a_call_that_breaks_is_read_too(prism, agent, ring, say):
    prism["urgent"] = 0.95
    agent["done"] = False
    call_id = ring()
    calls.answer(call_id)
    say(call_id, "পড়ে গেছি")
    calls.cut_off(call_id, "Ma")
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["urgent"]) == ("unanswered", "problem", True)
    assert call["message"].startswith(f"Urgent: Ma may need help now.")


@pytest.mark.parametrize("sure", [0.95, 0.05])
def test_a_problem_is_never_made_better(prism, agent, ring, say, sure):
    prism["urgent"] = sure
    agent.update(outcome="problem")
    assert _talked(ring, say)["outcome"] == "problem"


def test_a_repeated_webhook_is_read_and_escalated_once(both_stores, prism, sarvam_phone, clock):
    prism["urgent"] = 0.95
    asha = User("asha")
    asha.setup(phone="+919876543210")
    call_id = asha.call().json()["call_id"]
    variables = {"outcome": "not_yet", "summary": "Ma has not taken it.", "callback_minutes": "30"}
    said = [{"role": "user", "en_text": "My chest hurts"}]
    for _ in range(2):
        sent = _hook(sarvam_phone, variables=_said(**variables), interaction_transcript=said)
        assert sent.status_code == 200
    call = asha.detail(call_id)
    assert len(prism["asked"]) == 1
    assert (call["outcome"], call["urgent"], call["callback_at"]) == ("problem", True, None)
    assert call["message"] == f"{conversation.urgent_message('Ma')} Ma has not taken it."


def test_an_older_database_gains_the_columns():
    if config.STORE != "sqlite":
        return
    with db.connect() as conn:
        for column in ("mood", "intent", "urgent"):
            conn.execute(f"ALTER TABLE calls DROP COLUMN {column}")
    db.init()
    with db.connect() as conn:
        assert {"mood", "intent", "urgent"} <= {row["name"] for row in conn.execute("PRAGMA table_info(calls)")}
