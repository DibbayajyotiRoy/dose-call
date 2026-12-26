"""Route shapes, error mapping, input limits and the built frontend."""
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import api, calls, config, db, live_start, metrics, sarvam
from app.main import OPEN_PATHS, app

# not used as a context manager, so the scheduler stays off
client = TestClient(app, raise_server_exceptions=False)

MEDICINE = {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure", "times": ["08:00"], "notes": ""}
SETUP = {"parent_name": "Ma", "child_name": "Riya", "lang": "hi-IN", "phone": "+91 98300-00000", "medicines": [MEDICINE]}
CALL_KEYS = {
    "id", "date", "dose_time", "medicines", "status", "outcome", "message", "callback_at", "created_at", "channel",
}
EVENT_KEYS = {"id", "call_id", "turn", "step", "ms", "ok", "detail", "created_at"}
TIMING = {
    "turn": 1, "record_ms": 2100.5, "speech_detected": True, "audio_bytes": 900,
    "round_trip_ms": 1800.2, "silence_to_audio_ms": 2900.7,
}


def test_full_call(agent, say, clock):
    assert client.get("/api/setup").json()["setup_saved_at"] is None
    times = ["21:00", "08:00", "08:00"]
    saved = client.put("/api/setup", json=SETUP | {"medicines": [MEDICINE | {"times": times}]}).json()
    assert saved["medicines"] == [MEDICINE | {"times": ["08:00", "21:00"]}]
    assert saved["setup_saved_at"] == "2026-03-10 08:00:00"
    assert client.get("/api/setup").json() == saved
    assert saved["child_name"] == "Riya"
    assert client.get("/api/health").json()["phone"] is False
    clock.tick(hours=1)
    assert client.put("/api/setup", json=SETUP).json()["setup_saved_at"] == "2026-03-10 08:00:00"

    call_id = client.post("/api/calls").json()["call_id"]
    incoming = {"id": call_id, "parent_name": "Ma", "lang": "hi-IN"}
    assert client.get("/api/parent/incoming").json() == {"call": incoming}
    assert client.post("/api/calls").status_code == 409

    calls.answer(call_id)
    say(call_id)
    assert client.post(f"/api/calls/{call_id}/client-timing", json=TIMING).json() == {"ok": True}

    [call] = client.get("/api/week").json()["calls"]
    assert set(call) == CALL_KEYS
    trace = client.get(f"/api/calls/{call_id}/trace").json()
    assert set(trace["call"]) == CALL_KEYS | {"transcript"}
    assert all(set(event) == EVENT_KEYS for event in trace["events"])
    browser = trace["events"][-1]
    assert (browser["step"], browser["ms"], browser["ok"]) == ("client", 2901, True)

    report = client.get("/api/metrics").json()
    assert set(report) == {"steps", "recent_errors", "recent_calls"}
    assert {step["step"] for step in report["steps"]} == {"opening_llm", "tts", "client"}
    assert set(report["recent_calls"][0]) == CALL_KEYS
    assert client.get("/api/parent/incoming").json() == {"call": None}


def test_call_now_covers_only_scheduled_medicines(agent):
    unscheduled = MEDICINE | {"name": "Crocin", "times": []}
    client.put("/api/setup", json=SETUP | {"medicines": [unscheduled]})
    refused = client.post("/api/calls")
    assert (refused.status_code, "daily time" in refused.json()["detail"]) == (400, True)
    assert client.get("/api/setup").json()["setup_saved_at"] is None

    client.put("/api/setup", json=SETUP | {"medicines": [MEDICINE, unscheduled]})
    call_id = client.post("/api/calls").json()["call_id"]
    assert calls.detail(call_id)["medicines"] == "Amlodipine 5 mg"


def test_an_old_database_gains_the_new_column():
    with db.connect() as conn:
        conn.execute("ALTER TABLE family DROP COLUMN setup_saved_at")
    db.init()
    assert client.get("/api/setup").json()["setup_saved_at"] is None


def test_summary_percentiles():
    for ms in range(1, 101):
        metrics.record(1, 1, "stt", ms, ok=ms != 100, detail="boom")
    assert metrics.summary() == [
        {"step": "stt", "count": 100, "errors": 1, "p50_ms": 50, "p95_ms": 95, "max_ms": 100}
    ]


def test_hangup_and_decline(agent, ring):
    for action in ("hangup", "decline"):
        assert client.post(f"/api/calls/{ring()}/{action}").json() == {"ok": True}


def test_error_mapping(agent, ring, monkeypatch):
    for path in ("decline", "hangup"):
        assert client.post(f"/api/calls/999/{path}").status_code == 404
    assert client.get("/api/calls/999/trace").status_code == 404
    assert client.post("/api/calls/999/client-timing", json=TIMING).status_code == 404
    call_id = ring()
    calls.answer(call_id)
    assert client.post(f"/api/calls/{call_id}/decline").status_code == 409

    def broken(data, filename):
        raise sarvam.SarvamError("Sarvam extract failed.")

    monkeypatch.setattr(sarvam, "extract_prescription", broken)
    response = client.post("/api/prescription", files={"file": ("p.png", b"x", "image/png")})
    assert (response.status_code, response.json()) == (502, {"detail": "Sarvam extract failed."})


@pytest.mark.parametrize("bug", [KeyError("secret"), ValueError("secret"), LookupError("secret")])
def test_a_bug_is_a_500_without_internals(monkeypatch, bug):
    def week():
        raise bug

    monkeypatch.setattr(calls, "week", week)
    response = client.get("/api/week")
    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong on our side."}


def test_upload_limit(monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 1024 * 1024)
    big = b"x" * (1024 * 1024 + 1)
    photo = client.post("/api/prescription", files={"file": ("p.png", big, "image/png")})
    assert (photo.status_code, "too large" in photo.json()["detail"]) == (400, True)
    text = client.post("/api/prescription", files={"file": ("p.txt", b"x", "text/plain")})
    assert text.status_code == 400


def test_extraction_is_timed_and_fits_the_setup_limits(monkeypatch):
    found = {"name": "A", "dose": "d" * 99, "times": ["08:00"], "notes": "n" * 999}
    monkeypatch.setattr(sarvam, "extract_prescription", lambda data, filename: [found])
    response = client.post("/api/prescription", files={"file": ("p.png", b"x", "image/png")})
    [medicine] = response.json()["medicines"]
    assert medicine["purpose"] == ""
    assert client.put("/api/setup", json=SETUP | {"medicines": [medicine]}).status_code == 200
    [event] = client.get("/api/metrics").json()["steps"]
    assert event["step"] == "extract"


@pytest.mark.parametrize(
    "change",
    [
        {"lang": "fr-FR"},
        {"parent_name": "p" * 41},
        {"phone": "9" * 21},
        {"phone": "call me"},
        {"child_name": "c" * 41},
        {"medicines": [MEDICINE] * 21},
        {"medicines": [MEDICINE | {"name": "  "}]},
        {"medicines": [MEDICINE | {"name": "n" * 61}]},
        {"medicines": [MEDICINE | {"dose": "d" * 41}]},
        {"medicines": [MEDICINE | {"purpose": "p" * 41}]},
        {"medicines": [MEDICINE | {"notes": "n" * 201}]},
        {"medicines": [MEDICINE | {"times": ["8pm"]}]},
        {"medicines": [MEDICINE | {"times": ["08:00"] * 7}]},
    ],
)
def test_setup_rejects_bad_input(change):
    response = client.put("/api/setup", json=SETUP | change)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_call_needs_medicines():
    assert client.post("/api/calls").status_code == 400


def test_frontend_not_built(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "WEB_DIST", tmp_path / "missing")
    for path in ("/", "/parent", "/debug"):
        assert "./run.sh" in client.get(path).text
    assert client.get("/api/nope").status_code == 404


def test_frontend_served_with_spa_fallback(monkeypatch, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("APP")
    (dist / "assets" / "app.js").write_text("JS")
    (dist / "sample-prescription.png").write_bytes(b"PNG")
    (tmp_path / "secret.txt").write_text("SECRET")
    monkeypatch.setattr(config, "WEB_DIST", dist)
    for path in ("/", "/parent", "/debug", "/%2e%2e/secret.txt"):
        assert client.get(path).text == "APP"
    assert client.get("/assets/app.js").text == "JS"
    assert client.get("/sample-prescription.png").content == b"PNG"
    assert client.get("/assets/gone.js").status_code == 404
    assert client.get("/api/nope").json() == {"detail": "Not found."}


def test_passcode_guards_the_api_when_set(monkeypatch):
    monkeypatch.setattr(config, "PASSCODE", "open-sesame")
    assert client.get("/api/setup").status_code == 401
    assert client.get("/api/setup", headers={"X-Passcode": "wrong"}).status_code == 401
    assert client.get("/api/setup", headers={"X-Passcode": "open-sesame"}).status_code == 200
    assert client.get("/api/setup?key=open-sesame").status_code == 200
    assert client.get("/api/health").status_code == 200  # the page needs it before it has a passcode
    assert client.post("/api/phone/webhook", json={}).status_code != 401  # guarded by its own token
    assert client.get("/").status_code == 200  # the pages themselves are not secret
    with pytest.raises(Exception), client.websocket_connect("/api/calls/1/live"):
        pass


def _routes() -> set[tuple[str, str]]:
    """(method, path) of every route the app serves or can serve, so a new one is covered by itself."""
    served = {
        (method.upper(), path) for path, methods in app.openapi()["paths"].items() for method in methods
    }
    hosted = {(method, route.path) for route in live_start.router.routes for method in route.methods}
    return served | hosted


def test_every_route_needs_the_passcode(monkeypatch):
    monkeypatch.setattr(config, "PASSCODE", "open-sesame")
    assert OPEN_PATHS == {"/api/health", "/api/phone/webhook"}  # widening this needs a reason
    guarded = [(method, path) for method, path in _routes() if path not in OPEN_PATHS]
    assert ("POST", "/api/calls/{call_id}/live-start") in guarded and len(guarded) > 10
    for method, path in guarded:
        assert path.startswith("/api/"), f"{path} is outside /api, where nothing asks for the passcode"
        assert client.request(method, path.replace("{call_id}", "1")).status_code == 401, (method, path)


def test_every_websocket_needs_the_passcode(monkeypatch):
    monkeypatch.setattr(config, "PASSCODE", "open-sesame")
    sockets = [route.path for route in api.router.routes if not hasattr(route, "methods")]
    assert sockets
    for path in sockets:
        with pytest.raises(WebSocketDisconnect) as refused:
            with client.websocket_connect(path.replace("{call_id}", "1") + "?key=wrong"):
                pass
        assert refused.value.code == 4401, path
