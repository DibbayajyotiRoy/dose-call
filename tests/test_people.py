"""Several people per account: nothing of one may show under another. Both stores."""
import json

import pytest
from fastapi import WebSocketDisconnect

from app import accounts, calls, config, db, notes, phone, scheduler, store
from tests.conftest import faked
from tests.test_accounts import (  # noqa: F401
    MEDICINE, NUMBER, PASSWORD, User, _together, anyone, both_stores, one_at_a_time,
)
from tests.test_mcp import Agent
from tests.test_phone import _hook, _said, _sent, sarvam_phone  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401

OTHER = "+91 98765 43210"
NOT_YOURS = {"detail": "That person is not in your list."}


def _body(name: str, medicine: str = "Zyxopril", phone_number: str = "", **extra) -> dict:
    return {
        "parent_name": name, "lang": "bn-IN", "child_name": "Riya", "phone": phone_number,
        "consent": True, "medicines": [MEDICINE | {"name": medicine}],
    } | extra


def _add(user: User, name: str, medicine: str = "Qualimet", phone_number: str = "", **extra) -> str:
    response = user.client.put("/api/setup?person=new", json=_body(name, medicine, phone_number, **extra))
    assert response.status_code == 200, response.text
    return response.json()["person"]


def _setup(user: User, person: str, body: dict) -> None:
    assert user.client.put(f"/api/setup?person={person}", json=body).status_code == 200


def _get(user: User, path: str) -> dict:
    response = user.client.get(path)
    assert response.status_code == 200, response.text
    return response.json()


def _people(user: User) -> list[dict]:
    return _get(user, "/api/people")["people"]


def _ring(user: User, person: str) -> int:
    response = user.client.post(f"/api/calls?person={person}")
    assert response.status_code == 200, response.text
    return response.json()["call_id"]


def _end(user: User, person: str, call_id: int, **changes) -> None:
    with store.as_account(accounts.space_of(user.id, person)):
        row = store.current().get_call(call_id)
        store.current().update_call(call_id, {"status": "done"} | changes, status=row["status"])


def _family() -> tuple[User, str]:
    """An account with Ma (slot 1) and Didi (slot 2)."""
    asha = User("asha")
    _setup(asha, "1", _body("Ma"))
    return asha, _add(asha, "Didi")


# --- an account from before ---------------------------------------------------------------

def test_an_account_without_people_works_as_it_did():
    assert "people" not in store.current().get_record("ACCOUNT", store.account_id())
    asha = User("asha")
    asha.setup()
    saved = _get(asha, "/api/setup")
    assert (saved["person"], saved["relation"], saved["parent_name"]) == ("1", "mother", "Ma")
    assert _get(asha, "/api/setup?person=1") == saved
    assert asha.client.get("/api/setup?person=2").json() == NOT_YOURS
    assert _get(asha, "/api/people") == {"max": 5, "people": [{
        "id": "1", "name": "Ma", "relation": "mother", "set_up": True, "live": False,
        "urgent": None, "today": None,
    }]}


@pytest.mark.parametrize("name, relation", [
    ("Maa", "mother"), ("Amma", "mother"), ("Appa", "father"), ("Dadiji", "grandmother"),
    ("Thakurda", "grandfather"), ("Dada ji", "grandfather"), ("Priya", "other"), ("Madhu", "other"),
])
def test_a_relation_never_said_comes_from_the_name_and_a_said_one_is_kept(name, relation):
    asha = User("asha")
    asha.setup(parent=name)
    assert _get(asha, "/api/setup")["relation"] == relation
    _setup(asha, "1", _body(name, relation="sister"))
    _setup(asha, "1", _body(name))  # not sent: kept
    assert _get(asha, "/api/setup")["relation"] == "sister"
    refused = asha.client.put("/api/setup", json=_body(name, relation="boss"))
    assert refused.status_code == 422


def test_an_older_database_gains_the_relation_column():
    if config.STORE != "sqlite":
        return
    with db.connect() as conn:
        conn.execute("ALTER TABLE families DROP COLUMN relation")
    db.init()
    with db.connect() as conn:
        assert "relation" in {row["name"] for row in conn.execute("PRAGMA table_info(families)")}


# --- isolation ------------------------------------------------------------------------------

def test_nothing_of_one_person_shows_under_another_or_another_account(monkeypatch):
    monkeypatch.setattr(notes, "_refusal", lambda text: "")
    monkeypatch.setattr(notes, "_translate", lambda text, lang: text)
    asha, didi = _family()
    assert didi == "2"
    assert asha.client.put("/api/note?person=2", json={"text": "Kwx-note"}).status_code == 200
    call_id = _ring(asha, didi)
    _end(asha, didi, call_id, outcome="problem", message="Didi-message", urgent=True)

    mine = ("Didi", "Qualimet", "Kwx-note", "Didi-message")
    bela = User("bela")
    bela.setup(parent="Nani")
    for path in ("/api/setup", "/api/week", "/api/week/summary", "/api/note", "/api/metrics",
                 "/api/parent/incoming"):
        for response in (asha.client.get(path), asha.client.get(f"{path}?person=1"),
                         bela.client.get(path)):
            assert response.status_code == 200, (path, response.text)
            assert not [word for word in mine if word in response.text], path
    assert "Didi-message" in asha.client.get("/api/week?person=2").text
    assert "Kwx-note" in asha.client.get("/api/note?person=2").text
    assert not [word for word in mine if word in bela.client.get("/api/people").text]

    for suffix in ("trace", "recording"):
        assert asha.client.get(f"/api/calls/{call_id}/{suffix}?person=1").status_code == 404
        assert bela.client.get(f"/api/calls/{call_id}/{suffix}").status_code == 404
    for suffix in ("decline", "hangup"):
        assert asha.client.post(f"/api/calls/{call_id}/{suffix}?person=1").status_code == 404

    ma, sis = _people(asha)
    assert (ma["name"], ma["urgent"], ma["today"]) == ("Ma", None, None)
    assert (sis["name"], sis["urgent"]["id"], sis["today"]) == ("Didi", call_id, "problem")


def test_another_accounts_person_is_not_found_anywhere():
    asha, didi = _family()
    bela = User("bela")
    for method, path in (
        ("GET", "/api/setup"), ("PUT", "/api/setup"), ("POST", "/api/calls"), ("GET", "/api/week"),
        ("GET", "/api/week/summary"), ("GET", "/api/note"), ("PUT", "/api/note"),
        ("GET", "/api/metrics"), ("GET", "/api/parent/incoming"), ("GET", "/api/calls/1/trace"),
    ):
        for person in (didi, "9", "new" if method != "PUT" or path != "/api/setup" else "x"):
            response = bela.client.request(method, f"{path}?person={person}", json=_body("X"))
            assert (response.status_code, response.json()) == (404, NOT_YOURS), (method, path, person)
    assert bela.client.delete(f"/api/people/{didi}").json() == NOT_YOURS
    with pytest.raises(WebSocketDisconnect) as closed:
        with anyone.websocket_connect(f"/api/calls/1/live?token={bela.token}&person={didi}") as socket:
            socket.receive_json()
    assert closed.value.code == 4404
    assert [one["name"] for one in _people(asha)] == ["Ma", "Didi"]


def test_urgent_clears_once_a_later_call_is_answered(clock):
    asha, didi = _family()
    first = _ring(asha, didi)
    _end(asha, didi, first, status="unanswered", outcome="unanswered", urgent=True)
    assert _people(asha)[1]["urgent"]["id"] == first
    clock.tick(minutes=1)
    assert _people(asha)[1]["live"] is False
    second = _ring(asha, didi)
    assert _people(asha)[1]["live"] is True and _people(asha)[1]["urgent"]["id"] == first
    _end(asha, didi, second, outcome="taken")
    assert (_people(asha)[1]["urgent"], _people(asha)[1]["today"]) == (None, "taken")


# --- adding and removing -------------------------------------------------------------------

def test_nothing_is_added_by_a_setup_that_is_refused():
    asha = User("asha")
    body = _body("Didi", phone_number=NUMBER) | {"consent": False}
    assert asha.client.put("/api/setup?person=new", json=body).status_code == 422
    assert len(_people(asha)) == 1


def test_five_people_at_most_even_when_two_are_added_at_once(one_at_a_time):  # noqa: F811
    asha = User("asha")
    assert [_add(asha, f"P{n}") for n in (2, 3, 4)] == ["2", "3", "4"]
    both = _together(*[
        lambda name=name: asha.client.put("/api/setup?person=new", json=_body(name))
        for name in ("Eve", "Fay")
    ])
    assert sorted(response.status_code for response in both) == [200, 409]
    refused = next(response for response in both if response.status_code == 409)
    assert refused.json() == {"detail": "You can add up to 5 people."}
    assert [one["id"] for one in _people(asha)] == ["1", "2", "3", "4", "5"]


def test_two_added_at_once_get_their_own_slots(one_at_a_time):  # noqa: F811
    asha = User("asha")
    both = _together(*[
        lambda name=name: asha.client.put("/api/setup?person=new", json=_body(name))
        for name in ("Eve", "Fay")
    ])
    assert sorted(response.json()["person"] for response in both) == ["2", "3"]
    assert sorted(one["name"] for one in _people(asha)) == ["Eve", "Fay", "Ma"]


def test_removing_the_first_person_leaves_the_others():
    asha, didi = _family()
    assert asha.client.delete("/api/people/1").status_code == 204
    assert _get(asha, "/api/setup")["parent_name"] == "Didi"  # no ?person=: the first left
    assert asha.client.get("/api/setup?person=1").json() == NOT_YOURS
    refused = asha.client.delete(f"/api/people/{didi}")
    assert (refused.status_code, refused.json()) == (409, {"detail": "You need at least one person."})
    assert _add(asha, "Nani") == "1"


def test_a_person_on_a_call_is_not_removed():
    asha, didi = _family()
    call_id = _ring(asha, didi)
    refused = asha.client.delete(f"/api/people/{didi}")
    assert (refused.status_code, refused.json()) == (409, {"detail": "Wait for the call to end."})
    _end(asha, didi, call_id)
    assert asha.client.delete(f"/api/people/{didi}").status_code == 204


def test_nothing_late_from_a_removed_person_touches_the_next_one(sarvam_phone, monkeypatch):  # noqa: F811
    monkeypatch.setattr(notes, "_refusal", lambda text: "")
    monkeypatch.setattr(notes, "_translate", lambda text, lang: text)
    asha = User("asha")
    asha.setup(phone=NUMBER)
    didi = _add(asha, "Didi", phone_number=OTHER)
    asha.client.put(f"/api/note?person={didi}", json={"text": "Kwx-note"})
    old = _ring(asha, didi)
    sent = _sent(sarvam_phone)
    ref = sent["app_config"]["agent_variables"]["call_ref"]
    assert sent["webhook_config"]["metadata"]["account"] == f"{asha.id}-2"
    assert _hook(sarvam_phone, variables=_said()).status_code == 200
    assert asha.client.delete(f"/api/people/{didi}").status_code == 204

    assert _add(asha, "Nani", phone_number=OTHER) == didi  # the same slot
    assert _get(asha, f"/api/week?person={didi}") == {"calls": []}
    assert _get(asha, f"/api/note?person={didi}") == {"note": None}
    new = _ring(asha, didi)
    assert new != old  # an id is never used twice
    before = _get(asha, f"/api/calls/{new}/trace?person={didi}")["call"]
    assert _hook_of(sent).status_code == 403
    assert anyone.post("/api/phone/answered", json={"ref": ref}).status_code == 200  # ignored
    assert _get(asha, f"/api/calls/{new}/trace?person={didi}")["call"] == before


def _hook_of(sent: dict):
    """The webhook of an earlier call, arriving late."""
    config_sent = sent["webhook_config"]
    payload = {"status": "connected", "webhook_config": config_sent, "final_agent_variables": _said()}
    return anyone.post(f"/api/phone/webhook?token={config_sent['metadata']['token']}", json=payload)


def test_deleting_the_account_removes_every_persons_data(sarvam_phone, monkeypatch):  # noqa: F811
    monkeypatch.setattr(notes, "_refusal", lambda text: "")
    monkeypatch.setattr(notes, "_translate", lambda text, lang: text)
    asha = _family()[0]
    didi = _add(asha, "Auntie", phone_number=OTHER)
    space = f"{asha.id}-{didi}"
    asha.client.put(f"/api/note?person={didi}", json={"text": "Kwx-note"})
    call_id = _ring(asha, didi)
    store.current().add_record("SUMMARY", space, {"hash": "h", "summary": "s"})
    # a session on the second person deletes all the same
    deleted = asha.client.request("DELETE", f"/api/me?person={didi}", json={"password": PASSWORD})
    assert deleted.status_code == 200
    with store.as_account(space):
        mine = store.current()
        assert mine.get_call(call_id) is None and mine.get_medicines() == []
        assert mine.recent_events(10) == [] and notes.view() == {"note": None}
        assert mine.get_record("SUMMARY", space) is None
    assert store.current().get_record("ACCOUNT", asha.id) is None


# --- the scheduler, limits and a shared telephone ------------------------------------------

def test_the_scheduler_rings_every_person(clock):
    asha, didi = _family()
    clock.tick(minutes=1)
    clock.set(2026, 3, 11, 8, 0)
    scheduler.tick_all(clock.now)
    for person, name in (("1", "Ma"), (didi, "Didi")):
        assert _get(asha, f"/api/parent/incoming?person={person}")["call"]["parent_name"] == name


def test_abandoned_calls_of_every_person_are_closed_at_startup():
    asha, didi = _family()
    _ring(asha, didi)
    accounts.each(calls.close_abandoned)
    assert _get(asha, f"/api/week?person={didi}")["calls"][0]["status"] == "unanswered"


def test_the_phone_limit_is_shared_by_an_accounts_people(sarvam_phone, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "PHONE_CALLS_PER_ACCOUNT", 1)
    asha = User("asha")
    asha.setup(phone=NUMBER)
    didi = _add(asha, "Didi", phone_number=OTHER)
    _end(asha, "1", _ring(asha, "1"))
    refused = asha.client.post(f"/api/calls?person={didi}")
    assert refused.status_code == 429 and "today's phone calls" in refused.json()["detail"]
    assert _get(asha, f"/api/me?person={didi}")["phone_calls_left_today"] == 0


def test_a_shared_telephone_is_never_rung_twice_at_once(sarvam_phone, clock):  # noqa: F811
    asha = User("asha")
    asha.setup(phone=NUMBER)
    didi = _add(asha, "Didi", phone_number=NUMBER.replace("-", ""))
    first = _ring(asha, "1")
    busy = asha.client.post(f"/api/calls?person={didi}")
    assert (busy.status_code, busy.json()) == (409, {"detail": calls.PHONE_BUSY})
    scheduled = accounts.space_of(asha.id, didi)
    with store.as_account(scheduled):
        scheduler._ring("08:00", [calls.to_item(MEDICINE)], "2026-03-10")  # not raised: tried again
        assert store.current().open_calls() == [] and not calls.has_call("2026-03-10", "08:00")
    assert len(sarvam_phone["requests"]) == 1
    _end(asha, "1", first)
    clock.tick(minutes=1)
    with store.as_account(scheduled):
        scheduler._ring("08:00", [calls.to_item(MEDICINE)], "2026-03-10")
        assert store.current().open_calls()[0]["channel"] == "phone"
    assert len(sarvam_phone["requests"]) == 2


def test_two_calls_to_a_shared_telephone_at_once_ring_once(sarvam_phone, one_at_a_time):  # noqa: F811
    asha = User("asha")
    asha.setup(phone=NUMBER)
    _add(asha, "Didi", phone_number=NUMBER)
    both = _together(*[lambda p=p: asha.client.post(f"/api/calls?person={p}") for p in ("1", "2")])
    assert 200 in [response.status_code for response in both]
    assert sorted(response.status_code for response in both) == [200, 409]
    assert len(sarvam_phone["requests"]) == 1


# --- the agent tools ------------------------------------------------------------------------

def test_tools_read_everyone_and_never_guess_whom_to_change():
    asha = Agent("asha")
    asha.setup()
    alone = asha.read("get_schedule")
    assert "person" not in alone and "people" not in alone
    assert asha.read("get_week") == {"calls": []}
    assert asha.read("get_today", person="ma")["doses"]
    didi = _add(asha, "Didi")

    assert [one["name"] for one in asha.read("get_people")["people"]] == ["Ma", "Didi"]
    for tool in ("get_today", "get_week", "get_schedule"):
        assert [one["person"] for one in asha.read(tool)["people"]] == ["Ma", "Didi"]
    assert asha.read("get_schedule", person="Didi")["medicines"][0]["name"] == "Qualimet"
    assert asha.read("get_schedule", person=didi)["person"] == "Didi"

    for tool, arguments in (
        ("call_parent_now", {}), ("leave_note", {"text": "hi"}),
        ("set_medicine_times", {"medicine": "Zyxopril", "times": ["21:00"]}),
    ):
        failed, text = asha.tool(tool, **arguments)
        assert failed and "Ma (id 1), Didi (id 2)" in text, tool
    assert asha.read("get_week", person="Didi")["calls"] == []  # nothing rang
    asha.read("set_medicine_times", person="didi", medicine="Qualimet", times=["21:00"])
    asha.read("call_parent_now", person="Didi")
    assert asha.read("get_week", person="Ma")["calls"] == []
    assert len(asha.read("get_week", person="Didi")["calls"]) == 1
    assert asha.read("get_schedule", person="Ma")["medicines"][0]["times"] == ["08:00"]

    failed, text = asha.tool("get_week", person="Kamala")
    assert failed and "No one has" in text
    bela = Agent("bela")
    bela.setup(parent="Nani")
    failed, text = bela.tool("get_week", person="Didi")
    assert failed and "Qualimet" not in text and "Didi" not in text


def test_tools_work_when_the_first_slot_is_gone():
    asha = Agent("asha")
    asha.setup()
    _add(asha, "Didi")
    assert asha.client.delete("/api/people/1").status_code == 204
    assert asha.read("get_schedule")["parent_name"] == "Didi"
    asha.read("call_parent_now")
    assert len(asha.read("get_week")["calls"]) == 1


def test_the_usage_page_counts_people_and_names_none(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_KEY", "k")
    asha = User("asha")
    asha.setup()
    _add(asha, "Didi", relation="sister")
    text = anyone.get("/api/admin/usage", headers={"X-Admin-Key": "k"}).text
    row = next(row for row in json.loads(text)["accounts"] if row["username"] == "asha")
    assert row["people"] == 2
    assert not [word for word in ("Didi", "sister", "Qualimet") if word in text]
