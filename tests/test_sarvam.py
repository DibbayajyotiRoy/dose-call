"""Timing normaliser, extraction and error handling (no network)."""
import json

import httpx
import pytest

from app import config, sarvam
from app.sarvam import SarvamError, _to_medicine, normalise_times


@pytest.mark.parametrize(
    ("timing", "expected"),
    [
        ("1-0-0", ["08:00"]),
        ("1-0-1", ["08:00", "21:00"]),
        ("1 – 1 – 1", ["08:00", "14:00", "21:00"]),
        ("½-0-½", ["08:00", "21:00"]),
        ("1+0+1", ["08:00", "21:00"]),
        ("0-0-0-1", ["21:00"]),
        ("1-0-0 after breakfast", ["08:00"]),
        ("OD", ["08:00"]),
        ("once daily", ["08:00"]),
        ("OD at night", ["21:00"]),
        ("BD", ["08:00", "21:00"]),
        ("b.d. after food", ["08:00", "21:00"]),
        ("twice daily", ["08:00", "21:00"]),
        ("BD, morning and evening", ["08:00", "18:00"]),
        ("TDS", ["08:00", "14:00", "21:00"]),
        ("QID", ["08:00", "14:00", "18:00", "21:00"]),
        ("at night", ["21:00"]),
        ("HS", ["21:00"]),
        ("after lunch", ["14:00"]),
        ("morning and night", ["08:00", "21:00"]),
        ("SOS", []),
        ("after food", []),
        ("", []),
    ],
)
def test_normalise_times(timing: str, expected: list[str]) -> None:
    assert normalise_times(timing) == expected


def test_times_fall_back_to_notes() -> None:
    row = {"name": "Atorvastatin", "dose": "10 mg", "timing": "", "notes": "at night"}
    assert _to_medicine(row)["times"] == ["21:00"]


def test_meal_instruction_in_timing_is_kept_in_notes() -> None:
    row = {"name": "Metformin", "timing": "BD after food", "notes": "for 30 days"}
    assert _to_medicine(row)["notes"] == "after food, for 30 days"


def test_unparsed_timing_is_kept_in_notes() -> None:
    row = {"name": "Vitamin D3", "dose": "60000 IU", "timing": "weekly", "notes": "after food"}
    assert _to_medicine(row) == {
        "name": "Vitamin D3",
        "dose": "60000 IU",
        "purpose": "",
        "times": [],
        "notes": "after food, weekly",
    }


@pytest.mark.parametrize(
    "timing",
    [
        "weekly", "once a week", "1 tab/week", "Once Weekly after breakfast", "twice a week",
        "every Sunday morning", "1-0-0 on Mondays", "monthly", "once a month", "every month",
        "fortnightly", "once in 15 days", "once in two weeks", "alternate day", "alternate days at night",
        "on alt. days", "every other day", "every 3 days", "QOD", "o.w.", "SOS", "BD SOS", "as needed",
    ],
)
def test_irregular_timings_are_never_daily(timing: str) -> None:
    assert normalise_times(timing) == []


@pytest.mark.parametrize("timing", ["BD for 1 week", "1-0-1 for a month", "once a day for 2 weeks"])
def test_a_course_length_is_still_daily(timing: str) -> None:
    assert normalise_times(timing)


@pytest.mark.parametrize(
    "row",
    [
        {"timing": "after breakfast", "notes": "weekly"},
        {"timing": "weekly", "notes": "after breakfast"},
        {"dose": "60000 IU weekly", "timing": "in the morning"},
    ],
)
def test_irregular_in_any_column_is_not_daily(row: dict) -> None:
    assert _to_medicine({"name": "Vitamin D3", **row})["times"] == []


def fake_extract(monkeypatch, results: object) -> None:
    replies = {"POST": {"job_id": "j"}, "status": {"status": "completed"}, "results": results}

    def request(method, path, what, **kwargs):
        return replies["POST" if method == "POST" else path.rsplit("/", 1)[1]]

    monkeypatch.setattr(sarvam, "_request", request)


ROWS = {"result": {"medicines": [
    {"name": "Amlodipine", "timing": "OD"},
    {"name": "Crocin", "timing": "SOS", "purpose": "Fever"},
    {"name": "Mystery", "timing": "OD"},
]}}


def test_purposes_are_suggested_only_where_missing(monkeypatch) -> None:
    asked = []

    def chat(messages, **kwargs):
        asked.append(json.loads(messages[-1]["content"]))
        return '{"Amlodipine": "Blood Pressure", "Mystery": "take 2 daily", "Crocin": "pain"}'

    fake_extract(monkeypatch, ROWS)
    monkeypatch.setattr(sarvam, "chat", chat)
    medicines = sarvam.extract_prescription(b"x", "p.png")
    assert [m["purpose"] for m in medicines] == ["blood pressure", "Fever", ""]
    assert asked == [["Amlodipine", "Mystery"]]


@pytest.mark.parametrize("answer", ["no json", SarvamError("down")])
def test_failed_suggestion_does_not_fail_extraction(monkeypatch, answer) -> None:
    def chat(messages, **kwargs):
        if isinstance(answer, Exception):
            raise answer
        return answer

    fake_extract(monkeypatch, ROWS)
    monkeypatch.setattr(sarvam, "chat", chat)
    assert [m["purpose"] for m in sarvam.extract_prescription(b"x", "p.png")] == ["", "Fever", ""]


@pytest.mark.parametrize("results", [{}, {"result": []}, {"result": "x"}, {"result": {"medicines": {}}}])
def test_unexpected_result_shape_is_a_sarvam_error(monkeypatch, results) -> None:
    fake_extract(monkeypatch, results)
    with pytest.raises(SarvamError):
        sarvam.extract_prescription(b"x", "p.png")


@pytest.mark.parametrize(
    ("response", "words"),
    [(httpx.Response(401), "API key"), (httpx.Response(403), "API key"), (httpx.Response(200, json=[1]), "unreadable")],
)
def test_bad_replies(monkeypatch, response, words) -> None:
    monkeypatch.setattr(config, "sarvam_api_key", lambda: "k")
    monkeypatch.setattr(httpx, "request", lambda *args, **kwargs: response)
    with pytest.raises(SarvamError, match=words):
        sarvam.chat([])


def fake_transport(monkeypatch, *responses) -> tuple[list, list]:
    """Answer httpx with these responses in turn; returns (requests sent, sleeps taken)."""
    sent, slept, queue = [], [], list(responses)

    def request(method, url, **kwargs):
        sent.append((url.removeprefix(config.SARVAM_BASE_URL), kwargs.get("json")))
        return queue.pop(0)

    monkeypatch.setattr(config, "sarvam_api_key", lambda: "k")
    monkeypatch.setattr(httpx, "request", request)
    monkeypatch.setattr(sarvam.time, "sleep", slept.append)
    return sent, slept


def said(text: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


@pytest.mark.parametrize(("headers", "wait"), [({}, 1.0), ({"Retry-After": "2"}, 2.0),
                                               ({"Retry-After": "900"}, 4.0), ({"Retry-After": "soon"}, 1.0)])
def test_rate_limit_is_retried_once(monkeypatch, headers, wait) -> None:
    sent, slept = fake_transport(monkeypatch, httpx.Response(429, headers=headers), said("hi"))
    assert sarvam.chat([]) == "hi"
    assert (len(sent), slept) == (2, [wait])


def test_rate_limit_retry_is_bounded(monkeypatch) -> None:
    sent, _ = fake_transport(monkeypatch, *[httpx.Response(429)] * 2)
    with pytest.raises(SarvamError, match="429"):
        sarvam.chat([])
    assert len(sent) == 2


@pytest.mark.parametrize(
    ("model", "path", "effort"),
    [("sarvam-105b-conversations", "/v1/chat/completions", None), ("gemma4", "/v2/chat/completions", None),
     ("qwen38-27b", "/v2/chat/completions", "none"),
     ("deepseekv4.1-flash-1017-interactive", "/v2/chat/completions", "none")],
)
def test_chat_routes_by_model(monkeypatch, model, path, effort) -> None:
    sent, _ = fake_transport(monkeypatch, said("hi"))
    monkeypatch.setattr(config, "CHAT_MODEL", model)
    sarvam.chat([])
    assert (sent[0][0], sent[0][1]["model"], sent[0][1].get("reasoning_effort")) == (path, model, effort)


def test_translate(monkeypatch) -> None:
    sent, _ = fake_transport(monkeypatch, httpx.Response(200, json={"translated_text": " Yes. "}))
    assert sarvam.translate("হ্যাঁ।", "bn-IN") == "Yes."
    assert sent == [("/translate", {"input": "হ্যাঁ।", "source_language_code": "bn-IN",
                                    "target_language_code": "en-IN", "model": "sarvam-translate:v1"})]
    assert sarvam.translate("Yes.", "en-IN") == "Yes." and sarvam.translate(" ", "bn-IN") == ""
    assert len(sent) == 1


def test_transliterate(monkeypatch) -> None:
    sent, _ = fake_transport(monkeypatch, httpx.Response(200, json={"transliterated_text": "মেটফর্মিন"}))
    assert sarvam.transliterate("Metformin", "bn-IN") == "মেটফর্মিন"
    assert sent[0][0] == "/transliterate" and sent[0][1]["target_language_code"] == "bn-IN"


def test_decide(monkeypatch) -> None:
    answers = {"q": {"type": "noul", "noul": 0.9}}
    sent, _ = fake_transport(monkeypatch, httpx.Response(200, json={"answers": answers}))
    assert sarvam.decide("state", {"q": {}}) == answers
    assert sent[0] == ("/v2/systemone", {"model": "sarvam-prism", "state": "state", "questions": {"q": {}}})


@pytest.mark.parametrize("call", [lambda: sarvam.translate("x", "bn-IN"),
                                  lambda: sarvam.transliterate("x", "bn-IN"),
                                  lambda: sarvam.decide("x", {})])
def test_empty_replies_are_errors(monkeypatch, call) -> None:
    fake_transport(monkeypatch, httpx.Response(200, json={}))
    with pytest.raises(SarvamError):
        call()


@pytest.mark.parametrize("text, detected, target, kept", [
    ("মা, রবিবার আসব।", "bn-IN", "bn-IN", True),
    ("I will come Sunday", "en-IN", "en-IN", True),
    ("Ma, ami robibar asbo", "bn-IN", "bn-IN", False),  # English letters: put into Bengali script
    ("I will come Sunday", "en-IN", "bn-IN", False),
])
def test_a_line_already_in_the_target_language_is_not_rewritten(monkeypatch, text, detected, target, kept):
    body = {"translated_text": "rewritten", "source_language_code": detected}
    monkeypatch.setattr(sarvam, "_request", lambda *args, **kwargs: body)
    assert sarvam.translate(text, "auto", target) == (text if kept else "rewritten")
