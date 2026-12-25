"""Thin streaming Sarvam clients: realtime speech-to-text (WebSocket) and speech (HTTP stream).

Realtime STT wire shapes, as seen live (saaras:v4, endpointing=vad):
  send  {"event": "audio_input", "audio": "<base64 pcm16 mono>"}, {"event": "end"}
  recv  {"event": "session.begin", "request_id", "config": {...}}
        {"event": "vad.speech_start", "utterance_idx": 0, "confidence": 0.98}
        {"event": "transcript.partial", "utterance_idx", "text" (whole utterance so far), "speech_start_s", "speech_end_s"}
        {"event": "vad.speech_end", "utterance_idx", "confidence", "speech_end_s"}
        {"event": "transcript.final", "utterance_idx", "text", "speech_start_s", "speech_end_s"}
        {"event": "error", "code", "message", "is_fatal", "status_code"}, {"event": "session.end", ...}
  `*_s` count seconds of audio sent in this session. {"event": "flush"} is ignored in vad mode, so a
  turn is forced to end by sending silence. A frame with an odd number of bytes is fatal (500).
"""
import asyncio
import base64
import json
import logging
import time
from collections import deque
from collections.abc import AsyncIterator
from contextlib import contextmanager
from urllib.parse import urlencode

import httpx
import websockets

from app import config
from app.sarvam import BAD_KEY, STT_MODEL, TTS_MODEL, TTS_PACE, TTS_SPEAKER, SarvamError

log = logging.getLogger(__name__)

FAST_TTS_MODEL = "bulbul:v4-flash"
# One warm female persona (the fixed lines use feminine verbs); other languages stay on bulbul:v3.
FAST_SPEAKERS = {
    "bn-IN": "roopa_bn_conversational",
    "hi-IN": "roopa_hi_conversational",
    "en-IN": "roopa_en_conversational",
}
STT_LANGUAGE_CODES = {"od-IN": "or-IN"}
BYTES_PER_SECOND = config.MIC_SAMPLE_RATE * 2
FRAME_BYTES = BYTES_PER_SECOND // 10  # 100 ms; the fast stream refuses frames over 500 ms
TTS_TIMEOUT = httpx.Timeout(10.0, connect=5.0)  # with REPLY_TIMEOUT, inside the phone's 45 s
KEEPALIVE_SECONDS = 120  # the TTS connection stays warm between turns

_shared: tuple[asyncio.AbstractEventLoop, httpx.AsyncClient] | None = None


class StreamError(SarvamError):
    """A SarvamError that says what kind it is: "busy", "connection" or "unavailable"."""

    def __init__(self, message: str, code: str = "unavailable") -> None:
        super().__init__(message)
        self.code = code


def _headers() -> dict[str, str]:
    try:
        return {"api-subscription-key": config.sarvam_api_key()}
    except RuntimeError as exc:
        raise StreamError(str(exc)) from exc


# --- speech to text ------------------------------------------------------------

def _http_error(status: int, what: str) -> StreamError:
    if status in (401, 403):
        return StreamError(BAD_KEY)
    return StreamError(f"Sarvam {what} failed (HTTP {status}).", "busy" if status == 429 else "unavailable")


async def _open(url: str) -> websockets.ClientConnection:
    try:
        return await websockets.connect(url, additional_headers=_headers())
    except websockets.InvalidStatus as exc:
        log.error("sarvam realtime stt refused: %s", exc.response.status_code)
        raise _http_error(exc.response.status_code, "listening") from exc
    except (OSError, TimeoutError, websockets.WebSocketException) as exc:
        log.error("sarvam realtime stt connect: %r", exc)
        raise StreamError("Could not reach Sarvam (listening).", "connection") from exc

class RealtimeStt:
    """One realtime transcription session."""

    def __init__(self, socket: websockets.ClientConnection) -> None:
        self._socket = socket
        self._sent = 0  # bytes of audio sent so far
        self._marks: deque[tuple[int, float]] = deque(maxlen=600)  # (bytes sent, when): the last minute

    @classmethod
    async def connect(cls, lang: str) -> "RealtimeStt":
        """Open a session that transcribes speech in `lang` and detects the end of each utterance."""
        query = urlencode({
            "language_code": STT_LANGUAGE_CODES.get(lang, lang),
            "model": STT_MODEL,
            "mode": "transcribe",
            "stream_type": "fast",
            "encoding": "linear16",
            "sample_rate": config.MIC_SAMPLE_RATE,
            "silence_duration_ms": config.STT_SILENCE_MS,
        })
        url = f"{config.SARVAM_BASE_URL.replace('http', 'ws', 1)}/speech-to-text-realtime/ws?{query}"
        for retry in range(config.STT_CONNECT_RETRIES, -1, -1):
            try:
                return cls(await _open(url))
            except StreamError as error:
                if not retry or str(error) == BAD_KEY:
                    raise
                log.warning("sarvam realtime stt: trying again after: %s", error)
                await asyncio.sleep(config.STT_CONNECT_RETRY_SECONDS)

    async def send_audio(self, pcm: bytes) -> None:
        """Send microphone audio: PCM16 mono at config.MIC_SAMPLE_RATE."""
        pcm = pcm[: len(pcm) // 2 * 2]
        for start in range(0, len(pcm), FRAME_BYTES):
            frame = pcm[start : start + FRAME_BYTES]
            self._sent += len(frame)
            self._marks.append((self._sent, time.monotonic()))
            await self._send({"event": "audio_input", "audio": base64.b64encode(frame).decode()})

    async def flush(self) -> None:
        """Finish the utterance now, by sending enough silence for the server to call it over."""
        silence = bytes(BYTES_PER_SECOND * (config.STT_SILENCE_MS + 200) // 1000)
        await self.send_audio(silence)

    async def ping(self) -> None:
        """Keep the session open while there is no audio to send."""
        await self._send({"event": "ping"})

    async def events(self) -> AsyncIterator[dict]:
        """{"type": "speech_start" | "partial" | "final"}, with "text" and, on a final,
        "speech_ended_at" (time.monotonic of the last spoken sample, or None).

        Raises SarvamError when the session fails or closes.
        """
        code = "connection"
        try:
            async for raw in self._socket:
                message = json.loads(raw)
                event = message.get("event")
                if event == "vad.speech_start":
                    yield {"type": "speech_start"}
                elif event == "transcript.partial":
                    yield {"type": "partial", "text": str(message.get("text") or "")}
                elif event == "transcript.final":
                    yield {
                        "type": "final",
                        "text": str(message.get("text") or "").strip(),
                        "speech_ended_at": self._when(message.get("speech_end_s")),
                    }
                elif event == "error":
                    log.error("sarvam realtime stt error: %.300s", raw)
                    if message.get("is_fatal"):
                        code = "busy" if message.get("status_code") == 429 else "unavailable"
                        break
        except (websockets.ConnectionClosed, ValueError) as exc:
            log.error("sarvam realtime stt dropped: %r", exc)
        raise StreamError("Sarvam stopped listening.", code)

    async def close(self) -> None:
        """End the session."""
        try:
            await self._socket.send(json.dumps({"event": "end"}))
        except websockets.ConnectionClosed:
            pass
        await self._socket.close()

    async def _send(self, message: dict) -> None:
        try:
            await self._socket.send(json.dumps(message))
        except websockets.ConnectionClosed as exc:
            log.error("sarvam realtime stt closed while sending: %r", exc)
            raise StreamError("Sarvam stopped listening.", "connection") from exc

    def _when(self, audio_seconds: object) -> float | None:
        """When the audio at this position of the stream reached us."""
        if not isinstance(audio_seconds, (int, float)):
            return None
        position = audio_seconds * BYTES_PER_SECOND
        for sent, at in self._marks:
            if sent >= position:
                return at - (sent - position) / BYTES_PER_SECOND
        return None


# --- text to speech ------------------------------------------------------------

def _speech_request(text: str, lang: str) -> dict:
    model, speaker = (FAST_TTS_MODEL, FAST_SPEAKERS[lang]) if lang in FAST_SPEAKERS else (TTS_MODEL, TTS_SPEAKER)
    return {
        "url": f"{config.SARVAM_BASE_URL}/text-to-speech/stream",
        "headers": _headers(),
        "json": {
            "text": text,
            "language_code": lang,
            "model": model,
            "speaker": speaker,
            "pace": TTS_PACE,
            "speech_sample_rate": config.TTS_SAMPLE_RATE,
            "output_audio_codec": "linear16",
        },
    }


def _check(response: httpx.Response, body: bytes) -> None:
    if response.is_success:
        return
    log.error("sarvam tts stream %d %s", response.status_code, body[:300].decode(errors="replace"))
    raise _http_error(response.status_code, "speech")


@contextmanager
def _transport_errors():
    try:
        yield
    except httpx.HTTPError as exc:
        log.error("sarvam tts stream network error: %r", exc)
        raise StreamError("Could not reach Sarvam (speech).", "connection") from exc


def _client() -> httpx.AsyncClient:
    """One keep-alive client per event loop."""
    global _shared
    loop = asyncio.get_running_loop()
    if _shared is None or _shared[0] is not loop:
        limits = httpx.Limits(keepalive_expiry=KEEPALIVE_SECONDS)
        _shared = (loop, httpx.AsyncClient(timeout=TTS_TIMEOUT, limits=limits))
    return _shared[1]


async def tts_stream(text: str, lang: str) -> AsyncIterator[bytes]:
    """Text -> PCM16 mono chunks at config.TTS_SAMPLE_RATE, as Sarvam makes them.

    Every chunk holds whole samples.
    """
    carry, heard = b"", False
    with _transport_errors():
        async with _client().stream("POST", **_speech_request(text, lang)) as response:
            if not response.is_success:
                _check(response, await response.aread())
            async for chunk in response.aiter_bytes():
                data = carry + chunk
                whole = len(data) // 2 * 2
                data, carry = data[:whole], data[whole:]
                if data:
                    heard = True
                    yield data
    if not heard:
        raise StreamError("Sarvam returned no audio.")


def tts_pcm(text: str, lang: str) -> bytes:
    """The whole of `tts_stream` at once, for threads that have no event loop."""
    with _transport_errors():
        response = httpx.post(timeout=TTS_TIMEOUT, **_speech_request(text, lang))
    _check(response, response.content)
    if len(response.content) < 2:
        raise StreamError("Sarvam returned no audio.")
    return response.content[: len(response.content) // 2 * 2]
