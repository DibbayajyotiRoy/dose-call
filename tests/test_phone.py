"""Telephone calls, with Sarvam Voice Agents faked at the HTTP layer."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import calls, config, db, metrics, phone, scheduler
from app.main import app

client = TestClient(app, raise_server_exceptions=False)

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
def sarvam_phone(monkeypatch):
    """Phone calls switched on. Holds the requests sent; set ["response"] to change the answer."""
    for name, value in SETTINGS.items():
        monkeypatch.setattr(config, name, value)
    state = {"requests": [], "response": httpx.Response(200, json={"attempt_id": "att-1"})}

    def handle(request):
        state["requests"].append(request)
        if isinstance(state["response"], Exception):
            raise state["response"]
        return state["response"]

    monkeypatch.setattr(phone, "_client", httpx.Client(transport=httpx.MockTransport(handle)))
    with db.connect() as conn:
        conn.execute("UPDATE family SET phone = '+91 98300-00000', child_name = 'Riya', lang = 'bn-IN'")
    return state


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
            },
            "app_overrides": {"initial_language_name": "Bengali"},
        },
        "user_config": {"user_phone_number": "+919830000000"},
        "webhook_config": {
            "url": f"https://dose.example/api/phone/webhook?token={token}",
            "metadata": {"token": token, "call_id": call_id},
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


def test_no_number_means_the_browser(sarvam_phone):
    with db.connect() as conn:
        conn.execute("UPDATE family SET phone = ''")
    assert calls.detail(_start())["channel"] == "browser"
    assert sarvam_phone["requests"] == []


@pytest.mark.parametrize("response", [
    httpx.Response(422, json={"detail": "bad"}),
    httpx.Response(200, json={}),
    httpx.Response(200, text="<html>"),
    httpx.ConnectError("down"),
])
def test_a_call_that_cannot_be_placed_rings_the_browser(sarvam_phone, response):
    sarvam_phone["response"] = response
    call_id = _start()
    assert calls.detail(call_id)["channel"] == "browser"
    assert client.get("/api/parent/incoming").json()["call"]["id"] == call_id
    [event] = metrics.events(call_id)
    assert (event["step"], event["ok"]) == ("phone_call", False)


def test_a_number_without_a_country_code_rings_the_browser(sarvam_phone):
    with db.connect() as conn:
        conn.execute("UPDATE family SET phone = '98300 00000'")
    assert calls.detail(_start())["channel"] == "browser"
    assert sarvam_phone["requests"] == []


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
    [event] = metrics.events(call_id)
    assert (event["step"], event["ms"], event["ok"], event["detail"]) == ("phone_call", 42500, True, "connected")

    assert _hook(sarvam_phone, "busy").json() == {"ok": True}  # a repeat changes nothing
    assert calls.detail(call_id) == call
    assert len(metrics.events(call_id)) == 1


@pytest.mark.parametrize("status, message", [
    ("no_answer", "Ma didn't answer the 08:00 call."),
    ("busy", "Ma didn't answer the 08:00 call."),
    ("failed", "The call to Ma could not be placed."),
])
def test_a_call_that_did_not_connect(sarvam_phone, status, message):
    call_id = _start()
    _hook(sarvam_phone, status, duration=None, failure_reason="carrier")
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["message"]) == ("unanswered", "unanswered", message)
    assert metrics.events(call_id)[0]["detail"] == f"{status} carrier"


@pytest.mark.parametrize("variables", [
    None,
    "taken",
    {},
    _said(outcome="maybe"),
    _said(summary=""),
    _said(summary=5),
    _said(outcome="not_yet", callback_minutes="soon"),
    _said(callback_minutes=30),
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
