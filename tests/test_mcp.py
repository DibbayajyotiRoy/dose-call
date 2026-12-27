"""The MCP endpoint and the personal keys that open it. Both stores."""
import json

import pytest

from app import accounts, calls, config, mcp, store
from tests.test_accounts import NUMBER, PASSWORD, User, anyone, both_stores  # noqa: F401
from tests.test_phone import sarvam_phone  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401

TOOLS = ["get_people", "get_schedule", "get_today", "get_week", "set_medicine_times", "leave_note", "call_parent_now"]


class Agent(User):
    """A signed-up account with an agent key."""

    def __init__(self, username: str):
        super().__init__(username)
        response = self.client.post("/api/agent-key")
        assert response.status_code == 201, response.text
        self.key = response.json()["key"]

    def rpc(self, method: str, params=None, key=None):
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        return anyone.post("/mcp", json=body, headers=_bearer(key or self.key))

    def tool(self, name: str, **arguments) -> tuple[bool, str]:
        """(failed, text)."""
        result = self.rpc("tools/call", {"name": name, "arguments": arguments}).json()["result"]
        return result["isError"], result["content"][0]["text"]

    def read(self, name: str, **arguments) -> dict:
        failed, text = self.tool(name, **arguments)
        assert not failed, text
        return json.loads(text)


def _bearer(key: str) -> dict:
    return {"Authorization": f"Bearer {key}"}


# --- keys -----------------------------------------------------------------------------

def test_a_key_is_shown_once_replaced_and_revoked():
    asha = Agent("asha")
    assert asha.key.startswith("dc_") and len(asha.key) > 40
    made = asha.client.get("/api/agent-key").json()
    assert list(made) == ["created_at"] and len(made["created_at"]) == 19
    kept = str([store.current().records(kind) for kind in ("AGENTKEY", "ACCOUNT")])
    assert asha.key not in kept

    new = asha.client.post("/api/agent-key").json()["key"]
    assert asha.rpc("ping").status_code == 401
    assert asha.rpc("ping", key=new).status_code == 200
    assert len(store.current().records("AGENTKEY")) == 1

    for _ in range(2):  # also fine with none
        assert asha.client.delete("/api/agent-key").json() == {"ok": True}
    assert asha.client.get("/api/agent-key").json() == {"created_at": None}
    assert asha.rpc("ping", key=new).status_code == 401
    assert store.current().records("AGENTKEY") == []


def test_a_deleted_accounts_key_is_gone():
    asha = Agent("asha")
    asha.client.request("DELETE", "/api/me", json={"password": PASSWORD})
    assert asha.rpc("ping").status_code == 401
    assert store.current().records("AGENTKEY") == []


def test_a_key_opens_only_mcp_and_a_session_never_does():
    asha = Agent("asha")
    for path in ("/api/setup", "/api/me", "/api/week", "/api/agent-key"):
        assert anyone.get(path, headers=_bearer(asha.key)).status_code == 401, path
    assert asha.rpc("ping", key=asha.token).status_code == 401
    assert asha.rpc("ping", key="dc_nope").status_code == 401
    missing = anyone.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert missing.status_code == 401 and isinstance(missing.json()["detail"], str)
    assert anyone.post(f"/mcp?token={asha.key}", json={}).status_code == 401


def test_each_key_sees_and_changes_only_its_own_account():
    asha, bela = Agent("asha"), Agent("bela")
    asha.setup(parent="Ammaji")
    bela.setup(parent="Didi")
    asha.read("call_parent_now")
    assert bela.read("get_schedule")["parent_name"] == "Didi"
    assert bela.read("get_week") == {"calls": []} and bela.read("get_today")["calls"] == []
    bela.read("set_medicine_times", medicine="Zyxopril", times=["21:00"])
    assert asha.read("get_schedule")["medicines"][0]["times"] == ["08:00"]


# --- tools ----------------------------------------------------------------------------

def test_the_tools_are_listed_with_strict_schemas():
    tools = Agent("asha").rpc("tools/list").json()["result"]["tools"]
    assert [tool["name"] for tool in tools] == TOOLS
    for tool in tools:
        assert tool["inputSchema"]["additionalProperties"] is False
        assert tool["annotations"]["readOnlyHint"] is tool["name"].startswith("get_")
    assert "real phone call" in tools[-1]["description"]


def test_reading_and_calling_never_shows_the_number(sarvam_phone):  # noqa: F811
    asha = Agent("asha")
    asha.setup(phone=NUMBER)
    schedule = asha.read("get_schedule")
    assert (schedule["language"], schedule["calls_ring"]) == ("Bengali", "their telephone")
    assert schedule["phone_calls_left_today"] == 6
    assert asha.read("call_parent_now")["ringing"] == "their telephone"
    today, week = asha.read("get_today"), asha.read("get_week")
    assert today["doses"] == [{"time": "08:00", "medicines": ["Zyxopril 5 mg"], "status": "ringing"}]
    assert today["calls"] == week["calls"] and "transcript" not in week["calls"][0]
    outputs = [asha.tool(name) for name in TOOLS if name != "leave_note"]
    outputs.append(asha.tool("set_medicine_times", medicine="zyxopril", times=["09:00"]))
    outputs.append(asha.tool("set_medicine_times", medicine="x", times=[]))
    assert "98300" not in str(outputs)


def test_without_phone_calls_it_rings_the_browser():
    asha = Agent("asha")
    asha.setup()
    assert asha.read("get_schedule")["calls_ring"] == "the browser page"
    assert asha.read("call_parent_now")["ringing"] == "the browser page"
    assert asha.tool("call_parent_now") == (True, "A call is already in progress.")


def test_nothing_to_call_about_is_a_plain_refusal():
    failed, text = Agent("asha").tool("call_parent_now")
    assert failed and text.startswith("Add a medicine")


def test_call_limits_apply_to_the_agent(sarvam_phone, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "PHONE_CALLS_PER_ACCOUNT", 1)
    asha = Agent("asha")
    asha.setup(phone=NUMBER)
    asha.end(asha.read("call_parent_now")["call_id"])
    failed, text = asha.tool("call_parent_now")
    assert failed and "today's phone calls" in text
    assert len(sarvam_phone["requests"]) == 1


def test_setting_times_changes_nothing_else():
    asha = Agent("asha")
    asha.setup(parent="Ammaji", phone=NUMBER, child="Asha")
    before = asha.client.get("/api/setup").json()
    done = asha.read("set_medicine_times", medicine=" ZYXOPRIL ", times=["21:00", "07:30", "21:00"])
    assert done == {"medicine": "Zyxopril", "times": ["07:30", "21:00"]}
    before["medicines"][0]["times"] = ["07:30", "21:00"]
    assert asha.client.get("/api/setup").json() == before


@pytest.mark.parametrize("arguments", [
    {}, {"medicine": "Zyxopril"}, {"medicine": "Zyxopril", "times": ["25:00"]},
    {"medicine": "Zyxopril", "times": "08:00"},
    {"medicine": "Zyxopril", "times": [f"0{hour}:00" for hour in range(7)]},
    {"medicine": "Zyxopril", "times": [], "phone": "+91 98300 00009"},
    {"medicine": "Unknown", "times": []},
])
def test_bad_arguments_change_nothing(arguments):
    asha = Agent("asha")
    asha.setup()
    before = asha.client.get("/api/setup").json()
    failed, text = asha.tool("set_medicine_times", **arguments)
    assert failed and "98300" not in text
    assert asha.client.get("/api/setup").json() == before


def test_an_unclear_name_lists_the_medicines():
    asha = Agent("asha")
    medicines = [{"name": "Iron", "times": []}, {"name": "iron", "times": []}]
    body = {"parent_name": "Ma", "lang": "hi-IN", "medicines": medicines}
    assert asha.client.put("/api/setup", json=body).status_code == 200
    assert asha.tool("set_medicine_times", medicine="IRON", times=[]) == (
        True, "More than one medicine has that name. The medicines are: Iron, iron."
    )


def test_a_bug_is_logged_and_not_shown(monkeypatch, caplog):
    def broken():
        raise RuntimeError("table secret-name is gone")

    monkeypatch.setattr(calls, "week", broken)
    assert Agent("asha").tool("get_week") == (True, "Something went wrong on our side.")
    assert "secret-name" in caplog.text


def test_the_owner_sees_how_often_an_agent_is_used(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_KEY", "owner-key")
    asha = Agent("asha")
    asha.rpc("tools/list")
    asha.tool("get_week")
    asha.tool("get_schedule")
    report = anyone.get("/api/admin/usage", headers={"X-Admin-Key": "owner-key"}).json()
    assert next(row for row in report["accounts"] if row["username"] == "asha")["agent_uses"] == 2


# --- the protocol ---------------------------------------------------------------------

@pytest.mark.parametrize("asked, given", [
    ("2025-03-26", "2025-03-26"), ("2025-11-25", "2025-11-25"),
    ("2030-01-01", mcp.VERSIONS[0]), (None, mcp.VERSIONS[0]),
])
def test_initialize(asked, given):
    result = Agent("asha").rpc("initialize", {"protocolVersion": asked}).json()["result"]
    assert result["protocolVersion"] == given
    assert result["capabilities"] == {"tools": {}} and result["instructions"]


@pytest.mark.parametrize("raw, status, code", [
    (b"{", 400, -32700), (b"[" * 60000, 400, -32700), (b"\xff", 400, -32700),
    (b'[{"jsonrpc":"2.0","id":1,"method":"ping"}]', 400, -32600), (b"5", 400, -32600),
    (b'{"id":1,"method":"ping"}', 400, -32600), (b'{"jsonrpc":"2.0","id":1,"method":7}', 400, -32600),
    (b'{"jsonrpc":"2.0","id":null,"method":"ping"}', 400, -32600),
    (b'{"jsonrpc":"2.0","id":1,"method":"nope"}', 200, -32601),
    (b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"nope"}}', 200, -32602),
    (b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":[1]}', 200, -32602),
    (b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":["x"]}}', 200, -32602),
])
def test_protocol_errors(raw, status, code):
    asha = Agent("asha")
    response = anyone.post("/mcp", content=raw, headers=_bearer(asha.key))
    assert (response.status_code, response.json()["error"]["code"]) == (status, code), response.text


def test_notifications_ping_and_odd_requests():
    asha = Agent("asha")
    auth = _bearer(asha.key)
    note = anyone.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=auth)
    assert (note.status_code, note.content) == (202, b"")
    assert asha.rpc("ping", params="junk").json()["result"] == {}
    assert asha.rpc("tools/call", {"name": "get_week", "arguments": [1]}).json()["result"]["isError"]
    assert anyone.post("/mcp", content=b" " * (mcp.MAX_BODY_BYTES + 1), headers=auth).status_code == 413
    ping = {"jsonrpc": "2.0", "id": "a", "method": "ping"}
    other_site = auth | {"Origin": "https://evil.example"}
    assert anyone.post("/mcp", json=ping, headers=other_site).status_code == 403
    # a newer client's first request: a 400 makes it fall back to initialize
    newer = anyone.post("/mcp", json=ping, headers=auth | {"MCP-Protocol-Version": "2026-07-28"})
    assert newer.status_code == 400 and newer.json()["id"] == "a"


def test_no_stream_no_session_and_no_sign_in_settings():
    for method in ("GET", "DELETE"):
        assert anyone.request(method, "/mcp").status_code == 405
    for path in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-protected-resource/mcp",
                 "/mcp/.well-known/openid-configuration"):
        response = anyone.get(path)
        assert response.status_code == 404 and "json" in response.headers["content-type"], path


def test_an_account_from_before_agent_keys():
    asha = User("asha")
    assert asha.client.get("/api/agent-key").json() == {"created_at": None}
    assert asha.client.delete("/api/agent-key").status_code == 200
    assert accounts.resolve_agent_key("dc_x") is None
