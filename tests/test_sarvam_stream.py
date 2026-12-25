"""The streaming Sarvam clients against a fake socket and a fake HTTP transport."""
import asyncio
import base64
import json
from types import SimpleNamespace

import httpx
import pytest

from app import config, sarvam, sarvam_stream


class Socket:
    """Records what is sent and replays `incoming`."""

    def __init__(self, *incoming: dict):
        self.sent, self.incoming = [], incoming

    async def send(self, text):
        self.sent.append(json.loads(text))

    async def __aiter__(self):
        for message in self.incoming:
            yield json.dumps(message)

    def audio(self) -> list[bytes]:
        return [base64.b64decode(m["audio"]) for m in self.sent if m["event"] == "audio_input"]


def test_audio_is_sent_in_small_whole_sample_frames():
    socket = Socket()
    asyncio.run(sarvam_stream.RealtimeStt(socket).send_audio(bytes(7001)))  # an odd frame is fatal
    assert [len(frame) for frame in socket.audio()] == [3200, 3200, 600]


def test_flush_sends_more_silence_than_ends_a_turn():
    socket = Socket()
    asyncio.run(sarvam_stream.RealtimeStt(socket).flush())
    sent = b"".join(socket.audio())
    assert not any(sent) and len(sent) / 32 > config.STT_SILENCE_MS


def test_events_and_when_speech_ended(monkeypatch):
    clock = iter([10.0, 10.1])
    monkeypatch.setattr(sarvam_stream, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    stt = sarvam_stream.RealtimeStt(Socket(
        {"event": "session.begin"},
        {"event": "vad.speech_start"},
        {"event": "transcript.partial", "text": "ha"},
        {"event": "error", "is_fatal": False, "code": "chunk_too_large"},
        {"event": "transcript.final", "text": " haan ", "speech_end_s": 0.05},
        {"event": "error", "is_fatal": True, "code": "internal_error"},
    ))
    seen = []

    async def read():
        await stt.send_audio(bytes(6400))  # 0.2 s, in frames sent at 10.0 and 10.1
        async for event in stt.events():
            seen.append(event)

    with pytest.raises(sarvam.SarvamError):
        asyncio.run(read())
    assert seen == [
        {"type": "speech_start"},
        {"type": "partial", "text": "ha"},
        {"type": "final", "text": "haan", "speech_ended_at": pytest.approx(9.95)},
    ]


def _transport(monkeypatch, status: int, chunks: list[bytes]) -> list[dict]:
    asked = []

    async def body():
        for chunk in chunks:
            yield chunk

    def handle(request):
        asked.append(json.loads(request.content))
        return httpx.Response(status, content=body())

    monkeypatch.setattr(config, "sarvam_api_key", lambda: "test")
    monkeypatch.setattr(sarvam_stream, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handle)))
    return asked


async def _speak(lang: str) -> list[bytes]:
    return [chunk async for chunk in sarvam_stream.tts_stream("x", lang)]


def test_tts_chunks_hold_whole_samples(monkeypatch):
    asked = _transport(monkeypatch, 200, [b"abc", b"d", b"efg"])
    assert asyncio.run(_speak("bn-IN")) == [b"ab", b"cd", b"ef"]
    assert asked[0]["speaker"] == "roopa_bn_conversational"
    assert (asked[0]["output_audio_codec"], asked[0]["speech_sample_rate"]) == ("linear16", 24000)
    asyncio.run(_speak("ta-IN"))
    assert (asked[1]["model"], asked[1]["speaker"]) == config.TTS_VOICES["ta-IN"]


def test_every_language_has_a_voice():
    assert config.TTS_VOICES.keys() == config.LANGUAGES.keys()


def test_odia_is_heard_as_or_in(monkeypatch):
    urls = []

    async def open_socket(url):
        urls.append(url)
        return Socket()

    monkeypatch.setattr(sarvam_stream, "_open", open_socket)
    asyncio.run(sarvam_stream.RealtimeStt.connect("od-IN"))
    assert "language_code=or-IN&" in urls[0]


@pytest.mark.parametrize("status, chunks", [(429, [b"slow down"]), (200, [])])
def test_tts_failures(monkeypatch, status, chunks):
    _transport(monkeypatch, status, chunks)
    with pytest.raises(sarvam.SarvamError):
        asyncio.run(_speak("hi-IN"))


@pytest.mark.parametrize("failures, ok", [(1, True), (2, False)])
def test_listening_is_tried_once_more(monkeypatch, failures, ok):
    attempts = []

    async def open_socket(url):
        attempts.append(url)
        if len(attempts) <= failures:
            raise sarvam_stream.StreamError("Could not reach Sarvam (listening).", "connection")
        return Socket()

    monkeypatch.setattr(sarvam_stream, "_open", open_socket)
    monkeypatch.setattr(config, "STT_CONNECT_RETRY_SECONDS", 0)
    if ok:
        asyncio.run(sarvam_stream.RealtimeStt.connect("bn-IN"))
    else:
        with pytest.raises(sarvam_stream.StreamError):
            asyncio.run(sarvam_stream.RealtimeStt.connect("bn-IN"))
    assert len(attempts) == 2


@pytest.mark.parametrize("status, code", [(429, "busy"), (500, "unavailable")])
def test_failures_say_what_kind_they_are(monkeypatch, status, code):
    _transport(monkeypatch, status, [b"no"])
    with pytest.raises(sarvam_stream.StreamError) as failure:
        asyncio.run(_speak("hi-IN"))
    assert failure.value.code == code
