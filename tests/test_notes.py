"""The child's note for the parent: dictated, checked, translated, said once. Both stores."""
import io
import struct
import wave

import pytest

from app import calls, config, conversation, notes, sarvam, store
from tests.conftest import faked
from tests.test_accounts import NUMBER, PASSWORD, User, _usage, anyone, both_stores  # noqa: F401
from tests.test_live import _judged, _live, _open, _say, _until, _wait_over, stt  # noqa: F401
from tests.test_mcp import Agent
from tests.test_phone import _hook, _said, _sent, sarvam_phone  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401

TEXT = "I will visit on Sunday"
LINE = f"আপনার আত্মীয় বলেছে: bn-IN:{TEXT}"


@pytest.fixture(autouse=True)
def fake_sarvam(monkeypatch):
    """Prism says no to everything unless told; translation is marked with the language asked for."""
    seen = {"yes": set(), "checked": [], "down": set()}

    def answer(state, questions):
        if "decide" in seen["down"]:
            raise sarvam.SarvamError("down")
        seen["checked"].append(state["note"])
        return {name: {"noul": 0.9 if name in seen["yes"] else 0.1} for name in questions}

    def translate(text, source_lang, target_lang):
        if "translate" in seen["down"]:
            raise sarvam.SarvamError("down")
        assert source_lang == "auto"
        return f"{target_lang}:{text}"

    faked(monkeypatch, sarvam, "decide", answer)
    faked(monkeypatch, sarvam, "translate", translate)
    return seen


def _family(name="asha", **setup) -> User:
    user = User(name)
    user.setup(**setup)
    return user


def _leave(user, text=TEXT):
    return user.client.put("/api/note", json={"text": text})


def _note(user):
    return user.client.get("/api/note").json()["note"]


def _talk(user, *heard) -> str:
    """Ring, answer and say each line of `heard`; the agent's last line."""
    call_id = user.call().json()["call_id"]
    with store.as_account(user.id):
        calls.answer(call_id)
        for words in heard or ("haan",):
            calls.commit(call_id, words, calls.think(call_id, words))
    return user.detail(call_id)["transcript"][-1]["text"]


# --- saving --------------------------------------------------------------------------

def test_a_note_is_cleaned_kept_replaced_and_removed(fake_sarvam, clock):
    asha = _family()
    assert _note(asha) is None
    saved = _leave(asha, "  I will\nvisit\x00 on\tSunday ").json()
    assert saved == {"note": {"text": TEXT, "created_at": "2026-03-10 08:00:00", "delivered_at": None}}
    assert asha.client.get("/api/note").json() == saved and fake_sarvam["checked"] == [TEXT]
    assert _leave(asha, "See you soon").json()["note"]["text"] == "See you soon"
    assert len(store.current().records("NOTE")) == 1
    assert asha.client.delete("/api/note").json() == {"note": None}
    assert _note(asha) is None


@pytest.mark.parametrize("text", ["", "   ", "\x00\n", "x" * 201])
def test_a_note_is_1_to_200_characters(text):
    response = _leave(_family(), text)
    assert response.status_code == 422 and "200" in response.json()["detail"]


@pytest.mark.parametrize("check", list(notes.CHECKS))
def test_an_unsafe_note_is_refused(fake_sarvam, check):
    asha = _family()
    fake_sarvam["yes"] = {check}
    response = _leave(asha)
    assert (response.status_code, response.json()) == (422, {"detail": notes.CHECKS[check][1]})
    assert _note(asha) is None and store.current().records("NOTE") == []


@pytest.mark.parametrize("broken", ["decide", "translate"])
def test_nothing_is_saved_when_it_cannot_be_checked_or_translated(fake_sarvam, monkeypatch, broken):
    monkeypatch.setattr(config, "NOTES_PER_ACCOUNT", 1)
    asha = _family()
    fake_sarvam["down"] = {broken}
    response = _leave(asha)
    assert (response.status_code, response.json()) == (503, {"detail": notes.CHECK_FAILED})
    assert _note(asha) is None
    fake_sarvam["down"] = set()
    assert _leave(asha).status_code == 200  # the failure was not counted


@pytest.mark.parametrize("answers", [{}, {"abusive": {"noul": "no"}}, {name: {} for name in notes.CHECKS}])
def test_a_half_answered_check_saves_nothing(monkeypatch, answers):
    faked(monkeypatch, sarvam, "decide", lambda: answers)
    assert _leave(_family()).status_code == 503
    assert store.current().records("NOTE") == []


def test_each_account_has_its_own_note_and_deleting_it_removes_it():
    asha, bela = _family("asha"), _family("bela", parent="Didi")
    _leave(asha)
    assert _note(bela) is None
    bela.client.delete("/api/note")
    assert _note(asha)["text"] == TEXT
    assert TEXT not in _talk(bela)
    _talk(asha)
    asha.client.request("DELETE", "/api/me", json={"password": PASSWORD})
    assert store.current().records("NOTE") == store.current().records(f"NOTE_SAID#{asha.id}") == []


def test_notes_are_counted_and_limited(monkeypatch):
    monkeypatch.setattr(config, "NOTES_PER_ACCOUNT", 2)
    monkeypatch.setattr(config, "NOTES_PER_DAY", 3)
    monkeypatch.setattr(config, "ADMIN_KEY", "owner-key")
    asha, bela = _family("asha"), _family("bela")
    assert [_leave(asha).status_code for _ in range(3)] == [200, 200, 429]
    assert [_leave(bela).status_code for _ in range(2)] == [200, 429]
    rows = {row["username"]: row["notes"] for row in _usage().json()["accounts"]}
    assert (rows["asha"], rows["bela"]) == (2, 1)


# --- dictation -----------------------------------------------------------------------

def _wav(samples: int = 1600, level: int = 5000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(struct.pack("<h", level) * samples)
    return out.getvalue()


def _dictate(user, data=None, kind="audio/wav"):
    return user.client.post("/api/note/dictate", files={"file": ("n.wav", data or _wav(), kind)})


@pytest.mark.parametrize("body, text", [
    ({"text": "Tidy.", "transcript": "um tidy", "degraded": None}, "Tidy."),
    ({"text": "Tell Ma I'll come.", "output": {"text": "I'll come.", "degraded": None}}, "I'll come."),
    ({"text": "Tell Ma I'll come.", "output": {"text": "I'll", "degraded": "llm_error"}}, "Tell Ma I'll come."),
    ({"text": "Half", "transcript": "um raw", "degraded": "llm_timeout"}, "um raw"),
])
def test_dictation_returns_text_and_saves_nothing(monkeypatch, body, text):
    sent = []
    faked(monkeypatch, sarvam, "_request", lambda method, path, kwargs: sent.append((path, kwargs)) or body)
    asha = _family()
    assert _dictate(asha).json() == {"text": text}
    [(path, kwargs)] = sent
    assert path == "/v2/dictate" and kwargs["data"] == {
        "model": "dictate-v1", "language_code": "auto", "output_rules": sarvam.DICTATE_RULES,
    }
    assert _note(asha) is None


def test_dictation_refuses_silence_and_what_is_not_a_short_wav(monkeypatch):
    faked(monkeypatch, sarvam, "dictate", lambda: "")
    asha = _family()
    silent = _dictate(asha)
    assert silent.status_code == 422 and "didn't hear anything" in silent.json()["detail"]
    for response in (
        _dictate(asha, kind="audio/mpeg"), _dictate(asha, b"not a wav"),
        _dictate(asha, _wav(config.MAX_NOTE_AUDIO_BYTES // 2)),
    ):
        assert response.status_code == 400 and isinstance(response.json()["detail"], str)
    faked(monkeypatch, sarvam, "dictate", lambda: "invented")
    assert _dictate(asha, _wav(level=20)).status_code == 422  # near-silence is never sent


def test_dictations_are_limited(monkeypatch):
    faked(monkeypatch, sarvam, "dictate", lambda: "hello")
    monkeypatch.setattr(config, "DICTATIONS_PER_ACCOUNT", 2)
    monkeypatch.setattr(config, "DICTATIONS_PER_DAY", 3)
    asha, bela = _family("asha"), _family("bela")
    assert [_dictate(asha).status_code for _ in range(3)] == [200, 200, 429]
    assert [_dictate(bela).status_code for _ in range(2)] == [200, 429]


# --- the browser call ------------------------------------------------------------------

@pytest.mark.parametrize("outcome", ["taken", "not_yet", "problem"])
def test_the_note_ends_the_call_and_is_said_once(agent, clock, outcome):
    agent["outcome"] = outcome
    asha = _family()
    _leave(asha)
    assert _talk(asha) == f"theek hai {LINE}"
    assert _note(asha)["delivered_at"] == "2026-03-10 08:00:00"
    clock.tick(minutes=1)
    for row in asha.client.get("/api/week").json()["calls"]:
        asha.end(row["id"])
    assert _talk(asha) == "theek hai"


def test_the_childs_name_is_used_when_there_is_one():
    asha = _family(child="Riya")
    _leave(asha)
    assert _talk(asha) == f"theek hai Riya বলেছে: bn-IN:{TEXT}"


def test_every_language_has_both_lines():
    assert set(conversation.NOTE_LINES) == set(config.LANGUAGES)
    for lang in config.LANGUAGES:
        assert "Riya" in conversation.note_line(lang, "Riya", "x")
        assert "{" not in conversation.note_line(lang, "", "x")


def test_a_silent_call_does_not_get_the_note():
    asha = _family()
    _leave(asha)
    assert _talk(asha, "") == "theek hai"
    assert _note(asha)["delivered_at"] is None


def test_a_note_replaced_during_a_call_stays_waiting():
    asha = _family()
    _leave(asha)
    call_id = asha.call().json()["call_id"]
    with store.as_account(asha.id):
        calls.answer(call_id)
        result = calls.think(call_id, "haan")
        _leave(asha, "Changed my mind")
        calls.commit(call_id, "haan", result)
    assert _note(asha) == _note(asha) | {"text": "Changed my mind", "delivered_at": None}


def test_the_note_is_translated_again_when_the_language_changes(fake_sarvam):
    asha = _family()
    _leave(asha)
    asha.client.put("/api/setup", json={**asha.client.get("/api/setup").json(), "lang": "ta-IN"})
    assert _talk(asha).endswith(f"ta-IN:{TEXT}")


def test_a_failed_retranslation_leaves_it_waiting(fake_sarvam):
    asha = _family()
    _leave(asha)
    asha.client.put("/api/setup", json={**asha.client.get("/api/setup").json(), "lang": "ta-IN"})
    fake_sarvam["down"] = {"translate"}
    assert _talk(asha) == "theek hai"
    assert _note(asha)["delivered_at"] is None


def test_no_model_is_shown_the_note(agent, monkeypatch):
    """A goodbye talked over is in the transcript with the note, and the next turn reads it."""
    seen = []
    real = conversation.reply

    def reply(transcript, parent_name, child_name, now):
        seen.append([line["text"] for line in transcript])
        return real("bn-IN", [], transcript, parent_name=parent_name, child_name=child_name, now=now)

    faked(monkeypatch, conversation, "reply", reply)
    asha = _family()
    _leave(asha)
    call_id = asha.call().json()["call_id"]
    with store.as_account(asha.id):
        calls.answer(call_id)
        calls.commit(call_id, "haan", {**calls.think(call_id, "haan"), "done": False})  # cut off
        assert _note(asha)["delivered_at"] is None
        calls.commit(call_id, "ki?", calls.think(call_id, "ki?"))
    assert TEXT not in str(seen) and seen[-1][-2] == "theek hai"
    assert asha.detail(call_id)["transcript"][-1]["text"] == f"theek hai {LINE}"
    assert _note(asha)["delivered_at"]


# --- the live call -----------------------------------------------------------------------

def _noted_call(ring) -> int:
    store.current().save_setup({"parent_name": "Ma", "child_name": "", "lang": "bn-IN", "phone": ""}, [], None)
    notes.save(TEXT)
    return ring()


def test_live_the_note_heard_to_the_end_is_delivered(stt, ring, monkeypatch):  # noqa: F811
    _judged(monkeypatch)
    call_id = _noted_call(ring)
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "yes")
        _, line = _until(ws, "agent")
        assert line["text"].endswith(LINE) and line["final"] is True
        _until(ws, "audio_end")
        ws.send_json({"type": "playback_done", "turn": 1})
        _until(ws, "ended")
    assert notes.view()["note"]["delivered_at"]


@pytest.mark.parametrize("end", ["hangup", "disconnect"])
def test_live_a_goodbye_not_heard_out_leaves_the_note(stt, ring, monkeypatch, end):  # noqa: F811
    _judged(monkeypatch)
    call_id = _noted_call(ring)
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "yes")
        _until(ws, "audio_end")
        monkeypatch.setattr(config, "FINAL_PLAYBACK_WAIT_SECONDS", 5)
        if end == "hangup":
            ws.send_json({"type": "hangup"})
    assert _wait_over(call_id)["outcome"] == "taken"
    assert notes.view()["note"]["delivered_at"] is None


def test_live_a_note_talked_over_is_said_again_at_the_real_end(stt, ring, monkeypatch):  # noqa: F811
    _judged(monkeypatch)
    call_id = _noted_call(ring)
    with _live(call_id) as ws:
        monkeypatch.setattr(config, "FINAL_PLAYBACK_WAIT_SECONDS", 0.5)
        _open(ws)
        _say(ws, "yes")
        _until(ws, "audio_end")
        _say(ws, "but it is all gone")
        _until(ws, "ended")
    lines = [line["text"] for line in calls.detail(call_id)["transcript"]]
    assert lines[-1] == f"problem {LINE}" and notes.view()["note"]["delivered_at"]


def test_live_a_forced_final_turn_carries_the_note(stt, ring, monkeypatch):  # noqa: F811
    _judged(monkeypatch)
    monkeypatch.setattr(config, "MAX_TURN_SECONDS", 0.2)
    stt.auto_final = False
    call_id = _noted_call(ring)
    with _live(call_id) as ws:
        _open(ws)
        _say(ws, "yes")
        _, line = _until(ws, "agent")
        assert line["text"].endswith(LINE)
        _until(ws, "audio_end")
        ws.send_json({"type": "playback_done", "turn": 1})
        _until(ws, "ended")
    assert notes.view()["note"]["delivered_at"]


# --- the telephone -------------------------------------------------------------------------

def _rung(state) -> tuple[User, int]:
    asha = _family(phone=NUMBER)
    _leave(asha)
    return asha, asha.call().json()["call_id"]


def test_the_agent_is_given_the_note_and_its_yes_delivers_it(sarvam_phone):  # noqa: F811
    asha, _ = _rung(sarvam_phone)
    body = _sent(sarvam_phone)
    assert body["app_config"]["agent_variables"]["child_note"] == f"bn-IN:{TEXT}"
    assert body["webhook_config"]["metadata"]["note"] == store.current().get_record("NOTE", asha.id)["id"]
    assert _hook(sarvam_phone, variables=_said(note_delivered="Yes")).status_code == 200
    assert _note(asha)["delivered_at"]
    asha.call()
    assert _sent(sarvam_phone)["app_config"]["agent_variables"]["child_note"] == ""
    assert "note" not in _sent(sarvam_phone)["webhook_config"]["metadata"]


@pytest.mark.parametrize("webhook", [
    {"variables": _said()},  # an older agent version declares neither variable
    {"variables": _said(note_delivered="no")},
    {"variables": _said(note_delivered=True)},
    {"variables": _said(note_delivered="yes", stop_calls="yes")},
    {"status": "no_answer", "variables": {"note_delivered": "yes"}},
    {"variables": None},
])
def test_anything_else_leaves_the_note_waiting(sarvam_phone, webhook):  # noqa: F811
    asha, call_id = _rung(sarvam_phone)
    assert _hook(sarvam_phone, **webhook).status_code == 200
    assert asha.detail(call_id)["status"] != "ringing"
    assert _note(asha)["delivered_at"] is None


def test_a_note_replaced_during_a_phone_call_stays_waiting(sarvam_phone):  # noqa: F811
    asha, _ = _rung(sarvam_phone)
    _leave(asha, "Changed my mind")
    _hook(sarvam_phone, variables=_said(note_delivered="yes"))
    assert _note(asha) == _note(asha) | {"text": "Changed my mind", "delivered_at": None}


# --- an agent leaves one -----------------------------------------------------------------

def test_an_agent_can_leave_a_note_with_the_same_checks(fake_sarvam):
    asha = Agent("asha")
    asha.setup()
    assert asha.read("get_today")["note_waiting"] is None
    assert asha.read("leave_note", text=TEXT)["note"]["text"] == TEXT
    assert asha.read("get_today")["note_waiting"] == TEXT
    fake_sarvam["yes"] = {"medicine"}
    assert asha.tool("leave_note", text="Take two") == (True, notes.CHECKS["medicine"][1])
    _talk(asha)
    assert asha.read("get_today")["note_waiting"] is None
