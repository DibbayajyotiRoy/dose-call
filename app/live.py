"""One live call over a WebSocket: speak, listen, think, repeat.

opening -> (speaking -> listening <-> drafting)* -> speaking -> ended. Everything stored about the
call goes through app.calls.

Full duplex (config.BARGE_IN): microphone audio is also forwarded while `speaking`. Real words that are
not an echo of the agent's own line stop the line (`interrupt`) and become the next turn. A goodbye
is saved as the call's result only once it has been said, or when the call ends some other way.

The reply is drafted as soon as the parent pauses. If they start talking again before any of it has
been sent, the draft is thrown away and both parts are judged as one.
ponytail: this covers pauses up to about the silence window plus the reply time (~1.3 s); longer
pauses still split into two turns. A longer window would slow every turn.
"""
import asyncio
import json
import logging
import time
import unicodedata
from collections.abc import AsyncIterator
from contextlib import aclosing
from contextvars import copy_context
from dataclasses import dataclass

from fastapi import WebSocket, WebSocketDisconnect

from app import calls, config, conversation, logs, metrics, sarvam, sarvam_stream

log = logging.getLogger(__name__)

SPEECH_BYTES_PER_SECOND = config.TTS_SAMPLE_RATE * 2
# What the phone may show, by error code. The technical detail only goes to the log.
ERRORS = {
    "busy": "The line is busy. Please try again in a moment.",
    "connection": "The connection was lost. Please check the internet.",
    "unavailable": "The call is not available right now.",
}
SLOW = "Sarvam took too long to answer."


class _Gone(Exception):
    """The browser can no longer be reached."""


@dataclass
class _Draft:
    """A reply that nothing has been saved or sent of yet."""

    reply: dict
    speech: AsyncIterator[bytes]
    first: bytes = b""
    tts_ms: int = 0
    error: sarvam.SarvamError | None = None  # the speech failed; the reply itself still counts


async def run(socket: WebSocket, call_id: int) -> None:
    """Serve one browser connection from `start` to the end of the call."""
    with logs.about(call_id):
        await _serve(socket, call_id)


async def _serve(socket: WebSocket, call_id: int) -> None:
    await socket.accept()
    try:
        if not await _wait_for_start(socket, call_id):
            return
        started = time.monotonic()
        opening = await _pick_up(socket, call_id)
        if opening is None:
            return
        muted = await _still_there(socket, call_id)
        if muted is None:
            return
        stt = await _get_ready(socket, call_id)
        if stt is not None:
            await _Session(socket, call_id, stt, opening, started, muted).run()
    except _Gone:
        log.info("call %s browser went away", call_id)
    finally:
        try:
            await socket.close()
        except (RuntimeError, WebSocketDisconnect):
            pass  # already closed


async def _wait_for_start(socket: WebSocket, call_id: int) -> bool:
    """True once the browser says `start`; a call that never started is left ringing."""
    try:
        async with asyncio.timeout(config.START_TIMEOUT_SECONDS):
            message = await _receive(socket)
    except (TimeoutError, _Gone) as error:
        gone = isinstance(error, _Gone)
        why = "browser_gone" if gone else "no_start"
        detail = getattr(socket, "lost", "") or "it never said it was ready"
        metrics.milestone(call_id, "browser_connected", f"{why}: {detail}", ok=False)
        if gone:
            raise
        return False
    if message.get("type") == "hangup":
        _hang_up(call_id)
    if message.get("type") != "start":
        return False
    # Waited for: a diagnosis starts reading here, so nothing later may be written before it.
    await asyncio.to_thread(metrics.milestone, call_id, "browser_connected")
    return True


async def _pick_up(socket: WebSocket, call_id: int) -> dict | None:
    """Answer the call and return its opening, or say why not and leave it as it was."""
    try:
        async with asyncio.timeout(config.REPLY_TIMEOUT_SECONDS):
            return await asyncio.to_thread(calls.answer, call_id)
    except TimeoutError:
        calls.ring_again(call_id)  # the thread cannot be stopped; this makes its late save fail
        error: Exception = sarvam_stream.StreamError(SLOW, "busy")
    except Exception as exc:
        error = exc
    await _send_error(socket, call_id, error)
    return None


async def _get_ready(socket: WebSocket, call_id: int) -> sarvam_stream.RealtimeStt | None:
    """Start listening and say `ready`. Until that has happened, any failure lets the call ring again."""
    stt, ready = None, False
    try:
        stt = await sarvam_stream.RealtimeStt.connect(calls.family()["lang"])
        await _send(
            socket,
            type="ready",
            audio={"encoding": "pcm_s16le", "sample_rate": config.TTS_SAMPLE_RATE, "channels": 1},
            mic={"encoding": "pcm_s16le", "sample_rate": config.MIC_SAMPLE_RATE},
            barge_in=config.BARGE_IN,
        )
        ready = True
        return stt
    except sarvam.SarvamError as error:
        metrics.record(call_id, 0, "stt_final", 0, False, str(error))
        calls.ring_again(call_id)  # before telling them: they may answer again at once
        await _send_error(socket, call_id, error)
        return None
    finally:
        if not ready:
            calls.ring_again(call_id)  # no-op after the one above
            if stt is not None:
                await stt.close()


async def _send_error(socket: WebSocket, call_id: int, error: Exception) -> None:
    """Log what happened and tell the browser in plain words."""
    code = getattr(error, "code", "unavailable")
    known = isinstance(error, (sarvam.SarvamError, calls.UnknownCall, calls.WrongState))
    log.log(
        logging.WARNING if known else logging.ERROR, "call %s live failed (%s): %s",
        call_id, code, error, exc_info=None if known else error,
    )
    why = str(error) if known else type(error).__name__
    metrics.milestone(call_id, "live_error", f"{code}: {why}", ok=False)
    await _send(socket, type="error", code=code, message=ERRORS[code])


async def _still_there(socket: WebSocket, call_id: int) -> bool | None:
    """Look at what the browser did while the opening was being made.

    A hang-up ends the call (None). A connection that just dropped before `ready` lets it ring again.
    Otherwise returns whether the phone is muted.
    """
    muted = False
    try:
        while True:
            async with asyncio.timeout(config.PENDING_MESSAGE_SECONDS):
                message = await _receive(socket)
            if message.get("type") == "hangup":
                _hang_up(call_id)
                return None
            if message.get("type") == "mute":
                muted = bool(message.get("on"))
    except TimeoutError:
        return muted
    except _Gone:
        calls.ring_again(call_id)
        raise


def _note(call_id: int, step: str) -> None:
    """A milestone written on another thread, so that the parent is not kept waiting for it."""
    asyncio.get_running_loop().run_in_executor(None, copy_context().run, metrics.milestone, call_id, step)


def _hang_up(call_id: int) -> None:
    """Not in a thread: it must happen even while this connection is being cancelled."""
    try:
        calls.hang_up(call_id)
    except (calls.UnknownCall, calls.WrongState) as error:
        log.warning("call %s hang up: %s", call_id, error)


async def _receive(socket: WebSocket) -> dict:
    """The next control message, or {"type": "audio", "data": ...}. Raises _Gone."""
    try:
        frame = await socket.receive()
    except (RuntimeError, WebSocketDisconnect) as exc:
        raise _Gone from exc
    if frame["type"] == "websocket.disconnect":
        raise _Gone
    if frame.get("bytes") is not None:
        return {"type": "audio", "data": frame["bytes"]}
    try:
        message = json.loads(frame.get("text") or "")
    except ValueError:
        return {}
    return message if isinstance(message, dict) else {}


async def _send(socket: WebSocket, **message: object) -> None:
    try:
        await socket.send_json(message)
    except (RuntimeError, WebSocketDisconnect) as exc:
        raise _Gone from exc


class _Session:
    """An answered call. Three tasks: the browser's messages, Sarvam's events, the conversation."""

    def __init__(
        self, socket: WebSocket, call_id: int, stt: sarvam_stream.RealtimeStt,
        opening: dict, started: float, muted: bool,
    ) -> None:
        self.socket = socket
        self.call_id = call_id
        self.stt = stt  # the one STT session of the call
        self.opening = opening
        self.started = started
        self.family = calls.family()
        self.state = "opening"
        self.turn = 0
        self.muted = muted
        self.talking = 0  # utterances Sarvam has started and not yet transcribed
        self.played = -1  # the last turn the phone finished playing
        self.playback = asyncio.Event()
        self.heard: asyncio.Queue[dict] = asyncio.Queue()  # STT events, "done speaking", mute changes
        self.held: list[dict] = []  # the parent's words from while the agent spoke, for the next turn
        self.echo_of = ""  # the agent's line, while an utterance that began during it is still open
        self.ending: dict | None = None  # a goodbye reply whose result is not saved yet
        self.unsaved = ""  # the parent's latest words that are not in the transcript
        self.held_words = ""  # what the parent said over the current line

    async def run(self) -> None:
        """Run until the conversation ends, the parent hangs up or something breaks."""
        tasks = [asyncio.create_task(part()) for part in (self._browser, self._sarvam, self._converse)]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            await self._send_ended()
        except _Gone:
            log.info("call %s browser went away", self.call_id)
            lost = getattr(self.socket, "lost", "") or "the connection closed"
            metrics.milestone(self.call_id, "live_error", f"browser_gone: {lost}", ok=False)
            # A hang-up sent just before the socket closed may still be unread.
            await asyncio.wait(tasks[:1], timeout=config.PENDING_MESSAGE_SECONDS)
        except Exception as error:
            await self._fail(error)
        finally:
            self.state = "ended"
            # Whatever happened, the line must not stay busy. No-op once the call is over.
            # Before any await: a cancelled connection does not get past one.
            self._settle()
            calls.cut_off(self.call_id, self.family["parent_name"])
            calls.translate_later(self.call_id)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self.stt.close()

    async def _browser(self) -> None:
        """Handle the browser's messages. Returns when the parent hangs up."""
        while True:
            message = await _receive(self.socket)
            kind = message.get("type")
            if kind == "audio":
                if self.state in ("listening", "drafting") or (self.state == "speaking" and config.BARGE_IN):
                    await self.stt.send_audio(message["data"])
            elif kind == "playback_done" and message.get("turn") == self.turn:
                self.played = self.turn
                self.playback.set()
            elif kind == "done_speaking" and self.state == "listening":
                self.heard.put_nowait({"type": "done"})
            elif kind == "mute":
                self.muted = bool(message.get("on"))
                log.info("call %s muted=%s", self.call_id, self.muted)
                self.heard.put_nowait({"type": "mute"})
            elif kind == "hangup":
                self._settle()  # hanging up on the goodbye keeps its result
                _hang_up(self.call_id)
                return

    async def _sarvam(self) -> None:
        """Queue what Sarvam hears. Only ends by failing."""
        try:
            async for event in self.stt.events():
                self.heard.put_nowait(event)
        except sarvam.SarvamError as error:
            metrics.record(self.call_id, self.turn, "stt_final", 0, False, str(error))
            raise

    async def _converse(self) -> None:
        """Opening, then listen and reply until the conversation is done."""
        await self._speak_opening()
        while not await self._take_turn():
            pass

    async def _speak_opening(self) -> None:
        spent = self.opening["timings"]
        timings = {"stt_ms": 0, "llm_ms": spent["llm_ms"], "tts_first_ms": spent["tts_ms"]}
        await self._speak(self.opening["agent_text"], self.opening["pcm"], None, False, timings, self.started)

    async def _take_turn(self) -> bool:
        """Hear the parent out and answer. True when the answer was a goodbye said to the end."""
        async with aclosing(self._utterances()) as utterances:
            async for text, ended_at, forced in utterances:
                since = ended_at or time.monotonic()
                stt_ms = _ms_since(ended_at) if ended_at else None
                self.state = "drafting"
                await _send(self.socket, type="parent", turn=self.turn, text=text)
                await _send(self.socket, type="thinking")
                draft = asyncio.create_task(self._draft(text))
                try:
                    if not forced and await self._resumed(draft):
                        log.info("call %s turn %s parent carried on", self.call_id, self.turn)
                        await _discard(draft)
                        self.state = "listening"
                        await _send(self.socket, type="speech_start")
                        continue
                    await asyncio.wait([draft])
                    return await self._commit(draft, text, stt_ms, since)
                finally:
                    draft.cancel()  # no-op once finished
        raise AssertionError("listening ended without a turn")

    async def _utterances(self) -> AsyncIterator[tuple[str, float | None, bool]]:
        """Listen for one turn. Yields (all the words so far, when they ended, whether it was forced
        to end) each time the parent pauses; ask for more only if they carried on.

        "" and None mean nothing was said. The timers run across yields.
        """
        self.talking = 0
        self.turn += 1
        self.state = "listening"
        await _send(self.socket, type="listening", turn=self.turn)
        clock = asyncio.get_running_loop().time
        # What is left of each timer; muting stops both.
        silent_left, turn_left = config.NO_SPEECH_SECONDS, config.MAX_TURN_SECONDS
        running_since = clock()
        muted, muted_since = False, running_since
        final_until, forced_at = None, 0.0  # set once the turn is forced to end
        spoke, partial, parts, paused = False, "", [], False
        while True:
            if self.muted != muted:
                muted = self.muted
                if muted:
                    silent_left -= clock() - running_since
                    turn_left -= clock() - running_since
                    muted_since = clock()
                else:
                    running_since = clock()
            if final_until:
                deadline = final_until
            elif muted:
                deadline = min(clock() + config.STT_PING_SECONDS, muted_since + config.MAX_MUTED_SECONDS)
            else:
                deadline = running_since + (turn_left if spoke else min(silent_left, turn_left))
            try:
                async with asyncio.timeout_at(deadline):
                    event = await self.heard.get()
            except TimeoutError:
                if final_until:
                    yield _join(*parts, partial), forced_at, True
                    return
                if muted and clock() < muted_since + config.MAX_MUTED_SECONDS:
                    await self.stt.ping()  # no audio arrives while muted; keep the session open
                    continue
                if not spoke and (muted or clock() < running_since + turn_left):
                    yield "", None, False
                    spoke = paused = True
                    continue
                event = {"type": "done"}
            if self._own_voice(event):
                continue
            kind = event["type"]
            if kind == "speech_start":
                spoke = True
                self.talking += 1
                await _send(self.socket, type="speech_start")
            elif kind == "partial":
                spoke, partial = True, event["text"]
                self.unsaved = _join(*parts, partial)
                await _send(self.socket, type="partial", text=_join(*parts, partial))
            elif kind == "final":
                self.talking = max(0, self.talking - 1)
                if not (event["text"] or final_until or parts or paused):
                    continue  # noise before anything was said
                parts.append(event["text"] or partial)
                partial = ""
                self.unsaved = _join(*parts)
                if self.talking and not final_until:
                    continue  # they were already talking again when this arrived
                yield _join(*parts), event["speech_ended_at"] or forced_at or None, bool(final_until)
                spoke = paused = True
            elif kind == "done" and not final_until:
                forced_at = time.monotonic()
                final_until = clock() + config.FINAL_WAIT_SECONDS
                await self.stt.flush()

    async def _draft(self, text: str) -> _Draft:
        """Work out the reply and fetch the start of its audio, saving and sending nothing."""
        try:
            async with asyncio.timeout(config.REPLY_TIMEOUT_SECONDS):
                reply = await asyncio.to_thread(calls.think, self.call_id, text)
        except TimeoutError as exc:
            raise sarvam_stream.StreamError(SLOW, "busy") from exc
        draft = _Draft(reply, sarvam_stream.tts_stream(reply["say"], self.family["lang"]))
        requested = time.monotonic()
        try:
            draft.first = await anext(draft.speech)
        except sarvam.SarvamError as error:
            draft.error = error
        draft.tts_ms = _ms_since(requested)
        return draft

    async def _resumed(self, draft: asyncio.Task) -> bool:
        """True if the parent starts talking again before the draft is ready to be sent."""
        while True:
            while not self.heard.empty():
                if self._started_talking(self.heard.get_nowait()):
                    return True
            if draft.done():
                return False
            event = asyncio.create_task(self.heard.get())
            try:
                await asyncio.wait([draft, event], return_when=asyncio.FIRST_COMPLETED)
            finally:
                event.cancel()  # no-op if it got something
            if event.done() and not event.cancelled() and self._started_talking(event.result()):
                return True

    def _started_talking(self, event: dict) -> bool:
        if event["type"] != "speech_start":
            return False
        self.talking += 1
        return True

    async def _commit(self, task: asyncio.Task, text: str, stt_ms: int | None, since: float) -> bool:
        """Keep the drafted reply and say it. From here the parent can no longer add to their words.

        True when it was the goodbye and nothing cut it short.
        """
        self.state = "speaking"
        if stt_ms is not None:
            metrics.record(self.call_id, self.turn, "stt_final", stt_ms)
        try:
            draft = task.result()
        except sarvam.SarvamError as error:
            metrics.record(self.call_id, self.turn, "llm", _ms_since(since), False, str(error))
            calls.note_heard(self.call_id, text)  # their words survive the failure
            self.unsaved = ""
            raise
        reply = draft.reply
        ok = reply.get("model_ok", True)
        metrics.record(self.call_id, self.turn, "llm", reply["llm_ms"], ok, "" if ok else "fallback line used")
        done = reply["done"]
        if done:
            if self.ending and self.ending["outcome"] == "problem" and reply["outcome"] != "problem":
                # A reported problem is not talked away by what was said over the goodbye.
                reply = {**reply, "outcome": "problem", "message": self.ending["message"], "callback_minutes": None}
            self.ending, self.unsaved = reply, text
        else:
            calls.commit(self.call_id, text, reply)
            self.unsaved = ""
        step = "turn_total" if text else "turn_total_silent"  # silence must not skew the latency
        if draft.error:
            metrics.record(self.call_id, self.turn, "tts_first", draft.tts_ms, False, str(draft.error))
            metrics.record(self.call_id, self.turn, step, _ms_since(since), False, str(draft.error))
            raise draft.error
        metrics.record(self.call_id, self.turn, "tts_first", draft.tts_ms)
        timings = {"stt_ms": stt_ms or 0, "llm_ms": reply["llm_ms"], "tts_first_ms": draft.tts_ms}
        cut_in = await self._speak(reply["say"], draft.first, draft.speech, done, timings, since, step)
        if done:
            calls.commit(self.call_id, text, {**reply, "done": not cut_in})
            if cut_in:  # `ending` stays: it is the result if the call drops before there is a new one
                self.unsaved = self.held_words
            else:
                self.ending = None
        return done and not cut_in

    async def _speak(
        self, text: str, first: bytes, rest: AsyncIterator[bytes] | None, final: bool,
        timings: dict, since: float, step: str = "",
    ) -> bool:
        """Say one line. True if the parent cut in, which stops it.

        `step` names the latency event of a reply; the opening has none, it was timed when made.
        """
        self.state = "speaking"
        self.playback.clear()
        self._drain()  # left over from the turn before
        self.echo_of = self.held_words = ""
        started = time.monotonic()
        await _send(self.socket, type="agent", turn=self.turn, text=text, final=final)
        delivery = asyncio.create_task(self._deliver(first, rest, final, timings, since, step))
        watch = asyncio.create_task(self._watch(text, final))
        try:
            await asyncio.wait([delivery, watch], return_when=asyncio.FIRST_COMPLETED)
            cut_in = watch.done()
            (watch if cut_in else delivery).result()
        finally:
            delivery.cancel()
            watch.cancel()
            await asyncio.gather(delivery, watch, return_exceptions=True)
            if rest is not None:
                await rest.aclose()
        for event in self._drain():  # heard but not looked at yet
            if cut_in:
                self.held.append(event)
            else:
                cut_in = self._overheard(event, text, final)
        for event in self.held:
            self.heard.put_nowait(event)
        self.held = []
        if cut_in:
            metrics.record(self.call_id, self.turn, "barge_in", _ms_since(started))
            await _send(self.socket, type="interrupt", turn=self.turn)
        return cut_in

    async def _deliver(
        self, first: bytes, rest: AsyncIterator[bytes] | None, final: bool,
        timings: dict, since: float, step: str,
    ) -> None:
        """Stream the line's audio and wait until the phone has played it."""
        await _send_audio(self.socket, first)
        if not step:  # only the opening has no step
            _note(self.call_id, "opening_sent")
        timings["total_ms"] = _ms_since(since)
        if step:
            metrics.record(self.call_id, self.turn, step, timings["total_ms"])
        sent = len(first)
        if rest is not None:
            try:
                async for chunk in rest:
                    await _send_audio(self.socket, chunk)
                    sent += len(chunk)
            except sarvam.SarvamError as error:
                metrics.record(self.call_id, self.turn, "tts_first", timings["tts_first_ms"], False, str(error))
                raise
        await _send(self.socket, type="audio_end", turn=self.turn, timings=timings)
        length = sent / SPEECH_BYTES_PER_SECOND
        if not final:
            wait = length + config.PLAYBACK_GRACE_SECONDS
        else:  # the goodbye can be interrupted for as long as it is playing
            wait = config.FINAL_PLAYBACK_WAIT_SECONDS + (length if config.BARGE_IN else 0)
        try:
            async with asyncio.timeout(wait):
                while self.played != self.turn:
                    await self.playback.wait()
        except TimeoutError:
            if not final:
                log.warning("call %s turn %s no playback_done", self.call_id, self.turn)

    async def _watch(self, line: str, final: bool) -> None:
        """Return once the parent is heard talking over `line`."""
        while not self._overheard(await self.heard.get(), line, final):
            pass

    def _overheard(self, event: dict, line: str, final: bool) -> bool:
        """Weigh one thing heard while `line` was being said. True if the parent is really talking.

        Words that are not the agent's own are kept for the next turn even when too few to
        interrupt: a short "হ্যাঁ" over the end of a question is still the answer. `final` marks a
        goodbye, which a mere "okay" does not reopen.
        """
        kind = event["type"]
        if not config.BARGE_IN:
            return False
        if kind == "speech_start":
            self.echo_of = line
        if kind not in ("partial", "final"):
            return False
        text = event["text"]
        if kind == "final":
            self.echo_of = ""
        if _is_echo(text, line) or (final and _is_filler(text)):
            return False
        real = len(_letters(text)) >= config.BARGE_IN_MIN_CHARS
        if real or kind == "final":
            self.echo_of = ""
            if kind == "final":
                event = {**event, "speech_ended_at": None}  # timing it would count the agent's talking
            self.held += [{"type": "speech_start"}, event]
            self.held_words = text
        return real

    def _own_voice(self, event: dict) -> bool:
        """True for the late transcript of the agent's own voice, picked up while it was speaking."""
        if not self.echo_of:
            return False
        kind = event["type"]
        echo = kind in ("partial", "final") and _is_echo(event["text"], self.echo_of)
        if kind in ("speech_start", "final"):
            self.echo_of = ""
        return echo

    def _drain(self) -> list[dict]:
        return [self.heard.get_nowait() for _ in range(self.heard.qsize())]

    def _settle(self) -> None:
        """Save a goodbye that was never heard out, so a call that ends now keeps its result."""
        if self.ending is None:
            return
        # not heard out, so the child's note in it stays waiting
        reply, self.ending = {**self.ending, "note_id": None}, None
        try:
            calls.commit(self.call_id, self.unsaved, reply)
        except (calls.UnknownCall, calls.WrongState) as error:
            log.warning("call %s goodbye not saved: %s", self.call_id, error)

    async def _fail(self, error: Exception) -> None:
        """Close the call as cut off (a finished one is kept) and tell the browser."""
        self._settle()
        calls.cut_off(self.call_id, self.family["parent_name"])
        try:
            await _send_error(self.socket, self.call_id, error)
            await self._send_ended()
        except _Gone:
            pass

    async def _send_ended(self) -> None:
        call = calls.detail(self.call_id)
        await _send(
            self.socket, type="ended",
            outcome=call["outcome"] or "unanswered", message=call["message"] or "",
        )


async def _send_audio(socket: WebSocket, chunk: bytes) -> None:
    try:
        await socket.send_bytes(chunk)
    except (RuntimeError, WebSocketDisconnect) as exc:
        raise _Gone from exc


async def _discard(task: asyncio.Task) -> None:
    """Drop a draft, closing its speech stream."""
    task.cancel()
    [draft] = await asyncio.gather(task, return_exceptions=True)
    if isinstance(draft, _Draft):
        await draft.speech.aclose()


def _letters(text: str) -> str:
    """Only the letters, vowel signs and digits of any script: no spaces or punctuation."""
    plain = unicodedata.normalize("NFC", text).casefold()
    return "".join(char for char in plain if unicodedata.category(char)[0] in "LMN")


def _is_echo(heard: str, line: str) -> bool:
    """True if `heard` could be the microphone picking up `line` (nothing heard counts too).

    ponytail: text only. A parent who repeats the agent's own words over it is taken for echo; a
    badly transcribed echo may pass. Tune config.BARGE_IN_ECHO_OVERLAP on real loudspeakers.
    """
    heard, line = _letters(heard), _letters(line)
    if heard in line:
        return True
    grams = [heard[at : at + 3] for at in range(len(heard) - 2)]
    return bool(grams) and sum(gram in line for gram in grams) / len(grams) >= config.BARGE_IN_ECHO_OVERLAP


def _is_filler(text: str) -> bool:
    """Only "yes", "okay", "hmm" and the like."""
    return conversation.FILLER_WORDS.issuperset(filter(None, map(_letters, text.split())))


def _join(*parts: str) -> str:
    return " ".join(part for part in parts if part)


def _ms_since(moment: float) -> int:
    return max(0, round((time.monotonic() - moment) * 1000))
