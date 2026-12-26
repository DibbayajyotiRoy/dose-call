"""Every way a call fails leaves a verdict that says why, on SQLite and DynamoDB."""
import logging

import boto3
import httpx
import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from app import calls, config, live, live_start, logs, metrics, phone, sarvam, sarvam_stream, store
from app.aws import session
from app.main import app
from tests.conftest import ACCOUNT, AUTH
from tests.test_phone import SETTINGS
from tests.test_store import backend, dynamodb  # noqa: F401  (fixtures: both stores)

client = TestClient(app, raise_server_exceptions=False, headers=AUTH)
NUMBER = "+919830000000"


@pytest.fixture(autouse=True)
def both_stores(backend, clock, agent):  # noqa: F811
    backend.save_setup(
        {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": NUMBER}, [], None
    )


@pytest.fixture
def telephone(monkeypatch):
    """Phone calls on; set ["response"] to change what Sarvam answers."""
    for name, value in SETTINGS.items():
        monkeypatch.setattr(config, name, value)
    state = {"response": httpx.Response(200, json={"attempt_id": "att-1"}), "sent": []}

    def handle(request):
        state["sent"].append(request.content)
        if isinstance(state["response"], Exception):
            raise state["response"]
        return state["response"]

    monkeypatch.setattr(phone, "_client", httpx.Client(transport=httpx.MockTransport(handle)))
    return state


def _verdict(call_id: int) -> str:
    return client.get(f"/api/calls/{call_id}/trace").json()["diagnosis"]["verdict"]


def _hook(call_id: int, status: str, reason: str | None = None, token: str | None = None):
    token = token or store.current().get_call(call_id)["webhook_token"]
    return client.post(f"/api/phone/webhook?token={token}", json={
        "status": status, "failure_reason": reason,
        "webhook_config": {"metadata": {"token": token, "call_id": call_id, "account": ACCOUNT}},
    })


@pytest.mark.parametrize("status, verdict", [
    ("no_answer", "The phone rang but nobody answered."),
    ("busy", "The parent's line was busy."),
    ("failed", "Sarvam could not connect the call: carrier [number]."),
])
def test_a_phone_call_that_did_not_connect(telephone, ring, status, verdict):
    call_id = ring()
    _hook(call_id, status, f"carrier {NUMBER}")
    assert _verdict(call_id) == verdict


def test_an_unreadable_result(telephone, ring):
    call_id = ring()
    _hook(call_id, "connected")
    assert _verdict(call_id) == "Answered, but the phone agent's result could not be read."


def test_waiting_then_no_result_then_a_late_one(telephone, ring, clock):
    call_id = ring()
    clock.tick(minutes=4)
    assert _verdict(call_id) == "Waiting for the phone result for 4 min."
    clock.tick(seconds=config.PHONE_RESULT_TIMEOUT_SECONDS)
    calls.expire_unanswered()
    assert _verdict(call_id) == "No result ever came back from Sarvam for the phone call."
    _hook(call_id, "connected")
    assert _verdict(call_id) == "Sarvam's result arrived after the call had been closed."


def test_a_webhook_with_the_wrong_token(telephone, ring):
    call_id = ring()
    for _ in range(3):
        assert _hook(call_id, "busy", token="wrong-token").status_code == 403
    assert _verdict(call_id) == "Sarvam sent a result but it was refused: the token did not match."
    assert [event["step"] for event in metrics.events(call_id)].count("webhook_rejected") == 1
    assert "wrong-token" not in str(metrics.events(call_id))


@pytest.mark.parametrize("response, start", [
    (httpx.ConnectError("down"), "Sarvam could not be reached to place the call: ConnectError"),
    (
        httpx.Response(422, json={"detail": [
            {"loc": ["body", "app_version"], "msg": "not found", "input": NUMBER},
        ]}),
        "Sarvam refused the outbound call: HTTP 422 body.app_version: not found",
    ),
])
def test_a_call_that_could_not_be_placed(telephone, ring, response, start):
    telephone["response"] = response
    call_id = ring()
    assert _verdict(call_id).startswith(f"{start}. Rang the browser instead. Ringing")


def test_a_refusal_that_echoes_secrets_is_scrubbed(telephone, ring, caplog, monkeypatch):
    monkeypatch.setattr(config, "VA_API_KEY", "sk_very_secret")
    telephone["response"] = httpx.Response(
        400, json={"message": f"bad user {NUMBER} for key sk_very_secret"}
    )
    with caplog.at_level(logging.INFO):
        call_id = ring()
    for text in (caplog.text, str(metrics.events(call_id))):
        assert NUMBER not in text and "sk_very_secret" not in text
    assert "HTTP 400 bad user *** for key ***" in _verdict(call_id)


def test_a_bad_number(telephone, ring, backend):  # noqa: F811
    backend.save_setup(
        {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": "98300"}, [], None
    )
    assert _verdict(ring()).startswith("The parent's phone number cannot be rung:")


@pytest.mark.parametrize("close, verdict", [
    ("decline", "The parent declined the call."),
    ("ring out", "The browser rang but nobody picked up."),
])
def test_a_browser_call_nobody_took(ring, clock, close, verdict):
    call_id = ring()
    if close == "decline":
        calls.decline(call_id)
    else:
        clock.tick(seconds=config.RING_TIMEOUT_SECONDS)
        calls.expire_unanswered()
    assert _verdict(call_id) == verdict


def test_the_opening_fails(ring, clock, monkeypatch):
    def fail(text, lang):
        raise sarvam.SarvamError("Sarvam speech failed (HTTP 500).")

    monkeypatch.setattr(sarvam_stream, "tts_pcm", fail)
    call_id = ring()
    with client.websocket_connect(f"/api/calls/{call_id}/live") as ws:
        ws.send_json({"type": "start"})
        assert ws.receive_json()["type"] == "error"
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS)
    calls.expire_unanswered()  # ringing out must not hide why
    assert _verdict(call_id) == (
        "The call broke while making the opening audio: Sarvam speech failed (HTTP 500)."
    )


def test_the_browser_never_says_start(ring, monkeypatch):
    monkeypatch.setattr(config, "START_TIMEOUT_SECONDS", 0.01)
    call_id = ring()
    with client.websocket_connect(f"/api/calls/{call_id}/live") as ws:
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    assert _verdict(call_id) == "The session started but the browser never connected."


@pytest.mark.parametrize("why, verdict", [
    ("cut_off", "The call was cut off."),
    ("inactive", "The call was answered, then nothing happened until it timed out."),
])
def test_an_answered_call_that_stopped(ring, clock, why, verdict):
    call_id = ring()
    calls.answer(call_id)
    if why == "cut_off":
        calls.cut_off(call_id, "Ma")
    else:
        clock.tick(seconds=config.ACTIVE_TIMEOUT_SECONDS)
        calls.expire_unanswered()
    assert _verdict(call_id) == verdict


def test_a_finished_call(ring, say):
    call_id = ring()
    calls.answer(call_id)
    say(call_id, "maine le li")
    assert _verdict(call_id) == "The call finished: the outcome is taken."
    assert "maine le li" not in str(metrics.events(call_id))


def _invoke(monkeypatch, invoke) -> None:
    monkeypatch.setattr(config, "SESSION_FUNCTION", "session")
    fake = type("Lambda", (), {"invoke": staticmethod(invoke)})
    real = boto3.client
    monkeypatch.setattr(
        boto3, "client", lambda name, *a, **k: fake if name == "lambda" else real(name, *a, **k)
    )


def test_a_session_that_never_starts(ring, clock, monkeypatch):
    _invoke(monkeypatch, lambda **kwargs: {})
    call_id = ring()
    live_start.live_start(call_id)
    assert _verdict(call_id) == "The session is starting."
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS)
    calls.expire_unanswered()
    assert _verdict(call_id) == "The session never started: it was asked for but never ran."


def test_a_session_that_cannot_be_invoked(ring, monkeypatch):
    def refuse(**kwargs):
        raise PermissionError("arn with an account id")

    _invoke(monkeypatch, refuse)
    call_id = ring()
    with pytest.raises(PermissionError):
        live_start.live_start(call_id)
    assert _verdict(call_id) == "The session could not be started: invoke_failed: PermissionError."


def test_a_session_that_cannot_reach_appsync(ring, monkeypatch, caplog):
    async def refuse(channel):
        raise ConnectionError("refused")

    monkeypatch.setattr(session.events, "connect", refuse)
    call_id = ring()
    with pytest.raises(ConnectionError):
        session.handler({"account": ACCOUNT, "call_id": call_id, "channel": "/c"}, None)
    assert _verdict(call_id) == "The session failed: events_connect: ConnectionError."
    assert f"[call {call_id}] call {call_id} session failed" in caplog.text


def test_log_lines_carry_the_call_and_no_url_secret(caplog):
    with caplog.at_level(logging.INFO), logs.about(7):
        live.log.info('%s "%s"', "GET", "/api/phone/webhook?token=abc123&x=1")
    assert caplog.messages == ['[call 7] GET "/api/phone/webhook?token=***&x=1"']


def test_phone_settings_are_named_not_shown_and_need_a_session(monkeypatch):
    for name, value in SETTINGS.items():
        monkeypatch.setattr(config, name, value)
    monkeypatch.setattr(config, "VA_API_KEY", "")
    assert TestClient(app).get("/api/config/phone").status_code == 401
    assert "DOSE_CALL" not in client.get("/api/health").text
    report = client.get("/api/config/phone")
    assert report.json() == {"ready": False, "missing": ["DOSE_CALL_VA_API_KEY"]}


def test_milestones_stay_out_of_the_latency_table(ring):
    calls.decline(ring())
    assert metrics.summary() == []
