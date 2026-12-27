"""The phone agent's "they picked up" signal. Both stores."""
import pytest

from app import calls, config, db, phone, store
from tests.test_accounts import NUMBER, User, anyone, both_stores  # noqa: F401
from tests.test_mcp import Agent
from tests.test_phone import _hook, _said, _sent, sarvam_phone  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401


def _rung(state, user=None) -> tuple[User, int, str]:
    user = user or User("asha")
    user.setup(phone=NUMBER)
    call_id = user.call().json()["call_id"]
    return user, call_id, _sent(state)["app_config"]["agent_variables"]["call_ref"]


def _answered(ref):
    return anyone.post("/api/phone/answered", json={"ref": ref})


def _expire(user) -> None:
    with store.as_account(user.id):
        calls.expire_unanswered()


def test_the_signal_marks_a_ringing_call_once(sarvam_phone, clock):  # noqa: F811
    asha, call_id, ref = _rung(sarvam_phone)
    token = _sent(sarvam_phone)["webhook_config"]["metadata"]["token"]
    assert token not in str(_sent(sarvam_phone)["app_config"]) and token not in ref
    assert asha.detail(call_id)["answered_at"] is None
    clock.tick(minutes=1)
    assert _answered(ref).json() == {"ok": True}
    clock.tick(minutes=1)
    assert _answered(ref).status_code == 200  # a repeat
    row = asha.detail(call_id)
    assert (row["status"], row["answered_at"]) == ("ringing", "2026-03-10 08:01:00")
    assert len(asha.events(call_id, "phone_answered")) == 1
    assert asha.client.get("/api/week").json()["calls"][0]["answered_at"] == row["answered_at"]
    assert asha.client.get("/api/metrics").json()["recent_calls"][0]["answered_at"] == row["answered_at"]
    trace = asha.client.get(f"/api/calls/{call_id}/trace").json()
    assert trace["call"]["answered_at"] == row["answered_at"]
    assert trace["diagnosis"]["verdict"] == "Answered 1 min ago, waiting for the result."
    _hook(sarvam_phone, variables=_said())
    assert asha.detail(call_id)["status"] == "done"
    assert asha.detail(call_id)["answered_at"] == row["answered_at"]


def test_the_ref_is_no_use_as_a_webhook_token(sarvam_phone):  # noqa: F811
    asha, call_id, ref = _rung(sarvam_phone)
    for token in (ref, ref.split(".")[2]):
        assert _hook(sarvam_phone, variables=_said(), token=token).status_code == 403
    assert asha.detail(call_id)["status"] == "ringing"


def test_a_forged_ref_is_refused(sarvam_phone):  # noqa: F811
    asha, call_id, ref = _rung(sarvam_phone)
    bela, _, other = _rung(sarvam_phone, User("bela"))
    account, number, signature = ref.split(".")
    forged = [
        f"{bela.id}.{number}.{signature}", f"{account}.{int(number) + 1}.{signature}",
        f"{account}.{number}.{other.split('.')[2]}", f"{account}.{number}.{'0' * 64}",
        f"{account}.0{number}.{signature}", f"{account}.{number}", f"{ref}.x", "a#b.1.x", "é.1.é", "",
        None, 5, ["x"],
    ]
    for bad in forged:
        assert _answered(bad).status_code == 403, bad
    for body in (b"", b"[]", b"not json", b"{}"):
        assert anyone.post("/api/phone/answered", content=body).status_code == 403, body
    assert anyone.post("/api/phone/answered", content=b"x" * 2000).status_code == 413
    assert asha.detail(call_id)["answered_at"] is None


def test_a_late_signal_changes_nothing(sarvam_phone):  # noqa: F811
    asha, call_id, ref = _rung(sarvam_phone)
    _hook(sarvam_phone, variables=_said())
    before = asha.detail(call_id)
    assert _answered(ref).json() == {"ok": True}
    assert asha.detail(call_id) == before and before["answered_at"] is None


def test_a_browser_call_is_never_marked():
    asha = User("asha")
    asha.setup()
    call_id = asha.call().json()["call_id"]
    assert _answered(phone.call_ref(asha.id, call_id)).status_code == 200
    assert asha.detail(call_id)["answered_at"] is None


@pytest.mark.parametrize("signal, seconds", [
    (False, config.PHONE_RESULT_TIMEOUT_SECONDS),
    (True, config.PHONE_RESULT_TIMEOUT_SECONDS + config.PHONE_TALK_SECONDS),
])
def test_expiry_counts_from_when_it_was_answered(sarvam_phone, clock, signal, seconds):  # noqa: F811
    asha, call_id, ref = _rung(sarvam_phone)
    if signal:
        clock.tick(seconds=60)  # it rang for a while first
        _answered(ref)
    clock.tick(seconds=seconds - 1)
    _expire(asha)
    assert asha.detail(call_id)["status"] == "ringing"
    clock.tick(seconds=1)
    _expire(asha)
    assert asha.detail(call_id)["status"] == "unanswered"


def test_the_agent_tool_says_they_are_on_the_call(sarvam_phone):  # noqa: F811
    asha = Agent("asha")
    _, _, ref = _rung(sarvam_phone, asha)
    assert asha.read("get_today")["calls"][0]["status"] == "ringing"
    _answered(ref)
    today = asha.read("get_today")
    assert today["calls"][0]["status"] == today["doses"][0]["status"] == "on the call now"


def test_an_older_database_gains_the_column():
    if config.STORE != "sqlite":
        return
    with db.connect() as conn:
        conn.execute("ALTER TABLE calls DROP COLUMN answered_at")
    db.init()
    with db.connect() as conn:
        assert "answered_at" in {row["name"] for row in conn.execute("PRAGMA table_info(calls)")}
