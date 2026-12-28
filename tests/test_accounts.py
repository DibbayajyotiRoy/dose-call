"""Accounts: isolation between them, sign-in, limits and the owner's usage page. Both stores."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import httpx
import pytest
from fastapi import FastAPI, WebSocketDisconnect
from fastapi.testclient import TestClient

from app import accounts, calls, config, db, limits, live_start, metrics, phone, sarvam, scheduler, store
from app.main import OPEN_PATHS, SignIn, app
from app.store import dynamo
from tests.test_api import _routes
from tests.test_calls import _inline
from tests.test_phone import sarvam_phone  # noqa: F401  (fixture: phone calls on, Sarvam faked)
from tests.test_store import backend, dynamodb  # noqa: F401  (fixtures: both stores)

PASSWORD = "correct-horse"
NUMBER = "+91 98300-00000"
MEDICINE = {"name": "Zyxopril", "dose": "5 mg", "purpose": "heart", "times": ["08:00"], "notes": ""}
TIMING = {
    "turn": 1, "record_ms": 1, "speech_detected": True, "audio_bytes": 1,
    "round_trip_ms": 1, "silence_to_audio_ms": 1,
}
anyone = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def both_stores(backend, clock, agent):  # noqa: F811
    pass


class User:
    """One signed-up account, talked to through the API."""

    def __init__(self, username: str, **extra):
        response = anyone.post("/api/accounts", json={"username": username, "password": PASSWORD} | extra)
        assert response.status_code == 201, response.text
        self.token, self.username = response.json()["token"], response.json()["username"]
        self.auth = {"Authorization": f"Bearer {self.token}"}
        self.client = TestClient(app, raise_server_exceptions=False, headers=self.auth)
        self.id = accounts.resolve(self.token)

    def setup(self, parent="Ma", phone="", child=""):
        body = {
            "parent_name": parent, "lang": "bn-IN", "child_name": child, "phone": phone,
            "consent": True, "medicines": [MEDICINE],
        }
        response = self.client.put("/api/setup", json=body)
        assert response.status_code == 200, response.text
        return response.json()

    def call(self):
        return self.client.post("/api/calls")

    def end(self, call_id: int) -> None:
        with store.as_account(self.id):
            row = store.current().get_call(call_id)
            store.current().update_call(call_id, {"status": "done"}, status=row["status"])

    def detail(self, call_id: int) -> dict:
        with store.as_account(self.id):
            return calls.detail(call_id)

    def events(self, call_id: int, step: str) -> list[dict]:
        with store.as_account(self.id):
            return [event for event in metrics.events(call_id) if event["step"] == step]


# --- isolation --------------------------------------------------------------------

def test_no_account_means_no_rows():
    with store.as_account(None):
        for work in (
            lambda: store.current().get_family(), lambda: store.current().get_medicines(),
            lambda: store.current().open_calls(), lambda: store.current().get_call(1),
            lambda: store.current().recent_events(1), lambda: store.current().delete_data(),
            lambda: store.current().create_call({}), calls.week, calls.ringing,
        ):
            with pytest.raises(store.NoAccount):
                work()


def test_no_route_shows_or_changes_anothers_data():
    asha, bela = User("asha"), User("bela")
    asha.setup(parent="Ammaji", phone=NUMBER, child="Asha")
    call_id = asha.call().json()["call_id"]
    with store.as_account(asha.id):
        calls.answer(call_id)
    saved, row = asha.client.get("/api/setup").json(), asha.detail(call_id)
    hosted = FastAPI()
    hosted.include_router(live_start.router)
    hosted.add_middleware(SignIn)
    hosted.add_exception_handler(calls.UnknownCall, app.exception_handlers[calls.UnknownCall])
    live = TestClient(hosted, raise_server_exceptions=False, headers=bela.auth)

    # every guarded route, as bela; a new route fails here until it is added
    expected = {
        ("GET", "/api/setup"): (None, 200),
        ("GET", "/api/people"): (None, 200),
        ("DELETE", "/api/people/{person_id}"): (None, 409),  # bela's only one
        ("GET", "/api/parent/incoming"): (None, 200),
        ("GET", "/api/week"): (None, 200),
        ("GET", "/api/week/summary"): (None, 200),
        ("GET", "/api/note"): (None, 200),
        ("PUT", "/api/note"): ({"text": ""}, 422),
        ("DELETE", "/api/note"): (None, 200),
        ("POST", "/api/note/dictate"): (None, 422),
        ("PUT", "/api/stop"): ({"days": None}, 200),  # stops bela's own calls only
        ("DELETE", "/api/stop"): (None, 200),
        ("GET", "/api/metrics"): (None, 200),
        ("GET", "/api/me"): (None, 200),
        ("GET", "/api/agent-key"): (None, 200),
        ("POST", "/api/agent-key"): (None, 201),
        ("DELETE", "/api/agent-key"): (None, 200),
        ("GET", "/api/config/phone"): (None, 200),
        ("GET", "/api/calls/{call_id}/trace"): (None, 404),
        ("GET", "/api/calls/{call_id}/recording"): (None, 404),
        ("POST", "/api/calls/{call_id}/decline"): (None, 404),
        ("POST", "/api/calls/{call_id}/hangup"): (None, 404),
        ("POST", "/api/calls/{call_id}/client-timing"): (TIMING, 404),
        ("POST", "/api/calls/{call_id}/live-start"): (None, 404),
        ("POST", "/api/calls"): (None, 400),  # nothing of asha's to ring about
        ("POST", "/api/prescription"): (None, 422),
        ("PUT", "/api/setup"): ({"parent_name": "Didi", "lang": "hi-IN", "medicines": []}, 200),
        ("DELETE", "/api/me"): ({"password": PASSWORD}, 200),
        ("POST", "/api/logout"): (None, 401),  # after the delete: nothing left to sign out of
    }
    assert set(expected) == {route for route in _routes() if route[1] not in OPEN_PATHS}
    for (method, path), (body, status) in expected.items():
        if path == "/api/me" and method == "DELETE":
            with anyone.websocket_connect(f"/api/calls/{call_id}/live?token={bela.token}") as socket:
                socket.send_json({"type": "start"})
                assert socket.receive_json()["code"] == "unavailable"
        url = path.replace("{call_id}", str(call_id)).replace("{person_id}", "1")
        who = live if path.endswith("live-start") else bela.client
        response = who.request(method, url, **({"json": body} if body else {}))
        assert response.status_code == status, (method, path, response.text)
        for secret in ("Ammaji", "Zyxopril", "asha", "98300"):
            assert secret not in response.text, (method, path)

    assert asha.client.get("/api/setup").json() == saved
    assert asha.detail(call_id) == row
    assert asha.client.get("/api/week").json()["calls"][0]["status"] == "active"


def test_two_accounts_can_be_on_a_call_at_once_and_ids_never_cross():
    asha, bela = User("asha"), User("bela")
    asha.setup(parent="Ammaji")
    bela.setup(parent="Didi")
    first, second = asha.call().json()["call_id"], bela.call().json()["call_id"]
    assert max(first, second) < 2**53  # it goes to JavaScript as a number
    assert asha.client.get("/api/parent/incoming").json()["call"]["parent_name"] == "Ammaji"
    assert bela.client.get("/api/parent/incoming").json()["call"]["parent_name"] == "Didi"
    assert bela.client.post(f"/api/calls/{second}/decline").status_code == 200
    assert asha.detail(first)["status"] == "ringing"
    assert "Didi" not in asha.client.get(f"/api/calls/{first}/trace").text


def test_an_opening_prepared_for_one_account_is_not_given_to_another(monkeypatch):
    monkeypatch.setattr(calls, "_in_background", _inline)
    asha, bela = User("asha"), User("bela")
    asha.setup(parent="Ammaji")
    bela.setup(parent="Didi")
    ids = [user.call().json()["call_id"] for user in (asha, bela)]
    for user, call_id, parent in ((bela, ids[1], "Didi"), (asha, ids[0], "Ammaji")):
        with store.as_account(user.id):
            assert calls.answer(call_id)["agent_text"].startswith(parent)


def test_a_webhook_for_one_account_cannot_name_another(sarvam_phone):  # noqa: F811
    asha, bela = User("asha"), User("bela")
    asha.setup(phone=NUMBER)
    call_id = asha.call().json()["call_id"]
    sent = json.loads(sarvam_phone["requests"][-1].content)
    metadata = sent["webhook_config"]["metadata"]
    assert metadata["account"] == asha.id
    assert sent["app_config"]["agent_variables"]["child_name"] == "asha"  # none was given

    for account in (bela.id, "", None, "a#b", 5):
        forged = {"status": "no_answer", "webhook_config": {"metadata": metadata | {"account": account}}}
        url = f"/api/phone/webhook?token={metadata['token']}"
        assert anyone.post(url, json=forged).status_code == 403, account
    assert asha.detail(call_id)["status"] == "ringing"


def test_the_scheduler_rings_every_account_and_one_failing_stops_nobody(monkeypatch, clock):
    users = [User("asha"), User("bela"), User("chitra")]
    for user in users:
        user.setup()
    clock.tick(minutes=1)
    real = calls.expire_unanswered

    def broken(now=None):
        if store.account_id() == users[0].id:
            raise RuntimeError("boom")
        real(now)

    monkeypatch.setattr(calls, "expire_unanswered", broken)
    scheduler.tick_all(clock.now)
    ringing = [user.client.get("/api/parent/incoming").json()["call"] is not None for user in users]
    assert ringing == [False, True, True]


# --- signing in ---------------------------------------------------------------------

@pytest.mark.parametrize("change", [
    {"username": "ab"}, {"username": "a" * 25}, {"username": "a b c"}, {"username": "রিয়া"},
    {"password": "short"}, {"password": "x" * 129},
])
def test_a_bad_name_or_password_is_refused(change):
    body = {"username": "asha", "password": PASSWORD} | change
    response = anyone.post("/api/accounts", json=body)
    assert response.status_code == 422 and isinstance(response.json()["detail"], str)


def test_sign_up_log_in_log_out(clock):
    asha = User("Asha")
    assert asha.username == "asha"
    taken = anyone.post("/api/accounts", json={"username": "ASHA", "password": PASSWORD})
    assert taken.status_code == 409
    kept = str(store.current().records("SESSION") + store.current().records("ACCOUNT"))
    assert asha.token not in kept and PASSWORD not in kept

    wrong = anyone.post("/api/login", json={"username": "asha", "password": "not-the-one"})
    unknown = anyone.post("/api/login", json={"username": "nobody", "password": PASSWORD})
    assert (wrong.status_code, unknown.status_code) == (401, 401)
    assert wrong.json() == unknown.json()

    token = anyone.post("/api/login", json={"username": "asha", "password": PASSWORD}).json()["token"]
    other = {"Authorization": f"Bearer {token}"}
    assert anyone.get("/api/me", headers=other).json() == {"username": "asha", "guest": False, "phone_calls_left_today": 6}
    assert anyone.post("/api/logout", headers=other).json() == {"ok": True}
    assert anyone.get("/api/me", headers=other).status_code == 401
    assert asha.client.get("/api/me").status_code == 200  # the other session is untouched

    clock.tick(days=config.SESSION_DAYS)
    assert asha.client.get("/api/me").status_code == 401


def test_ten_wrong_passwords_lock_the_name_for_a_while(clock):
    User("asha")

    def log_in(password):
        return anyone.post("/api/login", json={"username": "asha", "password": password}).status_code

    assert [log_in(PASSWORD) for _ in range(12)] == [200] * 12  # right ones are not counted
    assert [log_in("wrong-password") for _ in range(10)] == [401] * 10
    assert log_in("wrong-password") == log_in(PASSWORD) == 429
    clock.tick(seconds=config.LOGIN_WINDOW_SECONDS)
    assert log_in(PASSWORD) == 200


def test_delete_my_account_removes_everything_of_mine_only(sarvam_phone):  # noqa: F811
    asha, bela = User("asha"), User("bela")
    asha.setup(phone=NUMBER)
    bela.setup(parent="Didi", phone="+91 98300 00001")
    call_id = asha.call().json()["call_id"]
    bela.call()

    wrong = asha.client.request("DELETE", "/api/me", json={"password": "wrong-password"})
    assert wrong.status_code == 403 and isinstance(wrong.json()["detail"], str)
    assert asha.client.request("DELETE", "/api/me", json={"password": PASSWORD}).json() == {"ok": True}

    assert asha.client.get("/api/me").status_code == 401
    with store.as_account(asha.id):
        backend = store.current()
        assert backend.get_call(call_id) is None and backend.get_medicines() == []
        assert backend.recent_events(10) == [] and backend.open_calls() == []
        assert backend.records(f"NUMBER#{asha.id}") == []
    assert asha.id not in [row["account"] for _, row in store.current().records("SESSION")]
    assert bela.client.get("/api/setup").json()["parent_name"] == "Didi"
    assert len(bela.client.get("/api/week").json()["calls"]) == 1
    User("asha")  # the name is free again


# --- limits ---------------------------------------------------------------------------

def test_a_number_needs_consent():
    asha = User("asha")
    body = {"parent_name": "Ma", "lang": "hi-IN", "phone": NUMBER, "medicines": []}
    refused = asha.client.put("/api/setup", json=body)
    detail = {"detail": "Please confirm they agreed to be called."}
    assert (refused.status_code, refused.json()) == (422, detail)
    assert asha.client.put("/api/setup", json=body | {"phone": ""}).status_code == 200


def _channel(user, response) -> str:
    """The channel of the call just made, which is then ended so the line is free."""
    assert response.status_code == 200, response.text
    call_id = response.json()["call_id"]
    channel = user.detail(call_id)["channel"]
    user.end(call_id)
    return channel


def _scheduled(user) -> tuple[str, str]:
    """("phone" or "not called", why not) of a dose-time call."""
    with store.as_account(user.id):
        call_id = calls.start("08:00", [calls.to_item(MEDICINE)])
    [placed] = user.events(call_id, "phone_placed")
    row = user.detail(call_id)
    assert row["channel"] == "phone"
    if placed["ok"]:
        user.end(call_id)
        return "phone", ""
    assert row["status"] == "unanswered" and row["message"].startswith("We did not call Ma at 08:00. ")
    return "not called", placed["detail"]


def _refused(response, words: str) -> None:
    assert response.status_code == 429 and words in response.json()["detail"], response.text


def test_phone_calls_per_account(sarvam_phone, monkeypatch, clock):  # noqa: F811
    monkeypatch.setattr(config, "PHONE_CALLS_PER_ACCOUNT", 2)
    asha = User("asha")
    asha.setup(phone=NUMBER)
    assert [_channel(asha, asha.call()) for _ in range(2)] == ["phone", "phone"]
    assert asha.client.get("/api/me").json()["phone_calls_left_today"] == 0
    _refused(asha.call(), "today's phone calls")
    channel, why = _scheduled(asha)
    assert channel == "not called" and why.startswith("limit: ")
    assert len(sarvam_phone["requests"]) == 2
    clock.tick(days=1)
    assert _channel(asha, asha.call()) == "phone"


@pytest.mark.parametrize("limit, words", [
    ("PHONE_CALLS_PER_NUMBER", "That number"), ("PHONE_CALLS_PER_DAY", "Dose Call has made"),
])
def test_phone_limits_across_accounts(sarvam_phone, monkeypatch, limit, words):  # noqa: F811
    monkeypatch.setattr(config, limit, 1)
    asha, bela = User("asha"), User("bela")
    asha.setup(phone=NUMBER)
    bela.setup(phone="+919830000000")  # the same telephone, written another way
    assert _channel(asha, asha.call()) == "phone"
    _refused(bela.call(), words)
    assert _scheduled(bela)[0] == "not called"


@pytest.mark.parametrize("hour, minute, channel", [
    (6, 59, "not called"), (7, 0, "phone"), (22, 30, "phone"), (22, 31, "not called"),
])
def test_telephones_ring_only_by_day_in_india(sarvam_phone, clock, hour, minute, channel):  # noqa: F811
    asha = User("asha")
    asha.setup(phone=NUMBER)
    clock.set(2026, 3, 10, hour, minute)
    assert _scheduled(asha)[0] == channel
    if channel == "not called":
        _refused(asha.call(), "7:00 AM")


@pytest.mark.parametrize("number", ["+1 415 555 0100", "+91 12345 67890", "98300 00000"])
def test_only_indian_mobiles_are_rung(sarvam_phone, number):  # noqa: F811
    asha = User("asha")
    asha.setup(phone=number)
    response = asha.call()
    assert response.status_code == 409 and "Indian mobile" in response.json()["detail"]
    assert _scheduled(asha)[0] == "not called"
    assert sarvam_phone["requests"] == []


def test_five_different_numbers_in_seven_days(sarvam_phone, clock):  # noqa: F811
    asha = User("asha")
    for last in range(config.NUMBERS_PER_ACCOUNT):  # one for each person
        asha.setup(phone=f"+91 98300 0000{last}")
        assert _channel(asha, asha.call()) == "phone"
    asha.setup(phone="+91 98300 00009")
    _refused(asha.call(), "5 different numbers")
    asha.setup(phone="+91 98300 00000")
    assert _channel(asha, asha.call()) == "phone"  # one already rung is fine
    clock.tick(days=config.NUMBER_DAYS)
    asha.setup(phone="+91 98300 00009")
    assert _channel(asha, asha.call()) == "phone"


def test_a_call_that_was_not_placed_is_not_counted(sarvam_phone, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "PHONE_CALLS_PER_ACCOUNT", 1)
    asha = User("asha")
    asha.setup(phone=NUMBER)
    sarvam_phone["response"] = httpx.ConnectError("down")
    failed = asha.detail(asha.call().json()["call_id"])
    assert (failed["status"], failed["message"]) == (
        "unanswered", "We could not place the call to Ma. Please call them.")
    sarvam_phone["response"] = httpx.Response(200, json={"attempt_id": "a"})
    assert _channel(asha, asha.call()) == "phone"


def test_browser_calls_per_account(monkeypatch, clock):
    monkeypatch.setattr(config, "BROWSER_CALLS_PER_ACCOUNT", 1)
    asha = User("asha")
    asha.setup()
    first = asha.call().json()["call_id"]
    assert asha.call().status_code in (409, 429)
    asha.end(first)
    _refused(asha.call(), "in the browser")
    scheduler.tick_all(clock.now)  # a dose over the limit is logged, not raised
    assert len(asha.client.get("/api/week").json()["calls"]) == 1


def _upload(user):
    return user.client.post("/api/prescription", files={"file": ("p.png", b"x", "image/png")})


def test_prescriptions_per_account_and_in_total(monkeypatch):
    monkeypatch.setattr(sarvam, "extract_prescription", lambda data, filename: [])
    monkeypatch.setattr(config, "PRESCRIPTIONS_PER_ACCOUNT", 2)
    monkeypatch.setattr(config, "PRESCRIPTIONS_PER_DAY", 3)
    asha, bela = User("asha"), User("bela")
    assert [_upload(asha).status_code for _ in range(3)] == [200, 200, 429]
    assert [_upload(bela).status_code for _ in range(2)] == [200, 429]


def test_sign_ups_per_address_ignore_forwarded_headers(monkeypatch):
    def sign_up(name, address="10.0.0.1", **headers):
        client = TestClient(app, client=(address, 1))
        body = {"username": name, "password": PASSWORD}
        return client.post("/api/accounts", json=body, headers=headers)

    monkeypatch.setattr(config, "SIGNUPS_PER_ADDRESS", 5)
    assert [sign_up(f"user{n}").status_code for n in range(5)] == [201] * 5
    _refused(sign_up("user5", **{"X-Forwarded-For": "10.9.9.9"}), "new accounts")
    assert sign_up("user6", address="10.0.0.2").status_code == 201
    everything = str([store.current().records(kind) for kind in ("ACCOUNT", "USER", "USAGE", "SECRET")])
    assert "10.0.0.1" not in everything
    monkeypatch.setattr(config, "SIGNUPS_PER_DAY", 6)
    _refused(sign_up("user7", address="10.0.0.3"), "new accounts")


@pytest.fixture
def one_at_a_time(monkeypatch):
    """moto applies writes from several threads with no isolation; DynamoDB serializes them."""
    if config.STORE != "dynamodb":
        return
    client, lock = dynamo._client(), threading.Lock()
    real = client._make_api_call

    def call(*args):
        with lock:
            return real(*args)

    monkeypatch.setattr(client, "_make_api_call", call)


def _together(*work) -> list:
    """Run each at the same moment."""
    barrier = threading.Barrier(len(work))

    def go(one):
        barrier.wait()
        return one()

    with ThreadPoolExecutor(len(work)) as pool:
        return list(pool.map(go, work))


def test_two_requests_at_the_edge_cannot_both_pass(sarvam_phone, one_at_a_time, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sarvam, "extract_prescription", lambda data, filename: [])
    monkeypatch.setattr(config, "PRESCRIPTIONS_PER_ACCOUNT", 1)
    monkeypatch.setattr(config, "PHONE_CALLS_PER_DAY", 1)
    asha, bela = User("asha"), User("bela")
    asha.setup(phone=NUMBER)
    bela.setup(phone="+91 98300 00001")

    uploads = _together(lambda: _upload(asha), lambda: _upload(asha))
    assert sorted(response.status_code for response in uploads) == [200, 429]
    rung = _together(asha.call, bela.call)
    assert sorted(response.status_code for response in rung) == [200, 429]
    assert len(sarvam_phone["requests"]) == 1


def test_a_counter_never_passes_its_limit(one_at_a_time):
    mine = store.current()
    results = _together(*[lambda: mine.take([("edge", 3), ("other", 100)])] * 8)
    assert sorted(results, key=str) == [0] * 5 + [None] * 3
    assert (mine.count("edge"), mine.count("other")) == (3, 3)


# --- stop calling me ------------------------------------------------------------------

def _stop(state):
    sent = json.loads(state["requests"][-1].content)["webhook_config"]
    variables = {"outcome": "taken", "summary": "Ma took it.", "stop_calls": "yes"}
    payload = {"status": "connected", "final_agent_variables": variables, "webhook_config": sent}
    url = f"/api/phone/webhook?token={sent['metadata']['token']}"
    assert anyone.post(url, json=payload).status_code == 200


def test_stop_calls_blocks_the_number_for_everyone(sarvam_phone):  # noqa: F811
    asha, bela = User("asha"), User("bela")
    asha.setup(phone=NUMBER)
    bela.setup(phone=NUMBER)
    call_id = asha.call().json()["call_id"]
    _stop(sarvam_phone)

    row = asha.detail(call_id)
    assert (row["status"], row["outcome"]) == ("done", "problem")
    assert row["message"] == "Ma asked us to stop calling. We will not ring that number again."
    for user in (asha, bela):
        _refused(user.call(), "stop calling")
        assert _scheduled(user)[0] == "not called"
    assert len(sarvam_phone["requests"]) == 1
    assert "98300" not in str(store.current().records("BLOCKED"))


def test_a_stop_that_arrives_late_is_still_obeyed(sarvam_phone, clock):  # noqa: F811
    asha = User("asha")
    asha.setup(phone=NUMBER)
    asha.call()
    clock.tick(seconds=config.PHONE_RESULT_TIMEOUT_SECONDS)
    with store.as_account(asha.id):
        calls.expire_unanswered()
    _stop(sarvam_phone)
    _refused(asha.call(), "stop calling")


# --- recordings -------------------------------------------------------------------------

INTERACTION = "20260310/secret-interaction"


@pytest.fixture
def recorded(sarvam_phone, monkeypatch):  # noqa: F811
    """An answered phone call of asha's, and Sarvam's recordings faked: set ["answer"]."""
    asha = User("asha")
    asha.setup(phone=NUMBER)
    call_id = asha.call().json()["call_id"]
    sent = json.loads(sarvam_phone["requests"][-1].content)["webhook_config"]
    state = {"asked": [], "answer": httpx.Response(200, content=bytes(range(256)) * 10)}

    def handle(request):
        state["asked"].append(request)
        if isinstance(state["answer"], Exception):
            raise state["answer"]
        return state["answer"]

    monkeypatch.setattr(phone, "_client", httpx.Client(transport=httpx.MockTransport(handle)))
    url = f"/api/calls/{call_id}/recording"
    assert asha.client.get(url).status_code == 404  # still ringing
    payload = {
        "status": "connected", "interaction_id": INTERACTION, "webhook_config": sent,
        "final_agent_variables": {"outcome": "taken", "summary": "Ma took it."},
    }
    hook = f"/api/phone/webhook?token={sent['metadata']['token']}"
    assert anyone.post(hook, json=payload).status_code == 200
    return asha, call_id, url, state


def test_a_recording_comes_in_slices_that_join_to_the_file(recorded, monkeypatch):
    asha, call_id, url, state = recorded
    monkeypatch.setattr(config, "RECORDING_PART_BYTES", 1000)
    assert asha.detail(call_id)["has_recording"] is True
    assert asha.client.get("/api/week").json()["calls"][0]["has_recording"] is True
    parts = [asha.client.get(f"{url}?part={part}") for part in range(3)]
    assert b"".join(part.content for part in parts) == state["answer"].content
    for part in parts:
        assert part.headers["content-type"] == "audio/wav"
        assert (part.headers["x-parts"], part.headers["cache-control"]) == ("3", "no-store")
    assert asha.client.get(f"{url}?part=3").status_code == 404
    request = state["asked"][0]
    assert request.url.raw_path.decode() == (
        "/api/analytics/v1/org/ws/app/recordings/20260310%2Fsecret-interaction"
    )
    assert request.headers["X-API-Key"] == "key"


def test_a_recording_is_for_its_own_account_only(recorded):
    asha, call_id, url, state = recorded
    bela = User("bela")
    assert bela.client.get(url).status_code == 404
    assert anyone.get(url).status_code == 401
    assert state["asked"] == []


@pytest.mark.parametrize("answer, status", [
    (httpx.Response(404), 404), (httpx.Response(200), 404), (httpx.Response(500, text=INTERACTION), 502),
    (httpx.Response(403), 502), (httpx.ReadTimeout(f"slow {INTERACTION}"), 502),
])
def test_a_recording_sarvam_does_not_give(recorded, caplog, answer, status):
    asha, call_id, url, state = recorded
    state["answer"] = answer
    with caplog.at_level("INFO"):
        response = asha.client.get(url)
    assert response.status_code == status and isinstance(response.json()["detail"], str)
    if status == 404:
        assert response.json() == {"detail": "No recording for this call."}
    for private in (INTERACTION, "secret-interaction"):
        assert private not in caplog.text + response.text
    assert "X-API-Key" not in caplog.text


def test_a_browser_call_has_no_recording():
    asha = User("asha")
    asha.setup()
    call_id = asha.call().json()["call_id"]
    assert asha.detail(call_id)["has_recording"] is False
    response = asha.client.get(f"/api/calls/{call_id}/recording")
    assert (response.status_code, response.json()) == (404, {"detail": "No recording for this call."})


# --- the owner's page -------------------------------------------------------------------

def _usage(days=7, key="owner-key"):
    return anyone.get(f"/api/admin/usage?days={days}", headers={"X-Admin-Key": key})


def test_the_usage_page_needs_its_own_key(monkeypatch):
    assert _usage().status_code == 404
    monkeypatch.setattr(config, "ADMIN_KEY", "owner-key")
    assert _usage(key="nope").status_code == 403
    assert anyone.get("/api/admin/usage", headers=User("asha").auth).status_code == 403
    assert _usage().status_code == 200
    assert _usage(days=31).status_code == 422


def test_the_usage_page_shows_use_and_nothing_private(sarvam_phone, monkeypatch, clock):  # noqa: F811
    monkeypatch.setattr(config, "ADMIN_KEY", "owner-key")
    monkeypatch.setattr(sarvam, "extract_prescription", lambda data, filename: [MEDICINE])
    android = {"User-Agent": "Mozilla/5.0 (Linux; Android 14)"}
    response = anyone.post("/api/accounts", headers=android, json={
        "username": "asha", "password": PASSWORD, "from": "whatsapp", "tz": "Asia/Calcutta",
    })
    token = response.json()["token"]
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    body = {
        "parent_name": "Ammaji", "lang": "bn-IN", "phone": NUMBER, "consent": True,
        "medicines": [MEDICINE],
    }
    assert client.put("/api/setup", json=body).status_code == 200
    assert client.post("/api/prescription", files={"file": ("p.png", b"x", "image/png")}).status_code == 200
    assert client.post("/api/calls").status_code == 200

    page = _usage()
    report = page.json()
    for private in ("Ammaji", "Zyxopril", "98300", "heart", "testclient", PASSWORD, token):
        assert private not in page.text, private
    assert report["totals"] == {
        "accounts": 2, "guests": 0, "active_today": 2, "phone_calls_today": 1, "browser_calls_today": 0,
        "prescriptions_today": 1,
    }
    assert report["limits"] == {"phone_calls_per_day": 40}
    row = next(row for row in report["accounts"] if row["username"] == "asha")
    assert row == {
        "username": "asha", "guest": False, "joined_at": "2026-03-10T08:00:00+05:30", "people": 1,
        "last_seen_at": "2026-03-10T08:00:00+05:30", "region": "Asia/Kolkata", "device": "Android",
        "from": "whatsapp", "logins": 0, "prescriptions": 1, "phone_calls": 1, "browser_calls": 0,
        "agent_uses": 0, "notes": 0, "parent_lang": "bn-IN", "phone_masked": "+91 ****** 0000",
        "child_phone_masked": "",
    }
    assert sorted(one["action"] for one in report["recent"]) == [
        "phone_call", "read_prescription", "saved_setup", "signed_up",
    ]
    assert set(report["recent"][0]) == {"at", "username", "action", "region", "device"}
    assert datetime.fromisoformat(report["recent"][0]["at"]).utcoffset().total_seconds() == 19800

    clock.tick(seconds=1)
    client.request("DELETE", "/api/me", json={"password": PASSWORD})
    after = _usage().json()
    assert [one["username"] for one in after["accounts"]] == ["tester"]
    assert after["recent"][0]["action"] == "deleted_account"

    clock.tick(days=2)
    later = _usage(days=1).json()
    assert later["recent"] == [] and [one["username"] for one in later["accounts"]] == ["tester"]


def test_a_failure_to_record_use_breaks_nothing(monkeypatch):
    real = store.current().add_record

    def broken(kind, key, data):
        if kind == "USAGE":
            raise RuntimeError("table is busy")
        return real(kind, key, data)

    monkeypatch.setattr(store.current(), "add_record", broken)
    asha = User("asha")
    asha.setup()
    assert asha.call().status_code == 200


def test_the_secret_is_made_once_and_never_empty():
    first = limits.mac("x")
    assert limits.mac("x") == first
    store.current().update_record("SECRET", "hmac", {"value": ""})
    with pytest.raises(RuntimeError, match="secret is missing"):
        limits.mac("x")


def test_a_websocket_without_a_session_is_closed():
    with pytest.raises(WebSocketDisconnect):
        with anyone.websocket_connect("/api/calls/1/live"):
            pass


OLD_SCHEMA = """
CREATE TABLE family (id INTEGER PRIMARY KEY CHECK (id = 1), parent_name TEXT, lang TEXT, phone TEXT);
CREATE TABLE medicines (id INTEGER PRIMARY KEY, name TEXT, dose TEXT, purpose TEXT, times TEXT, notes TEXT);
CREATE TABLE calls (id INTEGER PRIMARY KEY, date TEXT, dose_time TEXT, medicines TEXT, items TEXT,
    status TEXT, outcome TEXT, message TEXT, transcript TEXT, callback_at TEXT, created_at TEXT,
    updated_at TEXT);
CREATE TABLE call_events (id INTEGER PRIMARY KEY, call_id INTEGER, turn INTEGER, step TEXT, ms INTEGER,
    ok INTEGER, detail TEXT, created_at TEXT);
INSERT INTO family VALUES (1, 'Old Ma', 'hi-IN', '');
INSERT INTO calls VALUES (1, '2026-03-10', '08:00', 'Old', '[]', 'ringing', NULL, NULL, '[]', NULL,
    '2026-03-10 08:00:00', '2026-03-10 08:00:00');
"""


def test_a_database_from_before_accounts_opens_and_its_rows_stay_unreachable(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORE", "sqlite")
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "old.db")
    with db.connect() as conn:
        conn.executescript(OLD_SCHEMA)
    db.init()
    db.init()
    asha = User("asha")
    assert asha.client.get("/api/setup").json()["parent_name"] == "Ma"
    assert asha.client.get("/api/week").json() == {"calls": []}
    assert asha.client.get("/api/calls/1/trace").status_code == 404
    asha.setup()
    assert asha.call().status_code == 200  # the old ringing call does not hold anyone's line
    with db.connect() as conn:
        assert conn.execute("SELECT parent_name FROM family").fetchone()[0] == "Old Ma"
