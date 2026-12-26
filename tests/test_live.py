"""The live call protocol through a real WebSocket, with both Sarvam streams faked."""
import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import calls, config, conversation, live, metrics, sarvam, sarvam_stream
from app.main import app
from tests.conftest import AUTH, faked

client = TestClient(app, headers=AUTH)
MIC = bytes(3200)


class FakeStt:
    """Audio starting with b"T:" is "speech"; its transcript is the rest. flush() ends it."""

    def __init__(self, auto_final: bool):
        self.queue: asyncio.Queue = asyncio.Queue()
        self.auto_final, self.audio, self.said, self.closed, self.pings = auto_final, [], "", False, 0

    async def send_audio(self, pcm):
        self.audio.append(pcm)
        if pcm.startswith(b"T:"):
            self.said = pcm[2:].rstrip(b"\0").decode()
            self.queue.put_nowait({"type": "speech_start"})
            self.queue.put_nowait({"type": "partial", "text": self.said})
            if self.auto_final:
                self._final()
        elif pcm.startswith(b"DIE"):
            self.queue.put_nowait(sarvam.SarvamError("Sarvam stopped listening."))

    async def flush(self):
        self._final()

    async def ping(self):
        self.pings += 1

    async def close(self):
        self.closed = True

    async def events(self):
        while True:
            event = await self.queue.get()
            if isinstance(event, Exception):
                raise event
            yield event

    def _final(self):
        self.queue.put_nowait({"type": "final", "text": self.said, "speech_ended_at": time.monotonic()})


@pytest.fixture
def stt(agent, monkeypatch):
    """Fake Sarvam. `stt.sessions` holds the sessions opened; `stt.auto_final` = VAD ends turns."""

    class Box:
        sessions: list[FakeStt] = []
        auto_final = True

        @property
        def session(self):
            return self.sessions[-1]

    box = Box()
    box.sessions = []

    async def connect():
        box.sessions.append(FakeStt(box.auto_final))
        return box.sessions[-1]

    async def tts():
        yield b"\x01\x00" * 100
        yield b"\x02\x00" * 100

    faked(monkeypatch, sarvam_stream.RealtimeStt, "connect", connect)
    faked(monkeypatch, sarvam_stream, "tts_stream", tts)
    monkeypatch.setattr(config, "PENDING_MESSAGE_SECONDS", 0.01)
    monkeypatch.setattr(config, "FINAL_PLAYBACK_WAIT_SECONDS", 0.2)
    monkeypatch.setattr(config, "STT_CONNECT_RETRY_SECONDS", 0)
    return box


def _until(ws, kind: str) -> tuple[list, dict]:
    """Read frames up to the control message `kind`: (frames before it, that message)."""
    seen = []
    while True:
        frame = ws.receive()
        assert frame["type"] == "websocket.send", f"closed while waiting for {kind}: {seen}"
        if frame.get("bytes") is not None:
            seen.append(frame["bytes"])
            continue
        message = json.loads(frame["text"])
        if message["type"] == kind:
            return seen, message
        seen.append(message)


def _closed(ws) -> None:
    assert ws.receive()["type"] == "websocket.close"


def _open(ws) -> None:
    """start -> listening for turn 1."""
    ws.send_json({"type": "start"})
    _until(ws, "audio_end")
    ws.send_json({"type": "playback_done", "turn": 0})
    _until(ws, "listening")


def _say(ws, text: str) -> None:
    ws.send_bytes(b"T:" + text.encode().ljust(3198, b"\0"))


def _live(call_id):
    return client.websocket_connect(f"/api/calls/{call_id}/live")


def _wait_over(call_id: int) -> dict:
    for _ in range(200):
        if calls.detail(call_id)["status"] in ("done", "unanswered"):
            break
        time.sleep(0.01)
    return calls.detail(call_id)


def test_full_call(stt, agent, ring):
    agent.update(done=False)
    call_id = ring()
    with _live(call_id) as ws:
        ws.send_json({"type": "start"})
        _, ready = _until(ws, "ready")
        assert ready["audio"] == {"encoding": "pcm_s16le", "sample_rate": 24000, "channels": 1}
        assert ready["mic"] == {"encoding": "pcm_s16le", "sample_rate": 16000}
        assert ready["barge_in"] is True
        assert calls.detail(call_id)["status"] == "active"
        _, opening = _until(ws, "agent")
        assert opening == {"type": "agent", "turn": 0, "text": "Ma? blood pressure", "final": False}
        frames, end = _until(ws, "audio_end")
        assert frames == [b"\x01\x00" * 80] and end["turn"] == 0
        assert set(end["timings"]) == {"stt_ms", "llm_ms", "tts_first_ms", "total_ms"}

        _say(ws, "pressure")  # the agent's own voice coming back: ignored
        ws.send_json({"type": "playback_done", "turn": 0})
        assert _until(ws, "listening")[1]["turn"] == 1
        ws.send_bytes(MIC)
        _say(ws, "haan")
        _, parent = _until(ws, "parent")
        assert parent == {"type": "parent", "turn": 1, "text": "haan"}
        assert stt.session.audio[1] == MIC  # after what was sent while the agent spoke
        _until(ws, "thinking")
        _, line = _until(ws, "agent")
        assert line == {"type": "agent", "turn": 1, "text": "theek hai", "final": False}
        _say(ws, "theek")  # an echo again
        frames, end = _until(ws, "audio_end")
        assert b"".join(frames) == b"\x01\x00" * 100 + b"\x02\x00" * 100
        ws.send_json({"type": "playback_done", "turn": 1})

        assert _until(ws, "listening")[1]["turn"] == 2
        agent.update(done=True)
        _say(ws, "kha liya")
        assert _until(ws, "agent")[1]["final"] is True
        _until(ws, "audio_end")
        _, ended = _until(ws, "ended")  # no playback_done needed for the goodbye
        assert ended == {"type": "ended", "outcome": "taken", "message": "Ma: taken"}
        _closed(ws)

    call = calls.detail(call_id)
    assert (call["status"], call["outcome"]) == ("done", "taken")
    assert [line["text"] for line in call["transcript"]] == [
        "Ma? blood pressure", "haan", "theek hai", "kha liya", "theek hai",
    ]
    assert len(stt.sessions) == 1 and stt.session.closed
    steps = {(event["turn"], event["step"]) for event in metrics.events(call_id) if event["ok"]}
    for turn in (1, 2):
        assert {(turn, step) for step in ("stt_final", "llm", "tts_first", "turn_total")} <= steps


@pytest.mark.parametrize("words, expected", [("haan", "haan"), (None, "")])
def test_done_speaking(stt, ring, words, expected, monkeypatch):
    stt.auto_final = False
    monkeypatch.setattr(config, "FINAL_WAIT_SECONDS", 0.1)
    with _live(ring()) as ws:
        _open(ws)
        if words:
            _say(ws, words)
        ws.send_json({"type": "done_speaking"})
        assert _until(ws, "parent")[1]["text"] == expected
        _until(ws, "ended")


def test_silence_asks_again(stt, agent, ring, monkeypatch):
    monkeypatch.setattr(config, "NO_SPEECH_SECONDS", 0.05)
    agent.update(done=False)
    with _live(ring()) as ws:
        _open(ws)
        assert _until(ws, "parent")[1]["text"] == ""
        assert _until(ws, "agent")[1]["turn"] == 1
        ws.send_json({"type": "hangup"})


def test_long_turn_is_cut(stt, ring, monkeypatch):
    stt.auto_final = False
    monkeypatch.setattr(config, "MAX_TURN_SECONDS", 0.1)
    with _live(ring()) as ws:
        _open(ws)
        _say(ws, "and another thing")
        assert _until(ws, "parent")[1]["text"] == "and another thing"
        _until(ws, "ended")


def test_mute_pauses_the_timers(stt, ring, monkeypatch):
    monkeypatch.setattr(config, "NO_SPEECH_SECONDS", 0.2)
    monkeypatch.setattr(config, "STT_PING_SECONDS", 0.1)
    with _live(ring()) as ws:
        ws.send_json({"type": "start"})
        ws.send_json({"type": "mute", "on": True})
        _until(ws, "audio_end")
        ws.send_json({"type": "playback_done", "turn": 0})
        _until(ws, "listening")
        time.sleep(0.5)
        assert stt.session.pings >= 2
        ws.send_json({"type": "mute", "on": False})
        _say(ws, "haan")
        assert _until(ws, "parent")[1]["text"] == "haan"  # not timed out while muted
        _until(ws, "ended")


def test_hangup_ends_the_call(stt, ring):
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        ws.send_json({"type": "hangup"})
    assert _wait_over(call_id)["message"] == "Ma ended the call early."


def test_disconnect_is_a_cut_off(stt, ring):
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
    assert _wait_over(call_id)["message"] == "The call with Ma was cut off. Please call them."
    assert ring()  # the line is free


def test_hangup_before_start_declines(stt, ring):
    call_id = ring()
    with _live(call_id) as ws:
        ws.send_json({"type": "hangup"})
    assert _wait_over(call_id)["message"] == "Ma didn't answer the 08:00 call."


def test_leaving_before_start_keeps_ringing(stt, ring):
    call_id = ring()
    with _live(call_id):
        pass
    assert calls.ringing()["id"] == call_id


def _cut_off(ws, call_id) -> None:
    _, error = _until(ws, "error")
    assert error["code"] in live.ERRORS and error["message"] == live.ERRORS[error["code"]]
    assert _until(ws, "ended")[1]["message"] == "The call with Ma was cut off. Please call them."
    _closed(ws)
    assert calls.detail(call_id)["status"] == "unanswered"


def test_stt_failure_cuts_the_call_off(stt, ring):
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        ws.send_bytes(b"DIE".ljust(3200, b"\0"))
        _cut_off(ws, call_id)
    assert [event["step"] for event in _failed_steps()] == ["stt_final"]


def test_stt_connect_failure_keeps_ringing(stt, ring, monkeypatch):
    async def refuse(cls, lang):
        raise sarvam_stream.StreamError("Sarvam listening failed (HTTP 429).", "busy")

    monkeypatch.setattr(sarvam_stream.RealtimeStt, "connect", classmethod(refuse))
    call_id = ring()
    with _live(call_id) as ws:
        ws.send_json({"type": "start"})
        _, error = _until(ws, "error")
        assert error == {"type": "error", "code": "busy", "message": live.ERRORS["busy"]}
        _closed(ws)
    assert calls.ringing()["id"] == call_id
    assert calls.detail(call_id)["transcript"] == []
    [failure] = _failed_steps()
    assert "429" in failure["detail"]  # the technical text is kept for us


def test_tts_failure_cuts_the_call_off(stt, agent, ring, monkeypatch):
    async def broken(text, lang):
        raise sarvam.SarvamError("Sarvam speech failed.")
        yield b""

    agent.update(done=False)
    monkeypatch.setattr(sarvam_stream, "tts_stream", broken)
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "haan")
        _cut_off(ws, call_id)
    assert [line["text"] for line in calls.detail(call_id)["transcript"]][-2:] == ["haan", "theek hai"]
    assert {event["step"] for event in _failed_steps()} == {"tts_first", "turn_total"}


def test_slow_reply_ends_before_the_phone_gives_up(stt, ring, monkeypatch):
    fast = conversation.reply
    monkeypatch.setattr(conversation, "reply", lambda *a, **k: time.sleep(0.4) or fast(*a, **k))
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        monkeypatch.setattr(config, "REPLY_TIMEOUT_SECONDS", 0.1)  # after answering, which it also limits
        _say(ws, "haan")
        _cut_off(ws, call_id)


def test_failure_before_ready_keeps_ringing(stt, ring, monkeypatch):
    def broken(text, lang):
        raise sarvam.SarvamError("Sarvam speech failed.")

    monkeypatch.setattr(sarvam_stream, "tts_pcm", broken)
    call_id = ring()
    with _live(call_id) as ws:
        ws.send_json({"type": "start"})
        _, error = _until(ws, "error")
        assert error == {"type": "error", "code": "unavailable", "message": live.ERRORS["unavailable"]}
        _closed(ws)
    assert calls.ringing()["id"] == call_id


def test_second_socket_and_unknown_call_are_refused(stt, ring):
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        for other in (call_id, 999):
            with _live(other) as second:
                second.send_json({"type": "start"})
                assert _until(second, "error")[1]["code"] == "unavailable"
                _closed(second)
        assert calls.detail(call_id)["status"] == "active"  # the first call is untouched
        ws.send_json({"type": "hangup"})


def test_bad_id_is_refused(stt):
    with pytest.raises(WebSocketDisconnect):
        with _live(0) as ws:
            ws.receive_json()


def _judged(monkeypatch, delay: float = 0.0, **extra) -> list[str]:
    """A reply that takes `delay` and calls it a problem once "gone" is heard. Returns what it saw."""
    seen = []

    def reply(transcript, parent_name):
        words = transcript[-1]["text"]
        seen.append(words)
        time.sleep(delay)
        outcome = "problem" if "gone" in words else "taken"
        return {"say": outcome, "done": True, "outcome": outcome, "callback_minutes": None,
                "message": f"{parent_name}: {outcome}", **extra}

    faked(monkeypatch, conversation, "reply", reply)
    return seen


def test_carrying_on_merges_both_parts(stt, ring, monkeypatch):
    seen = _judged(monkeypatch, delay=0.3)
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "yes")
        assert _until(ws, "parent")[1] == {"type": "parent", "turn": 1, "text": "yes"}
        _until(ws, "thinking")
        assert [line["role"] for line in calls.detail(call_id)["transcript"]] == ["agent"]  # nothing kept yet
        _say(ws, "gone")  # before any reply audio
        between, parent = _until(ws, "parent")
        assert between == [{"type": "speech_start"}, {"type": "partial", "text": "yes gone"}]
        assert parent == {"type": "parent", "turn": 1, "text": "yes gone"}
        between, line = _until(ws, "agent")
        assert between == [{"type": "thinking"}] and line["text"] == "problem"
        _until(ws, "ended")
    assert seen == ["yes", "yes gone"]
    call = calls.detail(call_id)
    assert (call["outcome"], call["message"]) == ("problem", "Ma: problem")
    assert [line["text"] for line in call["transcript"]][1:] == ["yes gone", "problem"]
    assert [event["step"] for event in metrics.events(call_id) if event["turn"] == 1] == [
        "stt_final", "llm", "tts_first", "turn_total",
    ]


def test_already_talking_again_when_the_words_arrive(stt, ring, monkeypatch):
    seen = _judged(monkeypatch)
    stt.auto_final = False
    with _live(ring()) as ws:
        _open(ws)
        session = stt.session
        for event in (
            {"type": "speech_start"}, {"type": "speech_start"},
            {"type": "final", "text": "yes", "speech_ended_at": time.monotonic()},
            {"type": "final", "text": "gone", "speech_ended_at": time.monotonic()},
        ):
            session.queue.put_nowait(event)
        assert _until(ws, "parent")[1]["text"] == "yes gone"
        _until(ws, "ended")
    assert seen == ["yes gone"]


def test_silent_turns_do_not_count_towards_latency(stt, agent, ring, monkeypatch):
    monkeypatch.setattr(config, "NO_SPEECH_SECONDS", 0.05)
    agent.update(done=False)
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        _until(ws, "audio_end")
        ws.send_json({"type": "hangup"})
    steps = [event["step"] for event in metrics.events(call_id)]
    assert "turn_total_silent" in steps and "turn_total" not in steps


def test_a_fallback_line_is_recorded(stt, ring, monkeypatch):
    _judged(monkeypatch, model_ok=False)
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "yes")
        _until(ws, "ended")
    [failure] = _failed_steps()
    assert (failure["step"], failure["detail"]) == ("llm", "fallback line used")


# --- full duplex ---------------------------------------------------------------

def _stall_first_line(monkeypatch) -> list[str]:
    """The first reply's speech sends one chunk and then hangs. Returns the lines that were closed."""
    closed, asked = [], []

    async def tts(text, lang):
        asked.append(text)
        try:
            yield b"\x01\x00" * 100
            if len(asked) == 1:
                await asyncio.sleep(30)
        finally:
            closed.append(text)

    monkeypatch.setattr(sarvam_stream, "tts_stream", tts)
    return closed


def test_real_words_interrupt_the_line(stt, agent, ring, monkeypatch):
    agent.update(done=False)
    closed = _stall_first_line(monkeypatch)
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "haan")
        _until(ws, "agent")
        _say(ws, "wait, the bottle is empty")
        between, parent = _until(ws, "parent")
        assert [item for item in between if isinstance(item, dict)] == [
            {"type": "interrupt", "turn": 1},
            {"type": "listening", "turn": 2},
            {"type": "speech_start"},
            {"type": "partial", "text": "wait, the bottle is empty"},
        ]
        assert parent == {"type": "parent", "turn": 2, "text": "wait, the bottle is empty"}
        assert closed[:1] == ["theek hai"]  # the next reply may have finished by now
        _until(ws, "audio_end")
        ws.send_json({"type": "hangup"})
    _wait_over(call_id)
    assert [line["text"] for line in calls.detail(call_id)["transcript"]][1:] == [
        "haan", "theek hai", "wait, the bottle is empty", "theek hai",
    ]
    [event] = [event for event in metrics.events(call_id) if event["step"] == "barge_in"]
    assert (event["turn"], event["detail"]) == (1, "")  # the parent's words are not kept in events


def _failed_steps() -> list[dict]:
    """The timed steps that failed, without the milestones saying what that did to the call."""
    return [event for event in metrics.recent_errors() if event["step"] not in metrics.MILESTONES]


def _heard_during_opening(ws, stt, *events: dict) -> list:
    """Hear `events` while the opening plays; returns what the server sent up to `listening`."""
    ws.send_json({"type": "start"})
    _until(ws, "audio_end")
    for event in events:
        stt.session.queue.put_nowait(event)
    time.sleep(0.05)
    ws.send_json({"type": "playback_done", "turn": 0})
    return _until(ws, "listening")[0]


@pytest.mark.parametrize("events", [
    [{"type": "speech_start"}],
    [{"type": "speech_start"}, {"type": "partial", "text": "blood, pressure?"}],
    [{"type": "speech_start"}, {"type": "final", "text": "Ma blood pressure", "speech_ended_at": None}],
])
def test_noise_and_echo_do_not_interrupt(stt, ring, events):
    with _live(ring()) as ws:
        assert _heard_during_opening(ws, stt, *events) == []
        _say(ws, "kha liya")
        assert _until(ws, "parent")[1]["text"] == "kha liya"
        _until(ws, "ended")


def test_late_echo_of_the_line_is_not_the_reply(stt, ring):
    with _live(ring()) as ws:
        _heard_during_opening(ws, stt, {"type": "speech_start"})
        stt.session.queue.put_nowait({"type": "final", "text": "blood pressure", "speech_ended_at": None})
        _say(ws, "kha liya")
        assert _until(ws, "parent")[1]["text"] == "kha liya"
        _until(ws, "ended")


def test_a_short_answer_over_the_question_is_still_heard(stt, ring):
    with _live(ring()) as ws:
        ws.send_json({"type": "start"})
        _until(ws, "audio_end")
        _say(ws, "haan")  # too short to interrupt
        time.sleep(0.05)
        ws.send_json({"type": "playback_done", "turn": 0})
        assert _until(ws, "parent")[1]["text"] == "haan"
        _until(ws, "ended")


def _over_the_goodbye(ws, monkeypatch, words: str) -> None:
    """Say "taken", then `words` while the goodbye is still playing."""
    monkeypatch.setattr(config, "FINAL_PLAYBACK_WAIT_SECONDS", 0.5)
    _open(ws)
    _say(ws, "yes")
    _until(ws, "audio_end")
    _say(ws, words)


def test_interrupting_the_goodbye_reopens_the_call(stt, ring, monkeypatch):
    _judged(monkeypatch)
    call_id = ring()
    with _live(call_id) as ws:
        _over_the_goodbye(ws, monkeypatch, "but it is all gone")
        assert _until(ws, "interrupt")[1] == {"type": "interrupt", "turn": 1}
        assert calls.detail(call_id)["status"] == "active"
        assert calls.detail(call_id)["outcome"] is None
        assert _until(ws, "ended")[1]["outcome"] == "problem"
    assert [line["text"] for line in calls.detail(call_id)["transcript"]][1:] == [
        "yes", "taken", "but it is all gone", "problem",
    ]


@pytest.mark.parametrize("words", ["ok okay", "taken"])  # a mere acknowledgement, and an echo
def test_the_goodbye_is_not_reopened_for_nothing(stt, ring, monkeypatch, words):
    _judged(monkeypatch)
    call_id = ring()
    with _live(call_id) as ws:
        _over_the_goodbye(ws, monkeypatch, words)
        between, ended = _until(ws, "ended")
        assert between == [] and ended["outcome"] == "taken"


def test_hanging_up_on_the_goodbye_keeps_its_result(stt, ring, monkeypatch):
    _judged(monkeypatch)
    call_id = ring()
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "yes")
        _until(ws, "audio_end")
        monkeypatch.setattr(config, "FINAL_PLAYBACK_WAIT_SECONDS", 5)
        ws.send_json({"type": "hangup"})
    call = _wait_over(call_id)
    assert (call["status"], call["outcome"], call["message"]) == ("done", "taken", "Ma: taken")


def test_hanging_up_after_interrupting_the_goodbye_keeps_its_result(stt, ring, monkeypatch):
    _judged(monkeypatch, delay=0.3)
    call_id = ring()
    with _live(call_id) as ws:
        _over_the_goodbye(ws, monkeypatch, "see you later beta")
        _until(ws, "interrupt")
        _until(ws, "thinking")
        ws.send_json({"type": "hangup"})
    call = _wait_over(call_id)
    assert (call["status"], call["outcome"]) == ("done", "taken")
    assert "see you later beta" in [line["text"] for line in call["transcript"]]


def test_a_problem_is_not_talked_away(stt, ring, monkeypatch):
    _judged(monkeypatch)
    call_id = ring()
    with _live(call_id) as ws:
        monkeypatch.setattr(config, "FINAL_PLAYBACK_WAIT_SECONDS", 0.5)
        _open(ws)
        _say(ws, "all gone")
        _until(ws, "audio_end")
        _say(ws, "theek hai beta")
        _, ended = _until(ws, "ended")
    assert (ended["outcome"], ended["message"]) == ("problem", "Ma: problem")


def test_barge_in_can_be_turned_off(stt, ring, monkeypatch):
    monkeypatch.setattr(config, "BARGE_IN", False)
    with _live(ring()) as ws:
        ws.send_json({"type": "start"})
        assert _until(ws, "ready")[1]["barge_in"] is False
        _until(ws, "audio_end")
        _say(ws, "wait, the bottle is empty")
        ws.send_json({"type": "playback_done", "turn": 0})
        assert _until(ws, "listening")[0] == []
        assert stt.session.audio == []
        ws.send_json({"type": "hangup"})


def test_a_slow_milestone_write_does_not_hide_why_the_call_failed(ring, clock, monkeypatch):
    write = metrics.milestone

    def slow(call_id, step, detail, ok):
        if step == "browser_connected":
            time.sleep(0.2)  # a busy disk or a slow DynamoDB write
        write(call_id, step, detail, ok)

    def fail(text, lang):
        raise sarvam.SarvamError("Sarvam speech failed.")

    faked(monkeypatch, metrics, "milestone", slow)
    monkeypatch.setattr(sarvam_stream, "tts_pcm", fail)
    call_id = ring()
    with _live(call_id) as ws:
        ws.send_json({"type": "start"})
        assert ws.receive_json()["type"] == "error"
    for _ in range(100):
        if any(event["step"] == "browser_connected" for event in metrics.events(call_id)):
            break
        time.sleep(0.01)
    clock.tick(seconds=config.RING_TIMEOUT_SECONDS)
    calls.expire_unanswered()
    trace = client.get(f"/api/calls/{call_id}/trace").json()
    assert "opening audio" in trace["diagnosis"]["verdict"]
