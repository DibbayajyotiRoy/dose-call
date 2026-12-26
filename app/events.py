"""The live call over AWS AppSync Events, looking to app.live like a FastAPI WebSocket.

A Lambda cannot accept a WebSocket, so browser and session meet on two channels: `<base>/up` and
`<base>/down`. Every event is one JSON object:

    {"seq": n, "json": {...}}      a protocol text message
    {"seq": n, "audio": "<b64>"}   PCM audio
    {"seq": n, "close": true}      this side has hung up the connection
    {"ping": true}                 alive; no seq

`seq` counts from 0 in each direction; AppSync promises no order, so the receiver restores it.

Handshake: the browser is given `<base>`, subscribes to `down` and waits. The session subscribes to
`up` and only then pings, repeating until it hears anything. The browser's first ping is its
"open": it sends `start`. So neither side ever publishes to a channel nobody is listening on yet,
however long the Lambda takes to start.

After that both sides ping, as nothing else tells one side that the other has vanished.
"""
import asyncio
import base64
import json
import logging
import uuid
from collections.abc import Callable

from fastapi import WebSocketDisconnect
from websockets.asyncio.client import connect as ws_connect
from websockets.exceptions import WebSocketException

from app import config

log = logging.getLogger(__name__)

# AppSync allows 25 publish requests a second per connection, 5 events in each, 240 KB per event.
PUBLISH_INTERVAL = 0.042
BATCH = 5
MAX_AUDIO = 12 * 1024  # raw bytes in one event; even, so samples are never split
GAP_SECONDS = 0.5      # a missing event is given this long, then skipped
HELLO_SECONDS = 0.5    # between pings until the browser is heard
PING_SECONDS = 5
SILENCE_SECONDS = 20   # nothing at all from the browser: it has gone
SETUP_SECONDS = 10


class Reorder:
    """Deliver events in `seq` order, without waiting for ever on one that was lost."""

    def __init__(self, deliver: Callable[[dict], None]) -> None:
        self.deliver = deliver
        self.next = 0
        self.waiting: dict[int, dict] = {}
        self.timer: asyncio.TimerHandle | None = None

    def add(self, event: dict) -> None:
        if event["seq"] < self.next:
            return  # late or repeated
        self.waiting[event["seq"]] = event
        self._release()

    def _release(self) -> None:
        moved = False
        while self.next in self.waiting:
            self.deliver(self.waiting.pop(self.next))
            self.next += 1
            moved = True
        if self.timer and (moved or not self.waiting):
            self.timer.cancel()
            self.timer = None
        if self.waiting and not self.timer:
            self.timer = asyncio.get_running_loop().call_later(GAP_SECONDS, self._skip)

    def _skip(self) -> None:
        self.timer = None
        log.warning("events %s..%s never arrived", self.next, min(self.waiting) - 1)
        self.next = min(self.waiting)
        self._release()


def _authorization() -> dict:
    return {"host": config.EVENTS_HTTP, "x-api-key": config.EVENTS_KEY}


async def connect(channel: str) -> "EventsSocket":
    """Open the session's side of `channel`, returning once it is subscribed to `up`."""
    header = base64.urlsafe_b64encode(json.dumps(_authorization()).encode()).decode().rstrip("=")
    async with asyncio.timeout(SETUP_SECONDS):
        ws = await ws_connect(
            f"wss://{config.EVENTS_REALTIME}/event/realtime",
            subprotocols=["aws-appsync-event-ws", f"header-{header}"],
            close_timeout=1,  # AppSync never completes the close handshake; the default waits 10 s
        )
        try:
            await ws.send(json.dumps({"type": "connection_init"}))
            await _expect(ws, "connection_ack")
            await ws.send(json.dumps({
                "type": "subscribe", "id": str(uuid.uuid4()), "channel": f"{channel}/up",
                "authorization": _authorization(),
            }))
            await _expect(ws, "subscribe_success")
        except BaseException:
            await ws.close()
            raise
    return EventsSocket(ws, channel)


async def _expect(ws, kind: str) -> None:
    while True:
        message = json.loads(await ws.recv())
        if message.get("type") == kind:
            return
        if message.get("type", "").endswith("error"):
            raise ConnectionError(f"AppSync refused: {message}")


class EventsSocket:
    """What app.live uses of a WebSocket: accept, receive, send_json, send_bytes, close."""

    def __init__(self, ws, channel: str) -> None:
        self.ws = ws
        self.channel = channel
        self.inbox: asyncio.Queue[dict] = asyncio.Queue()  # ASGI-style frames
        self.outbox: list[dict | bytearray] = []
        self.wake = asyncio.Event()
        self.reorder = Reorder(self._deliver)
        self.seq = 0
        self.gone = False
        self.lost = ""  # why the browser can no longer be reached
        self.closing = False
        self.heard_at: float | None = None
        self.tasks: list[asyncio.Task] = []

    async def accept(self) -> None:
        self.tasks = [asyncio.create_task(part()) for part in (self._read, self._publish, self._ping)]

    async def receive(self) -> dict:
        return await self.inbox.get()

    async def send_json(self, message: dict) -> None:
        self._queue({"json": message})

    async def send_bytes(self, data: bytes) -> None:
        """Small chunks that are still waiting to go out are joined, large ones split."""
        last = self.outbox[-1] if self.outbox else None
        if isinstance(last, bytearray):
            room = MAX_AUDIO - len(last)
            last += data[:room]
            data = data[room:]
        for at in range(0, len(data), MAX_AUDIO):
            self._queue(bytearray(data[at : at + MAX_AUDIO]))
        if self.gone:
            raise WebSocketDisconnect(1006)

    async def close(self) -> None:
        """Send what is queued, say goodbye and disconnect."""
        if self.closing:
            return
        self.closing = True
        if not self.gone:
            self._queue({"close": True})
        self.wake.set()
        if self.tasks:
            reader, publisher, pinger = self.tasks
            pinger.cancel()
            await asyncio.wait([publisher], timeout=SETUP_SECONDS)
            reader.cancel()
            publisher.cancel()
            await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.ws.close()

    def _queue(self, item: dict | bytearray) -> None:
        if self.gone:
            raise WebSocketDisconnect(1006)
        self.outbox.append(item)
        self.wake.set()

    def _lose(self, why: str) -> None:
        """The browser can no longer be reached."""
        if not self.gone:
            self.gone, self.lost = True, why
            if not self.closing:
                log.info("browser lost: %s", why)
            self.inbox.put_nowait({"type": "websocket.disconnect"})

    def _deliver(self, event: dict) -> None:
        if event.get("close"):
            self._lose("the browser closed the connection")
        elif "audio" in event:
            self.inbox.put_nowait({"type": "websocket.receive", "bytes": base64.b64decode(event["audio"])})
        else:
            self.inbox.put_nowait({"type": "websocket.receive", "text": json.dumps(event.get("json"))})

    async def _read(self) -> None:
        try:
            async for raw in self.ws:
                message = json.loads(raw)
                if message.get("type") != "data":
                    if message.get("type", "").endswith("error"):
                        log.warning("AppSync: %s", message)
                    continue
                events = message["event"]  # documented as a list, also seen as one string
                for text in events if isinstance(events, list) else [events]:
                    self.heard_at = asyncio.get_running_loop().time()
                    event = json.loads(text)
                    if "seq" in event:
                        self.reorder.add(event)
        except Exception:
            log.exception("reading from AppSync failed")
        self._lose("the AppSync connection ended")

    async def _publish(self) -> None:
        """Send the queue in order, within AppSync's request rate."""
        clock = asyncio.get_running_loop().time
        sent_at = 0.0
        while True:
            await self.wake.wait()
            await asyncio.sleep(sent_at + PUBLISH_INTERVAL - clock())
            batch, self.outbox = self.outbox[:BATCH], self.outbox[BATCH:]
            if not self.outbox:
                self.wake.clear()
            if batch:
                sent_at = clock()
                try:
                    await self.ws.send(json.dumps({
                        "type": "publish", "id": str(uuid.uuid4()), "channel": f"{self.channel}/down",
                        "events": [self._event(item) for item in batch],
                        "authorization": _authorization(),
                    }))
                except (OSError, WebSocketException):
                    self._lose("publishing to AppSync failed")
                    return
            if self.closing and not self.outbox:
                return

    def _event(self, item: dict | bytearray) -> str:
        if isinstance(item, bytearray):
            item = {"audio": base64.b64encode(item).decode()}
        elif "ping" in item:
            return json.dumps(item)
        event = json.dumps({"seq": self.seq, **item})
        self.seq += 1
        return event

    async def _ping(self) -> None:
        clock = asyncio.get_running_loop().time
        while not self.gone:
            self._queue({"ping": True})
            await asyncio.sleep(HELLO_SECONDS if self.heard_at is None else PING_SECONDS)
            if self.heard_at is not None and clock() - self.heard_at > SILENCE_SECONDS:
                self._lose(f"nothing from the browser for {SILENCE_SECONDS} s")
