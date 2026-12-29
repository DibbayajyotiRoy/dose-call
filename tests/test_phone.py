"""Telephone calls, with Sarvam Voice Agents faked at the HTTP layer."""
import json
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from app import calls, config, db, metrics, phone, scheduler, store
from app.main import app
from tests.conftest import ACCOUNT, AUTH
from tests.test_store import backend, dynamodb  # noqa: F401  (fixtures)

client = TestClient(app, raise_server_exceptions=False, headers=AUTH)

ITEMS = [
    {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure", "times": ["08:00", "20:00"],
     "notes": "after food"},
    {"name": "Metformin", "dose": "500 mg", "purpose": "diabetes", "times": ["08:00"], "notes": ""},
]
SETTINGS = {
    "VA_API_KEY": "key", "VA_ORG_ID": "org", "VA_WORKSPACE_ID": "ws", "VA_APP_ID": "app",
    "VA_APP_VERSION": "3", "VA_CONNECTION_ID": "conn", "VA_AGENT_NUMBER": "+918000000000",
    "PUBLIC_URL": "https://dose.example",
}


@pytest.fixture
def sarvam_phone(monkeypatch, clock):  # phone calls are only made by day
    """Phone calls switched on. Holds the requests sent; set ["response"] to change the answer."""
    for name, value in SETTINGS.items():
        monkeypatch.setattr(config, name, value)
    state = {"requests": [], "response": httpx.Response(200, json={"attempt_id": "att-1"}), "during": None}

    def handle(request):
        state["requests"].append(request)
        if state["during"]:
            state["during"]()
        if isinstance(state["response"], Exception):
            raise state["response"]
        return state["response"]

    monkeypatch.setattr(phone, "_client", httpx.Client(transport=httpx.MockTransport(handle)))
    family = {"parent_name": "Ma", "child_name": "Riya", "lang": "bn-IN", "phone": "+91 98300-00000"}
    store.current().save_setup(family, [], None)
    return state


def _events(call_id: int, step: str) -> list[dict]:
    return [event for event in metrics.events(call_id) if event["step"] == step]


def _start() -> int:
    return calls.start("08:00", ITEMS)


def _sent(state) -> dict:
    return json.loads(state["requests"][-1].content)


def _hook(state, status="connected", variables=None, token=None, **extra):
    """Post the webhook Sarvam would send for the last call placed."""
    config_sent = _sent(state)["webhook_config"]
    payload = {
        "attempt_id": "att-1", "status": status, "duration": 42.5, "failure_reason": None,
        "final_agent_variables": variables, "webhook_config": config_sent,
        "interaction_transcript": [
            {"role": "agent", "en_text": "Have you taken it?"},
            {"role": "user", "en_text": "Yes,\nI have."},
        ],
    } | extra
    token = token or config_sent["metadata"]["token"]
    return client.post(f"/api/phone/webhook?token={token}", json=payload)


def _said(outcome="taken", summary="Ma took both medicines.", **extra) -> dict:
    return {"outcome": outcome, "summary": summary, "callback_minutes": "", "message_for_child": ""} | extra


def test_the_request_is_as_documented(sarvam_phone):
    call_id = _start()
    [request] = sarvam_phone["requests"]
    assert str(request.url) == "https://apps.sarvam.ai/api/outbounds/v1/orgs/org/workspaces/ws/outbounds"
    assert (request.headers["X-API-Key"], request.headers["Content-Type"]) == ("key", "application/json")
    body = _sent(sarvam_phone)
    token = body["webhook_config"]["metadata"]["token"]
    assert len(token) >= 24
    assert body == {
        "app_config": {
            "app_id": "app",
            "app_version": 3,
            "connection_config": {"connection_id": "conn", "agent_phone_number": "+918000000000"},
            "agent_variables": {
                "parent_name": "Ma",
                "child_name": "Riya",
                "language": "Bengali",
                "medicines_spoken": "blood pressure and diabetes medicines",
                "medicines_detail": (
                    "purpose: blood pressure; name: Amlodipine; dose: 5 mg; notes: after food; "
                    "daily times: 8:00 AM, 8:00 PM\n"
                    "purpose: diabetes; name: Metformin; dose: 500 mg; daily times: 8:00 AM"
                ),
                "dose_time": "8:00 AM",
                "child_note": "",
                "call_ref": phone.call_ref(ACCOUNT, call_id),
                "transfer_to": "",
                "can_transfer": "no",
            },
            "app_overrides": {"initial_language_name": "Bengali"},
        },
        "user_config": {"user_phone_number": "+919830000000"},
        "webhook_config": {
            "url": f"https://dose.example/api/phone/webhook?token={token}",
            "metadata": {"token": token, "call_id": call_id, "account": ACCOUNT},
        },
    }
    assert calls.detail(call_id)["channel"] == "phone"
    assert client.get("/api/parent/incoming").json() == {"call": None}
    assert client.get("/api/health").json()["phone"] is True
    assert client.post(f"/api/calls/{call_id}/decline").status_code == 409
    with pytest.raises(calls.WrongState):
        calls.answer(call_id)  # the browser cannot pick up a telephone call


@pytest.mark.parametrize("name", SETTINGS)
def test_a_missing_setting_means_the_browser(sarvam_phone, monkeypatch, name):
    monkeypatch.setattr(config, name, "")
    assert calls.detail(_start())["channel"] == "browser"
    assert sarvam_phone["requests"] == []


@pytest.mark.parametrize("number, why", [
    ("", "Add a phone number for Ma first."),
    ("98300 00000", "Only Indian mobile numbers (+91) can be called."),
])
def test_no_number_to_ring_means_no_call(sarvam_phone, number, why):
    with db.connect() as conn:
        conn.execute("UPDATE families SET phone = ?", (number,))
    with pytest.raises(calls.WrongState, match=re.escape(why)):
        calls.start("08:00", ITEMS, manual=True)
    call = calls.detail(_start())  # at dose time the child is told why nobody was called
    assert (call["status"], call["message"]) == (
        "unanswered", f"We did not call Ma at 08:00. {why}")
    assert client.get("/api/parent/incoming").json() == {"call": None}
    assert sarvam_phone["requests"] == []


@pytest.mark.parametrize("response", [
    httpx.Response(422, json={"detail": "bad"}),
    httpx.Response(200, json={}),
    httpx.Response(200, text="<html>"),
    httpx.ConnectError("down"),
])
def test_a_call_that_cannot_be_placed_says_so(sarvam_phone, response):
    sarvam_phone["response"] = response
    call_id = _start()
    call = calls.detail(call_id)
    assert (call["status"], call["message"]) == (
        "unanswered", "We could not place the call to Ma. Please call them.")
    assert client.get("/api/parent/incoming").json() == {"call": None}
    [event] = _events(call_id, "phone_placed")
    assert event["ok"] is False


def test_a_connected_call_is_done(sarvam_phone, clock):
    call_id = _start()
    assert _hook(sarvam_phone, variables=_said(message_for_child="Call me")).json() == {"ok": True}
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["callback_at"]) == ("done", "taken", None)
    assert call["message"] == "Ma took both medicines. Ma asked us to tell you: Call me"
    assert call["transcript"] == [
        {"role": "agent", "text": "Have you taken it?"},
        {"role": "parent", "text": "Yes, I have."},
    ]
    [event] = _events(call_id, "phone_call")
    assert (event["step"], event["ms"], event["ok"], event["detail"]) == ("phone_call", 42500, True, "connected")

    assert _hook(sarvam_phone, "busy").json() == {"ok": True}  # a repeat changes nothing
    assert calls.detail(call_id) == call
    assert len(_events(call_id, "phone_call")) == 1


@pytest.mark.parametrize("status, message", [
    ("no_answer", "Ma didn't answer the 08:00 call."),
    ("busy", "Ma declined the call, or was busy."),
    ("failed", "The call to Ma could not be placed."),
])
def test_a_call_that_did_not_connect(sarvam_phone, status, message):
    call_id = _start()
    _hook(sarvam_phone, status, duration=None, failure_reason="carrier")
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["message"]) == ("unanswered", "unanswered", message)
    assert _events(call_id, "phone_call")[0]["detail"] == f"{status} carrier"


@pytest.mark.parametrize("variables", [
    None,
    "taken",
    {},
    _said(outcome="maybe"),
    _said(summary=""),
    _said(summary=5),
    _said(outcome="not_yet", callback_minutes="soon"),
    _said(callback_minutes=-1),
    _said(callback_minutes=True),
    _said(callback_minutes=1.5),
    _said(callback_minutes=10000),
])
def test_unusable_results_are_reported_as_a_problem(sarvam_phone, variables):
    call_id = _start()
    _hook(sarvam_phone, variables=variables)
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["callback_at"]) == ("done", "problem", None)
    assert call["message"] == "Ma answered, but the result was unclear. Please call them."


def test_a_long_summary_is_cut_to_one_line():
    payload = {"status": "connected", "final_agent_variables": _said(summary="a\nb " * 500)}
    message = phone.parse_webhook(payload)["message"]
    assert len(message) == config.MAX_PHONE_MESSAGE_CHARS and "\n" not in message


@pytest.mark.parametrize("minutes", [60, "60"])
def test_call_back_minutes_may_be_a_number_or_digits(sarvam_phone, clock, minutes):
    call_id = _start()
    _hook(sarvam_phone, variables=_said("not_yet", "Later.", callback_minutes=minutes, stop_calls="no"))
    call = calls.detail(call_id)
    assert (call["outcome"], call["callback_at"]) == ("not_yet", "2026-03-10 09:00:00")


@pytest.mark.parametrize("stop, outcome", [
    ("yes", "problem"), (" YES ", "problem"), ("no", "not_yet"), ("", "not_yet"), (None, "not_yet"),
])
def test_only_yes_stops_calls_and_then_no_call_back(sarvam_phone, clock, stop, outcome):
    call_id = _start()
    said = _said("not_yet", "Later.", callback_minutes=60)
    _hook(sarvam_phone, variables=said if stop is None else said | {"stop_calls": stop})
    call = calls.detail(call_id)
    assert call["outcome"] == outcome
    assert (call["callback_at"] is None) == (outcome == "problem")


def test_not_yet_stores_a_call_back(sarvam_phone, clock):
    call_id = _start()
    _hook(sarvam_phone, variables=_said("not_yet", "Ma will take them later.", callback_minutes="30"))
    call = calls.detail(call_id)
    assert call["callback_at"] == "2026-03-10 08:30:00"
    assert call["message"] == "Ma will take them later. We will call again at 8:30 AM."
    clock.tick(minutes=30)
    scheduler.tick(clock.now)
    assert len(sarvam_phone["requests"]) == 2
    assert _sent(sarvam_phone)["app_config"]["agent_variables"]["dose_time"] == "8:00 AM"


@pytest.mark.parametrize("change", ["query", "metadata", "call_id", "none"])
def test_a_webhook_without_the_token_is_refused(sarvam_phone, change):
    call_id = _start()
    if change == "query":
        response = _hook(sarvam_phone, variables=_said(), token="wrong")
    else:
        sent = _sent(sarvam_phone)["webhook_config"]
        metadata = sent["metadata"] | {
            "metadata": {"token": "ভুল"}, "call_id": {"call_id": call_id + 1}, "none": {"token": None},
        }[change]
        response = _hook(
            sarvam_phone, variables=_said(), webhook_config={"url": sent["url"], "metadata": metadata}
        )
    assert response.status_code == 403
    assert calls.detail(call_id)["status"] == "ringing"


def test_a_phone_call_with_no_result_is_closed(sarvam_phone, clock):
    call_id = _start()
    calls.close_abandoned()  # a restart does not end a telephone call
    clock.tick(seconds=config.PHONE_RESULT_TIMEOUT_SECONDS - 1)
    calls.expire_unanswered()
    assert calls.detail(call_id)["status"] == "ringing"
    clock.tick(seconds=1)
    calls.expire_unanswered()
    call = calls.detail(call_id)
    assert (call["status"], call["message"]) == (
        "unanswered", "We got no result for the 08:00 call to Ma. Please call them.",
    )
    _hook(sarvam_phone, variables=_said())  # too late
    assert calls.detail(call_id) == call


def test_an_old_database_gains_the_phone_columns():
    with db.connect() as conn:
        for table in db.ADDED_COLUMNS:
            conn.execute(f"DROP INDEX IF EXISTS {table}_account")
        for table, columns in db.ADDED_COLUMNS.items():
            for column in columns:
                conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    db.init()
    assert calls.detail(calls.start("08:00", ITEMS))["channel"] == "browser"


def test_env_file_fills_only_what_is_unset(tmp_path, monkeypatch):
    monkeypatch.setenv("DOSE_TEST_SET", "shell")
    monkeypatch.delenv("DOSE_TEST_NEW", raising=False)
    file = tmp_path / ".env"
    file.write_text('# comment\n\nDOSE_TEST_SET=file\nDOSE_TEST_NEW = "a=b"\n')
    config.load_env(file)
    config.load_env(tmp_path / "missing")
    assert (config.os.environ["DOSE_TEST_SET"], config.os.environ.pop("DOSE_TEST_NEW")) == ("shell", "a=b")


# --- what Sarvam can do to us, on both stores -------------------------------------

def test_a_result_that_beats_the_attempt_id_is_kept(backend, sarvam_phone, clock):
    """The webhook comes in while the request that placed the call has not returned yet."""
    answers = []
    sarvam_phone["during"] = lambda: answers.append(_hook(sarvam_phone, variables=_said()).status_code)
    call_id = _start()
    assert answers == [200]
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["channel"]) == ("done", "taken", "phone")
    sarvam_phone["during"] = None
    _start()  # the line was freed


def test_a_repeated_not_yet_books_one_call_back(backend, sarvam_phone, clock):
    call_id = _start()
    later = _said("not_yet", "Ma will take them later.", callback_minutes="30")
    _hook(sarvam_phone, variables=later)
    clock.tick(minutes=10)
    _hook(sarvam_phone, variables=later)
    assert calls.detail(call_id)["callback_at"] == "2026-03-10 08:30:00"  # not pushed back
    clock.tick(minutes=20)
    scheduler.tick(clock.now)
    assert len(sarvam_phone["requests"]) == 2
    _hook(sarvam_phone, variables=later)  # the first call's result again: must not rebook it
    assert calls.detail(call_id)["callback_at"] is None


@pytest.mark.parametrize("body", [
    b"", b"not json", b"[]", b'"connected"', b"{}", b'{"webhook_config": "x"}',
    b'{"webhook_config": {"metadata": []}}',
    b'{"webhook_config": {"metadata": {"call_id": "1", "token": "x"}}}',
    b'{"webhook_config": {"metadata": {"call_id": true, "token": "x"}}}',
    b'{"webhook_config": {"metadata": {"call_id": 1e400, "token": "x"}}}',
    b'{"webhook_config": {"metadata": {"call_id": 99999999999999999999, "token": "x"}}}',
])
def test_a_malformed_webhook_is_refused_not_crashed_on(sarvam_phone, body):
    call_id = _start()
    response = client.post("/api/phone/webhook?token=x", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code in (403, 422)
    assert calls.detail(call_id)["status"] == "ringing"


@pytest.mark.parametrize("fields", [
    {"duration": "long", "failure_reason": 5, "interaction_transcript": {"a": 1}},
    {"duration": 1e308, "interaction_transcript": ["hello", None, {"role": "user"}]},
])
def test_wrong_types_in_a_genuine_webhook_still_close_the_call(sarvam_phone, fields):
    call_id = _start()
    assert _hook(sarvam_phone, variables=_said(), **fields).status_code == 200
    assert calls.detail(call_id)["status"] == "done"
    assert calls.detail(call_id)["transcript"] == []


@pytest.mark.parametrize("token", ["", "None"])
def test_a_browser_call_takes_no_webhook(ring, token):
    call_id = ring()  # it has no token at all, so nothing may match it
    metadata = {"call_id": call_id, "token": token, "account": ACCOUNT}
    body = {"status": "connected", "webhook_config": {"metadata": metadata}}
    assert client.post(f"/api/phone/webhook?token={token}", json=body).status_code == 403
    assert calls.detail(call_id)["status"] == "ringing"


def test_the_browser_cannot_end_a_telephone_call(sarvam_phone):
    call_id = _start()
    assert client.post(f"/api/calls/{call_id}/hangup").status_code == 409
    with client.websocket_connect(f"/api/calls/{call_id}/live") as socket:
        socket.send_json({"type": "start"})
        assert socket.receive_json()["type"] == "error"
    assert calls.detail(call_id)["status"] == "ringing"


def test_an_answer_is_not_lost_when_placing_the_call_timed_out(sarvam_phone):
    sarvam_phone["response"] = httpx.ReadTimeout("slow")
    call_id = _start()
    _hook(sarvam_phone, variables=_said())  # Sarvam did ring, and the parent answered
    assert calls.detail(call_id)["outcome"] == "taken"
