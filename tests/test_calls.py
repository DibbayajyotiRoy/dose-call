"""Call lifecycle, with Sarvam faked and the clock controlled."""
from concurrent.futures import Future

import pytest

from app import calls, config, conversation, db, metrics, sarvam, sarvam_stream, store


def _fail(*args, **kwargs):
    raise sarvam.SarvamError("Sarvam failed.")


def _inline(work, *args):
    """Stands in for the background thread: runs at once."""
    future = Future()
    try:
        future.set_result(work(*args))
    except Exception as error:
        future.set_exception(error)
    return future


def _active(ring) -> int:
    call_id = ring()
    calls.answer(call_id)
    return call_id


def test_full_call(agent, ring, say):
    call_id = _active(ring)
    agent.update(done=False)
    say(call_id, "")  # silence still gets a reply
    agent.update(done=True)
    say(call_id)

    call = calls.detail(call_id)
    assert (call["status"], call["outcome"], call["message"]) == ("done", "taken", "Ma: taken")
    assert (call["medicines"], call["callback_at"]) == ("Amlodipine 5 mg", None)
    assert [line["role"] for line in call["transcript"]] == ["agent", "parent", "agent", "parent", "agent"]
    timed = [event["step"] for event in metrics.events(call_id) if event["step"] not in metrics.MILESTONES]
    assert timed == ["opening_llm", "tts"]


def test_thinking_saves_nothing(agent, ring):
    call_id = _active(ring)
    before = calls.detail(call_id)
    assert calls.think(call_id, "haan")["done"] is True
    assert calls.detail(call_id) == before


def test_wrong_state_and_unknown_call(agent, ring):
    call_id = ring()
    with pytest.raises(calls.WrongState):
        calls.think(call_id, "haan")  # not answered yet
    calls.answer(call_id)
    for action in (calls.answer, calls.decline):
        with pytest.raises(calls.WrongState):
            action(call_id)
    with pytest.raises(calls.WrongState):
        ring()  # the line is busy
    for action in (calls.answer, calls.decline, calls.hang_up, calls.detail):
        with pytest.raises(calls.UnknownCall):
            action(999)


def test_decline(ring):
    call_id = ring()
    calls.decline(call_id)
    call = calls.detail(call_id)
    assert call["status"] == call["outcome"] == "unanswered"
    assert call["message"] == "Ma didn't answer the 08:00 call."


def test_ring_timeout(ring, clock):
    ring()
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS - 1)
    calls.expire_unanswered()
    assert calls.ringing()
    clock.tick(seconds=1)
    calls.expire_unanswered()
    assert calls.ringing() is None
    assert calls.week()[0]["message"] == "Ma didn't answer the 08:00 call."


def test_active_timeout_measures_from_last_activity(agent, ring, clock, say):
    call_id = ring()
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS - 1)
    calls.answer(call_id)
    agent.update(done=False)
    clock.tick(seconds=config.ACTIVE_TIMEOUT_SECONDS - 1)
    say(call_id)
    clock.tick(seconds=config.ACTIVE_TIMEOUT_SECONDS - 1)
    calls.expire_unanswered()
    assert calls.detail(call_id)["status"] == "active"
    clock.tick(seconds=1)
    calls.expire_unanswered()
    assert calls.detail(call_id)["message"] == "Ma didn't finish the 08:00 call."


def test_slow_turn_is_not_expired_mid_turn(agent, ring, clock, monkeypatch, say):
    call_id = _active(ring)
    clock.tick(seconds=config.ACTIVE_TIMEOUT_SECONDS - 1)
    reply = conversation.reply

    def slow(*args, **kwargs):
        clock.tick(seconds=30)
        calls.expire_unanswered()  # the scheduler runs while we wait for Sarvam
        return reply(*args, **kwargs)

    monkeypatch.setattr(conversation, "reply", slow)
    say(call_id)
    assert calls.detail(call_id)["outcome"] == "taken"


def test_failure_on_answer_keeps_ringing(agent, ring, monkeypatch):
    monkeypatch.setattr(sarvam_stream, "tts_pcm", _fail)
    call_id = ring()
    with pytest.raises(sarvam.SarvamError):
        calls.answer(call_id)
    assert calls.ringing()["id"] == call_id


def test_opening_is_prepared_while_ringing(agent, ring, monkeypatch):
    spoken = []
    monkeypatch.setattr(calls, "_in_background", _inline)
    monkeypatch.setattr(sarvam_stream, "tts_pcm", lambda text, lang: spoken.append(text) or b"pcm!")
    call_id = ring()
    assert spoken == ["Ma? blood pressure"]
    result = calls.answer(call_id)
    assert len(spoken) == 1 and result["pcm"] == b"pcm!"
    assert (result["timings"]["llm_ms"], result["timings"]["tts_ms"]) == (0, 0)
    assert calls._prepared == {}


def test_failed_preparation_is_retried_at_answer(agent, ring, monkeypatch):
    monkeypatch.setattr(calls, "_in_background", _inline)
    monkeypatch.setattr(sarvam_stream, "tts_pcm", _fail)
    call_id = ring()
    monkeypatch.setattr(sarvam_stream, "tts_pcm", lambda text, lang: b"again!")
    assert calls.answer(call_id)["pcm"] == b"again!"


def test_ending_a_call_drops_the_prepared_opening(agent, ring, monkeypatch, clock):
    monkeypatch.setattr(calls, "_in_background", _inline)
    calls.decline(ring())
    ring()
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS)
    calls.expire_unanswered()
    assert calls._prepared == {}


def test_hang_up(agent, ring):
    ringing = ring()
    calls.hang_up(ringing)
    assert calls.detail(ringing)["message"] == "Ma didn't answer the 08:00 call."

    active = _active(ring)
    calls.hang_up(active)
    call = calls.detail(active)
    assert (call["status"], call["outcome"]) == ("done", "unanswered")
    assert call["message"] == "Ma ended the call early."

    calls.hang_up(active)  # already over: nothing changes
    assert calls.detail(active) == call


def test_hang_up_during_a_turn_wins(agent, ring):
    call_id = _active(ring)
    result = calls.think(call_id, "haan")
    calls.hang_up(call_id)
    with pytest.raises(calls.WrongState):
        calls.commit(call_id, "haan", result)
    assert calls.detail(call_id)["message"] == "Ma ended the call early."


@pytest.mark.parametrize(
    "minutes, expected, spoken",
    [
        (10**12, "2026-03-10 12:00:00", "12:00 PM"),
        (30, "2026-03-10 08:30:00", "8:30 AM"),
        (-5, None, None),
        (None, None, None),
    ],
)
def test_callback_is_clamped_and_told_to_the_child(agent, ring, clock, say, minutes, expected, spoken):
    agent.update(outcome="not_yet", callback_minutes=minutes)
    call_id = _active(ring)
    say(call_id)
    call = calls.detail(call_id)
    assert call["callback_at"] == expected
    assert call["message"] == "Ma: not_yet" + (f" We will call again at {spoken}." if spoken else "")


@pytest.mark.parametrize("status", ["ringing", "active"])
def test_a_restart_closes_open_calls(agent, ring, status):
    call_id = ring()
    if status == "active":
        calls.answer(call_id)
    calls.close_abandoned()
    call = calls.detail(call_id)
    assert (call["status"], call["outcome"]) == ("unanswered", "unanswered")
    assert call["message"] == "The call with Ma was cut off. Please call them."
    ring()  # the line is free


def _translated(monkeypatch, ring, say, lang="bn-IN", translate=lambda text, lang: f"EN {text}"):
    monkeypatch.setattr(calls, "_in_background", _inline)
    monkeypatch.setattr(sarvam, "translate", translate)
    family = {"parent_name": "Ma", "child_name": "", "lang": lang, "phone": ""}
    store.current().save_setup(family, [], None)
    call_id = _active(ring)
    say(call_id, "khelam")
    calls.translate_later(call_id)
    return calls.detail(call_id)["transcript"]


def test_parent_lines_get_english(agent, ring, say, monkeypatch):
    lines = _translated(monkeypatch, ring, say)
    assert [line.get("en") for line in lines] == [None, "EN khelam", None]


@pytest.mark.parametrize("lang, translate", [("en-IN", lambda *args: "x"), ("bn-IN", _fail)])
def test_english_is_skipped_or_left_out(agent, ring, say, monkeypatch, lang, translate):
    lines = _translated(monkeypatch, ring, say, lang, translate)
    assert not any("en" in line for line in lines)


def test_a_metrics_failure_never_breaks_a_call(agent, ring, monkeypatch):
    monkeypatch.setattr(db, "connect", _fail)
    metrics.record(1, 0, "stt", 5)  # does not raise


def test_reply_is_given_the_time_and_the_childs_name(agent, ring, say):
    say(_active(ring))
    assert agent["seen"]["child_name"] == ""  # the test family has none
    assert len(agent["seen"]["now"]) == 5 and agent["seen"]["now"][2] == ":"
