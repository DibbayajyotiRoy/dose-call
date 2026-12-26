"""The AppSync Events side of a live call, with AppSync, Lambda and Sarvam faked."""
import asyncio
import base64
import json

import pytest
from fastapi import FastAPI, WebSocketDisconnect
from fastapi.testclient import TestClient

from app import calls, config, events, live_start
from app.aws import session


class FakeAppSync:
    """The other end of the session's WebSocket."""

    def __init__(self):
        self.sent, self.published, self.closed = [], [], False
        self.incoming: asyncio.Queue = asyncio.Queue()
        self.on_event = lambda event: None

    async def send(self, raw):
        message = json.loads(raw)
        self.sent.append(message)
        if message["type"] == "connection_init":
            self.push({"type": "connection_ack"})
        elif message["type"] == "subscribe":
            self.push({"type": "subscribe_success", "id": message["id"]})
        elif message["type"] == "publish":
            assert len(message["events"]) <= events.BATCH
            for text in message["events"]:
                self.published.append(json.loads(text))
                self.on_event(self.published[-1])

    def push(self, message):
        self.incoming.put_nowait(json.dumps(message))

    def up(self, *sent):
        for event in sent:
            self.push({"type": "data", "id": "1", "event": [json.dumps(event)]})

    async def recv(self):
        return await self.incoming.get()

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.recv()

    async def close(self):
        self.closed = True

    def sequenced(self):
        return [event for event in self.published if "seq" in event]


@pytest.fixture
def appsync(monkeypatch):
    fake = FakeAppSync()

    async def ws_connect(url, subprotocols, close_timeout):
        fake.url, fake.subprotocols = url, subprotocols
        return fake

    monkeypatch.setattr(events, "ws_connect", ws_connect)
    monkeypatch.setattr(config, "EVENTS_HTTP", "http.example")
    monkeypatch.setattr(config, "EVENTS_REALTIME", "live.example")
    monkeypatch.setattr(config, "EVENTS_KEY", "key")
    return fake


def test_connect_authorizes_and_subscribes_to_up(appsync):
    async def scenario():
        await events.connect("/calls/1/abc")

    asyncio.run(scenario())
    assert appsync.url == "wss://live.example/event/realtime"
    protocol, header = appsync.subprotocols
    assert protocol == "aws-appsync-event-ws" and "=" not in header
    decoded = header.removeprefix("header-") + "=="
    assert json.loads(base64.urlsafe_b64decode(decoded)) == {"host": "http.example", "x-api-key": "key"}
    assert appsync.sent[1]["channel"] == "/calls/1/abc/up"


def test_delivery_is_in_order_and_a_lost_event_is_skipped(appsync, monkeypatch):
    monkeypatch.setattr(events, "GAP_SECONDS", 0.05)

    async def scenario():
        socket = await events.connect("/c")
        await socket.accept()
        audio = base64.b64encode(b"pcm!").decode()
        appsync.up({"seq": 1, "audio": audio}, {"ping": True}, {"seq": 0, "json": {"type": "start"}})
        appsync.up({"seq": 0, "json": {"type": "again"}}, {"seq": 3, "json": {"type": "mute"}})  # 2 is lost
        frames = [await asyncio.wait_for(socket.receive(), 1) for _ in range(3)]
        appsync.up({"seq": 4, "close": True})
        frames.append(await asyncio.wait_for(socket.receive(), 1))
        with pytest.raises(WebSocketDisconnect):
            await socket.send_json({"type": "late"})
        await socket.close()
        return frames

    start, audio, mute, gone = asyncio.run(scenario())
    assert json.loads(start["text"]) == {"type": "start"}
    assert audio["bytes"] == b"pcm!"
    assert json.loads(mute["text"]) == {"type": "mute"}
    assert gone == {"type": "websocket.disconnect"}


def test_audio_is_joined_and_split_and_close_flushes(appsync):
    small, big = b"\x01\x02" * 10, bytes(range(256)) * 200

    async def scenario():
        socket = await events.connect("/c")
        await socket.accept()
        await socket.send_json({"type": "agent"})
        for _ in range(100):
            await socket.send_bytes(small)
        await socket.send_bytes(big)
        await socket.send_json({"type": "audio_end"})
        await socket.close()

    asyncio.run(scenario())
    sent = appsync.sequenced()
    assert [event["seq"] for event in sent] == list(range(len(sent)))
    assert sent[0]["json"] == {"type": "agent"} and sent[-1] == {"seq": len(sent) - 1, "close": True}
    chunks = [base64.b64decode(event["audio"]) for event in sent if "audio" in event]
    assert b"".join(chunks) == small * 100 + big
    assert [len(chunk) for chunk in chunks[:-1]] == [events.MAX_AUDIO] * (len(chunks) - 1)
    assert sent[-2]["json"] == {"type": "audio_end"} and appsync.closed
    assert {m["channel"] for m in appsync.sent if m["type"] == "publish"} == {"/c/down"}


def test_a_silent_browser_is_gone(appsync, monkeypatch):
    monkeypatch.setattr(events, "PING_SECONDS", 0.02)
    monkeypatch.setattr(events, "SILENCE_SECONDS", 0.05)

    async def scenario():
        socket = await events.connect("/c")
        await socket.accept()
        appsync.up({"ping": True})
        frame = await asyncio.wait_for(socket.receive(), 1)
        await socket.close()
        return frame

    assert asyncio.run(scenario()) == {"type": "websocket.disconnect"}


def test_session_runs_the_call_and_then_drains(appsync, ring, monkeypatch):
    """The browser answers the first ping with `start`, then hangs up."""
    order = []
    monkeypatch.setattr(calls, "drain", lambda: order.append("drained"), raising=False)
    call_id = ring()

    def browser(event):
        if event == {"ping": True} and not order:
            order.append("heard ping")
            appsync.up({"seq": 0, "json": {"type": "hangup"}})

    appsync.on_event = browser
    session.handler({"call_id": call_id, "channel": "/c"}, None)
    assert order == ["heard ping", "drained"]
    assert calls.detail(call_id)["status"] == "unanswered"  # hung up while ringing
    assert appsync.sequenced()[-1]["close"] is True and appsync.closed


def test_live_start_invokes_the_session(ring, monkeypatch):
    invoked = []

    class Lambda:
        def invoke(self, **kwargs):
            invoked.append(kwargs)

    monkeypatch.setattr(live_start.boto3, "client", lambda name: Lambda())
    monkeypatch.setattr(config, "SESSION_FUNCTION", "dose-session")
    app = FastAPI()
    app.include_router(live_start.router)
    client = TestClient(app)
    call_id = ring()

    channel = client.post(f"/api/calls/{call_id}/live-start").json()["channel"]
    prefix, secret = channel.rsplit("/", 1)
    assert prefix == f"/calls/{call_id}" and len(secret) == 32
    [call] = invoked
    assert (call["FunctionName"], call["InvocationType"]) == ("dose-session", "Event")
    assert json.loads(call["Payload"]) == {"call_id": call_id, "channel": channel}

    calls.decline(call_id)
    with pytest.raises(calls.WrongState):
        client.post(f"/api/calls/{call_id}/live-start")
    assert len(invoked) == 1
