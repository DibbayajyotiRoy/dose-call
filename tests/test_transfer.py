"""The emergency transfer to the child's own telephone."""
import logging

import pytest

from app import accounts, calls, config, limits, mcp, phone, store
from tests.conftest import ACCOUNT
from tests.test_phone import (  # noqa: F401  (fixtures)
    ITEMS, _hook, _said, _sent, _start, client, sarvam_phone,
)
from tests.test_store import backend, dynamodb  # noqa: F401  (fixtures)

CHILD = "+91 91234-56789"
DIALLED = "+919123456789"
SETUP = {"parent_name": "Ma", "lang": "bn-IN", "phone": "+91 98300-00000", "medicines": [], "consent": True}


def _save(**extra):
    return client.put("/api/setup", json=SETUP | extra)


def _offered(state) -> tuple[str, str]:
    variables = _sent(state)["app_config"]["agent_variables"]
    return variables["transfer_to"], variables["can_transfer"]


def _call(state) -> tuple[str, str]:
    """What one call was offered; the call is then ended so the line is free."""
    _start()
    offered = _offered(state)
    _hook(state, variables=_said())
    return offered


def test_the_number_is_saved_kept_and_cleared(backend, sarvam_phone):
    assert client.get("/api/setup").json()["child_phone"] == ""
    assert _save(child_phone=f" {CHILD} ").json()["child_phone"] == CHILD
    assert _save().json()["child_phone"] == CHILD  # a form that does not know the field
    assert client.get("/api/setup").json()["child_phone"] == CHILD
    assert _save(child_phone="").json()["child_phone"] == ""


@pytest.mark.parametrize("number, message", [
    ("9123456789", "Indian mobile"),
    ("+1 415 555 0100", "Indian mobile"),
    ("+91 12345 67890", "Indian mobile"),
    ("+91 98300 00000", "different from theirs"),
])
def test_a_number_we_cannot_use_is_refused(sarvam_phone, number, message):
    response = _save(child_phone=number)
    assert response.status_code == 422
    assert message in response.json()["detail"] and number not in response.json()["detail"]
    assert client.get("/api/setup").json()["child_phone"] == ""


def test_the_parents_number_cannot_become_the_saved_one(sarvam_phone):
    _save(child_phone=CHILD)
    assert _save(phone="9123456789").status_code == 422


def test_a_call_offers_the_transfer(backend, sarvam_phone):
    assert _call(sarvam_phone) == ("", "no")
    _save(child_phone=CHILD)
    assert _call(sarvam_phone) == (DIALLED, "yes")


def test_a_blocked_number_is_not_used(backend, sarvam_phone):
    _save(child_phone=CHILD)
    limits.block(limits.mac(DIALLED))
    assert _call(sarvam_phone) == ("", "no")


def test_transfers_are_limited_per_number_and_day(backend, sarvam_phone, clock, monkeypatch):
    monkeypatch.setattr(config, "TRANSFERS_PER_NUMBER", 2)
    _save(child_phone=CHILD)
    assert [_call(sarvam_phone)[1] for _ in range(3)] == ["yes", "yes", "no"]
    clock.tick(days=1)
    assert _call(sarvam_phone) == (DIALLED, "yes")


def test_a_call_that_was_not_placed_is_not_counted(sarvam_phone, monkeypatch):
    monkeypatch.setattr(config, "TRANSFERS_PER_NUMBER", 1)
    _save(child_phone=CHILD)
    good = sarvam_phone["response"]
    sarvam_phone["response"] = phone.httpx.ConnectError("down")
    call_id = _start()
    client.post(f"/api/calls/{call_id}/decline")
    sarvam_phone["response"] = good
    assert _call(sarvam_phone) == (DIALLED, "yes")


def test_the_number_is_never_logged_and_goes_with_the_account(backend, sarvam_phone, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG, logger="app")
    _save(child_phone=CHILD)
    _call(sarvam_phone)
    assert "9123456789" not in caplog.text.replace("-", "")
    assert store.current().get_record("ACCOUNT", ACCOUNT)["child_phone_masked"] == "+91 ****** 6789"
    monkeypatch.setattr(accounts, "_password_ok", lambda *_: True)
    accounts.delete("")
    assert store.current().get_family()["child_phone"] == ""


@pytest.mark.parametrize("variables", [None, {}, {"summary": "Ma was put through."}, {"outcome": "taken"}])
def test_missing_results_are_never_taken(sarvam_phone, variables):
    _save(child_phone=CHILD)
    call_id = _start()
    _hook(sarvam_phone, variables=variables, duration=1500)
    assert calls.detail(call_id)["outcome"] == "problem"


def test_a_long_talk_is_not_closed_as_no_result(sarvam_phone, clock):
    _save(child_phone=CHILD)
    call_id = _start()
    calls.phone_answered(phone.call_ref(ACCOUNT, call_id))
    clock.tick(seconds=config.PHONE_RESULT_TIMEOUT_SECONDS + config.PHONE_TALK_SECONDS + 60)
    calls.expire_unanswered()
    assert calls.detail(call_id)["status"] == "ringing"
    clock.tick(seconds=config.PHONE_TRANSFER_SECONDS)
    calls.expire_unanswered()
    assert calls.detail(call_id)["status"] == "unanswered"


def test_an_end_reason_we_do_not_know_is_only_named(sarvam_phone, caplog):
    caplog.set_level(logging.INFO)
    _start()
    _hook(sarvam_phone, variables=_said(), end_reason="CALL_TRANSFER", extra="secret words")
    assert "['end_reason', 'extra'] CALL_TRANSFER" in caplog.text and "secret words" not in caplog.text


def test_mcp_never_shows_the_number(sarvam_phone):
    _save(child_phone=CHILD)
    assert "91234" not in str(mcp.get_schedule(mcp.NoArguments()))
