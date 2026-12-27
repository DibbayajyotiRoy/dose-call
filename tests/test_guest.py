""""Try a sample family": made with no sign-up, rings no telephone, gone in a day. Both stores."""
from datetime import datetime

import pytest

from app import accounts, calls, config, sarvam, scheduler, store
from tests.test_accounts import (  # noqa: F401
    MEDICINE, NUMBER, PASSWORD, User, anyone, both_stores,
)
from tests.test_phone import sarvam_phone  # noqa: F401  (fixture: phone calls on, Sarvam faked)
from tests.test_store import backend, dynamodb  # noqa: F401

SIGN_UP = {"detail": "Sign up to call a real phone."}


@pytest.fixture(autouse=True)
def midday(both_stores, clock, monkeypatch):  # noqa: F811
    """14:30 on a Tuesday, and any model call fails the test."""
    clock.set(2026, 3, 10, 14, 30)

    def no_model(*args, **kwargs):
        raise AssertionError("a model was asked")

    monkeypatch.setattr(sarvam, "chat", no_model)
    monkeypatch.setattr(sarvam, "decide", no_model)


class Guest(User):
    """A sample family, talked to through the API."""

    def __init__(self):
        response = anyone.post("/api/guest", json={"tz": "Asia/Calcutta", "from": "demo"})
        assert response.status_code == 201, response.text
        self.token, self.username = response.json()["token"], response.json()["username"]
        self.auth = {"Authorization": f"Bearer {self.token}"}
        self.client = type(anyone)(anyone.app, raise_server_exceptions=False, headers=self.auth)
        self.id = accounts.resolve(self.token)

    def get(self, path: str) -> dict:
        response = self.client.get(path)
        assert response.status_code == 200, response.text
        return response.json()


def _records(kind: str) -> dict:
    return dict(store.current().records(kind))


def _left_of(guest: Guest) -> list:
    """Everything the store still holds for a sample family."""
    found = [kind for kind in ("ACCOUNT", "SUMMARY") for key in _records(kind) if key.startswith(guest.id)]
    found += [name for name in _records("USER") if name == guest.username]
    found += [row for row in _records("SESSION").values() if row["account"] == guest.id]
    found += [row for row in _records("AGENTKEY").values() if row["account"] == guest.id]
    for slot in map(str, range(1, accounts.MAX_PEOPLE + 1)):
        with store.as_account(accounts.space_of(guest.id, slot)):
            backend = store.current()
            found += backend.get_medicines() + backend.calls_since("") + backend.recent_events(9)
            found += [backend.get_family()["setup_saved_at"]] * bool(backend.get_family()["setup_saved_at"])
    return found


def test_a_sample_family_has_a_week_already_in_it():
    guest = Guest()
    assert guest.username.startswith("guest_") and len(guest.username) == 22
    assert guest.get("/api/me")["guest"] is True
    people = guest.get("/api/people")["people"]
    assert [(one["id"], one["name"], one["relation"], one["urgent"], one["today"]) for one in people] == [
        ("1", "Ma", "mother", None, "taken"), ("2", "Baba", "father", None, "taken"),
    ]
    for person, lang, times in (("1", "hi-IN", ["09:00", "14:00", "21:00"]), ("2", "en-IN", ["08:00", "20:00"])):
        setup = guest.get(f"/api/setup?person={person}")
        assert (setup["lang"], setup["child_name"], setup["phone"], setup["child_phone"]) == (lang, "Riya", "", "")
        assert [medicine["times"][0] for medicine in setup["medicines"]] == times
        week = guest.get(f"/api/week?person={person}")["calls"]
        assert len({call["date"] for call in week}) == 6
        for call in week:
            assert datetime.fromisoformat(call["created_at"]) < config.now()
            assert (call["channel"], call["urgent"] or False, call["has_recording"]) == ("browser", False, False)
            assert call["status"] in ("done", "unanswered") and call["callback_at"] is None
            trace = guest.get(f"/api/calls/{call['id']}/trace?person={person}")
            assert "Nothing was recorded" not in trace["diagnosis"]["verdict"]
            if call["status"] == "done":
                assert "AI" in trace["call"]["transcript"][0]["text"]
        today = [call["dose_time"] for call in week if call["date"] == "2026-03-10"]
        assert sorted(today) == [at for at in times if at < "14:30"]
        assert len(guest.get(f"/api/week/summary?person={person}")["summary"]) <= 320  # no model: see midday
    ma = [call["outcome"] for call in guest.get("/api/week")["calls"]]
    assert {"taken", "not_yet", "unanswered", "problem"} <= set(ma) and ma.count("taken") > len(ma) / 2
    assert "Monday morning" in guest.get("/api/week/summary")["summary"]
    # the line is free: "Call Ma" works, in the browser
    assert guest.get("/api/parent/incoming")["call"] is None
    assert guest.call().status_code == 200
    assert guest.get("/api/parent/incoming")["call"]["parent_name"] == "Ma"


def test_nobody_can_log_in_to_a_sample_family_or_be_shown_one():
    guest, other = Guest(), Guest()
    assert guest.username != other.username and guest.id != other.id
    for password in ("", " ", PASSWORD):
        response = anyone.post("/api/login", json={"username": guest.username, "password": password})
        assert response.status_code == 401
    assert guest.client.request("DELETE", "/api/me", json={"password": ""}).status_code == 403
    assert guest.client.get("/api/week").json()["calls"]


def test_a_guest_cannot_save_a_telephone_number(sarvam_phone):  # noqa: F811
    guest = Guest()
    saved = guest.get("/api/setup")
    body = saved | {"consent": True}
    for change in ({"phone": NUMBER}, {"child_phone": NUMBER}):
        for path in ("/api/setup", "/api/setup?person=2", "/api/setup?person=new"):
            refused = guest.client.put(path, json=body | change)
            assert (refused.status_code, refused.json()) == (403, SIGN_UP), path
    assert guest.client.put("/api/setup", json=body).status_code == 200  # without one it saves
    assert len(guest.get("/api/people")["people"]) == 2
    assert guest.get("/api/setup")["phone"] == ""


def test_a_guest_never_dials_whatever_is_stored(sarvam_phone, clock):  # noqa: F811
    guest = Guest()
    with store.as_account(guest.id):
        family = calls.family()
        store.current().save_setup(
            family | {"phone": NUMBER, "child_phone": "+91 98765 43210"}, store.current().get_medicines(), None,
        )
    assert guest.call().status_code == 200
    key = guest.client.post("/api/agent-key").json()["key"]
    with store.as_account(guest.id):
        assert calls.ringing()["channel"] == "browser"
        calls.hang_up(calls.ringing()["id"])
    asked = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "call_parent_now", "arguments": {"person": "Ma"}}}
    answer = anyone.post("/mcp", json=asked, headers={"Authorization": f"Bearer {key}"}).json()
    assert "the browser page" in answer["result"]["content"][0]["text"], answer
    with store.as_account(guest.id):
        assert calls.ringing()["channel"] == "browser"
    assert sarvam_phone["requests"] == []


def test_the_scheduler_starts_no_call_for_a_guest(clock):
    guest = Guest()
    with store.as_account(guest.id):
        before = len(calls.week())
        row = store.current().calls_since("2026-03-10")[0]
        store.current().update_call(row["id"], {"callback_at": "2026-03-10 14:35:00"})
    for at in ((2026, 3, 10, 14, 35), (2026, 3, 10, 21, 0), (2026, 3, 11, 9, 0)):
        clock.set(*at)
        scheduler.tick_all(config.now())
    with store.as_account(guest.id):
        assert len(calls.week()) == before and calls.ringing() is None
    assert guest.call().status_code == 200  # a tapped one still rings, and still expires
    clock.tick(minutes=5)
    scheduler.tick_all(config.now())
    with store.as_account(guest.id):
        assert calls.ringing() is None


def test_a_guest_has_few_calls_and_prescriptions(monkeypatch):
    monkeypatch.setattr(sarvam, "extract_prescription", lambda data, name: [])
    guest = Guest()
    for _ in range(config.GUEST_BROWSER_CALLS):
        response = guest.call()
        assert response.status_code == 200
        guest.end(response.json()["call_id"])
    assert guest.call().status_code == 429
    photo = {"file": ("p.png", b"x", "image/png")}
    codes = [guest.client.post("/api/prescription", files=photo).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


@pytest.mark.parametrize("setting", ["GUESTS_PER_ADDRESS", "GUESTS_PER_DAY"])
def test_only_so_many_sample_families_a_day(monkeypatch, setting):
    monkeypatch.setattr(config, setting, 2)
    Guest(), Guest()
    refused = anyone.post("/api/guest", json={})
    assert (refused.status_code, refused.json()) == (
        429, {"detail": "No more sample families today. Please sign up instead."},
    )
    assert len([name for name in _records("USER") if name.startswith("guest_")]) == 2


def test_the_default_limits():
    assert (config.GUESTS_PER_ADDRESS, config.GUESTS_PER_DAY) == (10, 200)
    assert (config.GUEST_BROWSER_CALLS, config.GUEST_PRESCRIPTIONS) == (5, 3)


def test_logout_deletes_a_sample_family_and_nothing_else():
    asha, guest, other = User("asha"), Guest(), Guest()
    asha.setup()
    guest.client.post("/api/agent-key")
    assert guest.client.post("/api/logout").status_code == 200
    assert _left_of(guest) == []
    assert guest.client.get("/api/me").status_code == 401
    assert other.get("/api/week")["calls"]
    asha.client.post("/api/logout")
    assert asha.id in _records("ACCOUNT")


def test_sample_families_go_after_a_day_a_few_at_a_time_and_only_they(clock, monkeypatch):
    monkeypatch.setattr(config, "GUEST_DELETES_PER_TICK", 2)
    asha = User("guest_asha")  # a name proves nothing
    asha.setup()
    guests = [Guest() for _ in range(3)]
    guests[0].client.post("/api/agent-key")
    clock.tick(hours=23, minutes=59)
    young = Guest()
    scheduler.tick_all(config.now())
    assert all(guest.id in _records("ACCOUNT") for guest in guests)
    clock.tick(minutes=1)
    scheduler.tick_all(config.now())
    assert len([guest for guest in guests if guest.id in _records("ACCOUNT")]) == 1
    scheduler.tick_all(config.now())
    assert [_left_of(guest) for guest in guests] == [[], [], []]
    clock.set(2027, 1, 1)
    scheduler.tick_all(config.now())
    assert set(_records("ACCOUNT")) - {"a" * 32} == {asha.id}
    with store.as_account(asha.id):
        assert store.current().get_medicines()
    accounts.remove_guest(asha.id)  # asked outright, still not
    assert asha.id in _records("ACCOUNT") and young.id not in _records("ACCOUNT")


def test_the_usage_page_counts_guests_apart(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_KEY", "owner-key")
    User("asha")
    guest = Guest()
    report = anyone.get("/api/admin/usage", headers={"X-Admin-Key": "owner-key"}).json()
    assert (report["totals"]["accounts"], report["totals"]["guests"]) == (2, 1)  # asha and the tester
    assert {row["username"]: row["guest"] for row in report["accounts"]} == {
        "tester": False, "asha": False, guest.username: True,
    }
    assert [row["action"] for row in report["recent"] if row["username"] == guest.username] == ["tried_sample"]


def test_a_guest_is_not_promised_a_call_back(monkeypatch):
    asked = []
    monkeypatch.setattr(calls, "_active", lambda _: ({"items": [], "transcript": []}, calls.family()))
    monkeypatch.setattr(calls.conversation, "reply", lambda *_, **given: asked.append(
        given["callback_allowed"]) or {"done": False, "outcome": None})
    for account in (Guest().id, User("asha").id):
        with store.as_account(account):
            calls.think(1, "Not yet.")
    assert asked == [False, True]
