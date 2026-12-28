"""Stopping the scheduled calls to one person. Both stores."""
import re

import pytest

from app import api, config, scheduler, store
from tests.conftest import faked  # noqa: F401
from tests.test_accounts import NUMBER, User, anyone, both_stores, one_at_a_time  # noqa: F401
from tests.test_people import OTHER, _add, _get
from tests.test_phone import sarvam_phone  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401


def _stop(user, days, person="1"):
    return user.client.put(f"/api/stop?person={person}", json={"days": days})


def _rung(user, clock, month, day, hour=8, minute=0, person="1") -> int:
    """How many calls that person has had once the scheduler has run then."""
    clock.set(2026, month, day, hour, minute)
    scheduler.tick_all(clock.now)
    with store.as_account(user.id if person == "1" else f"{user.id}-{person}"):
        for call in store.current().open_calls():
            store.current().update_call(call["id"], {"status": "done"}, status="ringing")
        return len(store.current().recent_calls(50))


@pytest.fixture
def asha(sarvam_phone, clock):  # noqa: F811
    clock.set(2026, 3, 10, 7, 0)
    user = User("asha")
    user.setup(phone=NUMBER)  # one medicine at 08:00
    return user


@pytest.mark.parametrize("days, until, quiet, back", [
    (1, "2026-03-11", [10], 11), (7, "2026-03-17", [10, 13, 16], 17),
])
def test_stopped_for_a_while(asha, clock, days, until, quiet, back):
    assert _stop(asha, days).json() == {"stopped": {"until": until}}
    assert _get(asha, "/api/setup")["stopped"] == {"until": until}
    for day in quiet:
        assert _rung(asha, clock, 3, day) == 0
    assert _rung(asha, clock, 3, back) == 1
    assert _get(asha, "/api/setup")["stopped"] is None


def test_stopped_until_started_again(asha, clock):
    assert _stop(asha, None).json() == {"stopped": {"until": None}}
    assert _rung(asha, clock, 3, 12) == _rung(asha, clock, 3, 20) == 0
    clock.set(2026, 3, 21, 8, 5)
    assert asha.client.delete("/api/stop").json() == {"stopped": None}
    assert _rung(asha, clock, 3, 21, 8, 6) == 0  # the 08:00 one is not made up for
    assert _rung(asha, clock, 3, 22) == 1


def test_only_that_person_is_stopped(asha, clock):
    didi = _add(asha, "Didi", phone_number=OTHER)
    _stop(asha, None)
    assert _get(asha, f"/api/setup?person={didi}")["stopped"] is None
    assert (_rung(asha, clock, 3, 11), _rung(asha, clock, 3, 11, person=didi)) == (0, 1)


def test_saving_the_schedule_does_not_start_calls(asha):
    _stop(asha, None)
    asha.setup(phone=NUMBER)
    assert _get(asha, "/api/setup")["stopped"] == {"until": None}


def test_call_now_still_works_and_keeps_its_promise(asha, clock):
    def promise(created: str) -> int:
        with store.as_account(asha.id):
            call_id = asha.call().json()["call_id"]
            store.current().update_call(
                call_id, {"status": "done", "outcome": "not_yet", "callback_at": f"2026-03-10 {created}"},
                status="ringing")
        return call_id
    promise("09:00:00")
    clock.set(2026, 3, 10, 7, 30)
    _stop(asha, 1)
    assert _rung(asha, clock, 3, 10, 9, 0) == 1  # promised before the stop: not kept
    promise("09:40:00")
    assert _rung(asha, clock, 3, 10, 9, 40) == 3  # promised after it, in a call they asked for


@pytest.mark.parametrize("days", [0, -1, 31, "x"])
def test_bad_lengths_are_refused(asha, days):
    assert _stop(asha, days).status_code == 422


def test_a_deleted_person_leaves_no_stop(asha):
    didi = _add(asha, "Didi", phone_number=OTHER)
    _stop(asha, None, didi)
    assert asha.client.delete(f"/api/people/{didi}").status_code == 204
    assert _get(asha, f"/api/setup?person={_add(asha, 'Mashi')}")["stopped"] is None
    assert [key for key, _ in store.current().records("STOP")] == []


def test_the_site_names_the_person_in_every_request_about_one():
    """Left out of PER_PERSON, a request silently acts on the account's first person."""
    source = (config.ROOT / "web/src/api.ts").read_text()
    per_person = re.search(r"PER_PERSON = /(.+)/$", source, re.M).group(1).replace(r"\/", "/")
    whole_account = ("/api/health", "/api/languages", "/api/prescription", "/api/people", "/api/phone/")
    missing = [
        route.path for route in api.router.routes
        if not route.path.startswith(whole_account) and not re.search(per_person, route.path)
    ]
    assert len(api.router.routes) > 15 and missing == []
