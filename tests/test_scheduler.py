"""Scheduler ticks with a chosen clock; nothing sleeps."""
import json

import pytest

from app import calls, config, db, scheduler, store
from tests.conftest import ACCOUNT


def _prescribe(*times: str) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO medicines (account_id, name, dose, purpose, times) "
            "VALUES (?, 'Metformin', '500 mg', 'sugar', ?)",
            (ACCOUNT, json.dumps(times)),
        )


def _tick(clock) -> None:
    scheduler.tick(clock.now)


def test_one_call_per_due_dose(clock):
    _prescribe("08:00")
    _tick(clock)
    _tick(clock)
    calls.decline(calls.ringing()["id"])
    _tick(clock)  # same dose, call already made
    [call] = calls.week()
    assert (call["medicines"], call["date"], call["dose_time"]) == ("Metformin 500 mg", "2026-03-10", "08:00")


def test_dose_due_on_a_busy_line_rings_when_it_frees(ring, clock):
    first = ring("00:00")
    _prescribe("08:00")
    _tick(clock)
    assert [call["id"] for call in calls.week()] == [first]
    clock.tick(minutes=config.CATCH_UP_MINUTES)  # the first call expires, the dose is still recent
    _tick(clock)
    assert calls.ringing()["dose_time"] == "08:00"


def test_no_catch_up_past_the_window(clock):
    _prescribe("08:00")
    clock.tick(minutes=config.CATCH_UP_MINUTES + 1)
    _tick(clock)
    assert calls.week() == []


def test_catch_up_across_midnight_keeps_the_due_date(clock):
    _prescribe("23:58")
    clock.set(2026, 3, 11, 0, 3)
    _tick(clock)
    [call] = calls.week()
    assert (call["date"], call["dose_time"]) == ("2026-03-10", "23:58")


def _not_yet(call_id: int) -> None:
    calls.answer(call_id)
    calls.commit(call_id, "haan", calls.think(call_id, "haan"))


def test_callbacks_ring_as_often_as_agreed(agent, ring, clock):
    agent.update(outcome="not_yet", callback_minutes=30)
    _not_yet(ring())
    _tick(clock)
    assert calls.ringing() is None  # not due yet

    for _ in range(2):  # a call back may promise another one
        clock.tick(minutes=30)
        _tick(clock)
        call = calls.ringing()
        assert (call["dose_time"], call["items"][0]["name"]) == ("08:00", "Amlodipine")
        _not_yet(call["id"])
    assert len(calls.week()) == 3


def test_stale_callback_is_ignored(agent, ring, clock):
    agent.update(outcome="not_yet", callback_minutes=30)
    _not_yet(ring())
    clock.tick(minutes=30 + config.CALLBACK_MAX_AGE_MINUTES + 1)
    _tick(clock)
    assert calls.ringing() is None


def test_callback_after_midnight_keeps_the_dose_date(agent, ring, clock):
    agent.update(outcome="not_yet", callback_minutes=30)
    clock.set(2026, 3, 10, 23, 50)
    _not_yet(ring("23:50"))
    clock.tick(minutes=30)
    _tick(clock)
    assert calls.ringing()["date"] == "2026-03-10"


def test_a_call_back_due_with_the_next_dose_waits_its_turn(agent, ring, clock):
    agent.update(outcome="not_yet", callback_minutes=30)
    _not_yet(ring())
    _prescribe("08:30")
    clock.tick(minutes=30)
    _tick(clock)
    dose = calls.ringing()
    assert dose["dose_time"] == "08:30"
    _tick(clock)  # the line is busy: the call back must stay booked, not be used up
    assert len(calls.week()) == 2
    calls.decline(dose["id"])
    _tick(clock)
    assert calls.ringing()["dose_time"] == "08:00"
    calls.decline(calls.ringing()["id"])
    _tick(clock)
    assert len(calls.week()) == 3


def test_a_dose_due_before_the_schedule_was_saved_is_not_rung(clock):
    clock.set(2026, 3, 10, 8, 5)
    medicine = {"name": "Metformin", "dose": "500 mg", "purpose": "sugar", "times": ["08:00"], "notes": ""}
    family = {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": ""}
    store.current().save_setup(family, [medicine], "2026-03-10 08:05:00")
    _tick(clock)
    assert calls.week() == []
