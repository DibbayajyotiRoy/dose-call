"""The store functions behave the same on SQLite and DynamoDB (moto; nothing leaves the machine)."""
import time

import boto3
import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from moto import mock_aws

from app import calls, config, db, metrics, store
from app.main import app
from app.store import WrongState, dynamo
from tests.conftest import AUTH, add_account

IN_BACKGROUND = calls._in_background  # before conftest switches it off

MEDICINE = {"name": "Amlodipine", "dose": "5 mg", "purpose": "bp", "times": ["08:00"], "notes": ""}
FAMILY = {"parent_name": "Ma", "child_name": "Riya", "lang": "bn-IN", "phone": ""}


@pytest.fixture
def dynamodb(monkeypatch):
    """config.STORE="dynamodb" on an empty mocked table."""
    for name, value in {
        "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test", "AWS_SESSION_TOKEN": "test",
        "AWS_DEFAULT_REGION": "ap-south-1",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setattr(config, "STORE", "dynamodb")
    monkeypatch.setattr(config, "TABLE", "dose-call-test")
    with mock_aws():
        dynamo._client.cache_clear()
        boto3.client("dynamodb").create_table(
            TableName="dose-call-test", BillingMode="PAY_PER_REQUEST",
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"},
            ],
        )
        db.init()
        add_account()
        yield
    dynamo._client.cache_clear()


@pytest.fixture(params=["sqlite", "dynamodb"])
def backend(request):
    if request.param == "dynamodb":
        request.getfixturevalue("dynamodb")
    return store.current()


def _call(date="2026-03-10", dose_time="08:00", created="2026-03-10 08:00:00") -> dict:
    return {
        "date": date, "dose_time": dose_time, "medicines": "Amlodipine 5 mg", "items": [MEDICINE],
        "status": "ringing", "transcript": [], "created_at": created, "updated_at": created,
        "channel": "browser", "webhook_token": None,
    }


def test_setup_keeps_the_first_saved_time(backend):
    assert backend.get_family() == {
        "parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": "", "setup_saved_at": None,
        "child_phone": "", "relation": "",
    }
    assert backend.get_medicines() == []
    backend.save_setup(FAMILY, [MEDICINE], None)
    assert backend.get_family()["setup_saved_at"] is None
    backend.save_setup(FAMILY, [MEDICINE, MEDICINE | {"name": "B"}], "2026-03-10 08:00:00")
    backend.save_setup(FAMILY, [MEDICINE], "2026-03-11 08:00:00")
    assert backend.get_family() == FAMILY | {
        "setup_saved_at": "2026-03-10 08:00:00", "child_phone": "", "relation": "",
    }
    assert backend.get_medicines() == [MEDICINE]


def test_one_open_call_at_a_time(backend):
    first = backend.create_call(_call())
    assert type(first) is int
    with pytest.raises(WrongState, match="in progress"):
        backend.create_call(_call())
    assert [call["id"] for call in backend.open_calls()] == [first]
    assert backend.update_call(first, {"status": "active"}, status="ringing")
    assert not backend.update_call(first, {"status": "active"}, status="ringing")
    with pytest.raises(WrongState):
        backend.create_call(_call())  # still busy while active
    assert backend.update_call(first, {"status": "done", "outcome": "taken"}, status="active")
    assert backend.open_calls() == []
    assert backend.create_call(_call()) > first


def test_a_callback_is_claimed_once_and_only_if_the_line_is_free(backend):
    first = backend.create_call(_call())
    backend.update_call(first, {"status": "done", "callback_at": "2026-03-10 08:30:00"})
    due = backend.due_callbacks("2026-03-10 08:00:00", "2026-03-10 09:00:00")
    assert [call["id"] for call in due] == [first]
    busy = backend.create_call(_call())
    with pytest.raises(WrongState, match="in progress"):
        backend.create_call(_call(), callback_of=first)
    assert backend.get_call(first)["callback_at"] == "2026-03-10 08:30:00"  # claim rolled back
    backend.update_call(busy, {"status": "unanswered"}, status="ringing")

    again = backend.create_call(_call(), callback_of=first)
    assert backend.get_call(first)["callback_at"] is None
    backend.update_call(again, {"status": "unanswered"}, status="ringing")
    with pytest.raises(WrongState, match="no pending callback"):
        backend.create_call(_call(), callback_of=first)
    assert backend.open_calls() == []


def test_updates_are_guarded(backend):
    call_id = backend.create_call(_call())
    said = [{"role": "agent", "text": "নমস্কার"}]
    assert backend.update_call(call_id, {"transcript": said}, transcript=[])
    assert not backend.update_call(call_id, {"transcript": []}, transcript=[])
    assert backend.update_call(call_id, {"transcript": said + said}, transcript=said)
    assert not backend.update_call(call_id, {"status": "active"}, updated_by="2026-03-10 07:59:59")
    assert backend.update_call(call_id, {"status": "active"}, updated_by="2026-03-10 08:00:00")
    assert not backend.update_call(999, {"attempt_id": "x"})
    assert backend.get_call(999) is None
    call = backend.get_call(call_id)
    assert (call["items"], call["transcript"], call["outcome"]) == ([MEDICINE], said + said, None)


def test_call_queries(backend):
    ids = []
    for day in (1, 2, 3):
        ids.append(backend.create_call(_call(f"2026-03-0{day}", created=f"2026-03-0{day} 08:00:00")))
        backend.update_call(ids[-1], {"status": "done"}, status="ringing")
    assert [call["id"] for call in backend.calls_since("2026-03-02")] == [ids[2], ids[1]]
    assert [call["id"] for call in backend.recent_calls(2)] == [ids[2], ids[1]]
    assert backend.has_call("2026-03-01", "08:00")
    assert not backend.has_call("2026-03-01", "09:00")


def test_events(backend):
    call_id = backend.create_call(_call())
    metrics.record(call_id, 0, "tts", 5.4)
    metrics.record(None, 0, "extract", 7, ok=False, detail="boom")
    metrics.record(call_id, 1, "llm", 9, ok=False)
    assert [event["step"] for event in metrics.events(call_id)] == ["tts", "llm"]
    assert [(event["step"], event["call_id"]) for event in metrics.recent_errors()] == [
        ("llm", call_id), ("extract", 0),
    ]
    assert [event["step"] for event in backend.recent_events(2)] == ["llm", "extract"]
    first = metrics.events(call_id)[0]
    assert (type(first["id"]), type(first["ms"]), first["ms"], first["ok"]) == (int, int, 5, True)


def test_a_call_from_setup_to_callback_on_dynamodb(dynamodb, agent, say, clock):
    client = TestClient(app, headers=AUTH)
    setup = FAMILY | {"medicines": [MEDICINE]}
    assert client.put("/api/setup", json=setup).json() == setup | {"setup_saved_at": "2026-03-10 08:00:00", "child_phone": "", "relation": "mother", "person": "1", "stopped": None}

    call_id = client.post("/api/calls").json()["call_id"]
    assert client.get("/api/parent/incoming").json()["call"]["id"] == call_id
    assert client.post("/api/calls").status_code == 409
    calls.answer(call_id)
    agent.update(outcome="not_yet", callback_minutes=30)
    say(call_id)

    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["callback_at"]) == ("done", "not_yet", "2026-03-10 08:30:00")
    assert [line["role"] for line in call["transcript"]] == ["agent", "parent", "agent"]
    clock.tick(minutes=30)
    [due] = calls.due_callbacks()
    again = calls.start(due["dose_time"], due["items"], date=due["date"], callback_of=due["id"])
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS)
    calls.expire_unanswered()
    assert calls.detail(again)["message"] == "Ma didn't answer the 08:00 call."
    assert calls.ringing() is None and calls.due_callbacks() == []
    assert [row["id"] for row in client.get("/api/week").json()["calls"]] == [again, call_id]
    assert client.get(f"/api/calls/{call_id}/trace").json()["events"]


def test_nothing_is_prepared_in_lambda(monkeypatch, agent, ring):
    monkeypatch.setattr(config, "SERVERLESS", True)
    started = []
    monkeypatch.setattr(calls, "_in_background", lambda work, *args: started.append(work))
    call_id = ring()
    calls.close_abandoned()  # a cold start leaves the call alone
    assert not started and calls.answer(call_id)["agent_text"]


def test_drain_waits_for_background_work():
    done = []
    IN_BACKGROUND(lambda: (time.sleep(0.05), done.append(True)))
    calls.drain()
    assert done == [True]


def test_a_write_that_collided_is_tried_again(monkeypatch):
    """Two Lambdas writing at once: DynamoDB cancels one, which is not a failed condition."""
    monkeypatch.setattr(dynamo.time, "sleep", lambda seconds: None)

    def error(code, *reasons):
        response = {"Error": {"Code": code}, "CancellationReasons": [{"Code": one} for one in reasons]}
        return ClientError(response, "write")

    raised = [
        error("TransactionCanceledException", "TransactionConflict"), error("TransactionConflictException"),
    ]

    def write():
        if raised:
            raise raised.pop()
        return {"done": True}

    assert dynamo._retrying(write) == {"done": True}
    raised.append(error("ConditionalCheckFailedException"))
    with pytest.raises(ClientError):
        dynamo._retrying(write)
    assert raised == []  # not tried a second time
