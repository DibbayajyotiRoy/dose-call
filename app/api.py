"""HTTP routes. Handlers are sync so blocking Sarvam calls run in the threadpool."""
import io
import json
import logging
import math
import re
import wave
from array import array
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, UploadFile, WebSocket
from pydantic import BaseModel, Field, StringConstraints, field_validator

from app import (
    accounts, calls, config, diagnosis, limits, live, metrics, notes, phone, sarvam, stops, store, summary, usage,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _text(max_length: int, min_length: int = 0, pattern: str | None = None):
    return Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=min_length, max_length=max_length, pattern=pattern
    )]


ClockTime = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
MAX_ANSWERED_BYTES = 1024
Relation = Literal[
    "mother", "father", "grandmother", "grandfather", "wife", "husband", "sister", "brother",
    "daughter", "son", "other",
]
NAMED = {  # what people are called at home -> relation, for a setup that never said
    "mother": "ma maa mum mummy mom mommy amma ammi aai mother মা माँ मां अम्मा",
    "father": "baba papa dad daddy appa abba abbu father বাবা पापा बाबा",
    "grandmother": "dadi nani thakuma dida didima grandma ajji paati दादी नानी ঠাকুমা দিদা",
    "grandfather": "dada nana dadu thakurda grandpa thatha दादा नाना দাদু ঠাকুরদা",
}
CallId = Annotated[int, Path(ge=1, le=2**62)]
Measure = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]  # browsers send fractions


class Medicine(BaseModel):
    """One prescribed medicine and when it is taken."""

    name: _text(config.MAX_NAME_LENGTH, min_length=1)
    dose: _text(config.MAX_DOSE_LENGTH) = ""
    purpose: _text(config.MAX_PURPOSE_LENGTH) = ""
    times: Annotated[list[ClockTime], Field(max_length=config.MAX_TIMES_PER_MEDICINE)] = []
    notes: _text(config.MAX_NOTES_LENGTH) = ""

    @field_validator("times")
    @classmethod
    def sort_times(cls, times: list[str]) -> list[str]:
        """Sorted, without duplicates."""
        return sorted(set(times))


class Setup(BaseModel):
    """Who to call, in which language, about what."""

    relation: Relation | None = None  # not sent: the saved one stays

    parent_name: _text(config.MAX_PARENT_NAME_LENGTH, min_length=1)
    lang: str
    child_name: _text(config.MAX_CHILD_NAME_LENGTH) = ""
    phone: _text(config.MAX_PHONE_LENGTH, pattern=r"^[0-9 +-]*$") = ""
    # the child's own number, for emergencies; not sent: the saved one stays
    child_phone: _text(config.MAX_PHONE_LENGTH, pattern=r"^[0-9 +-]*$") | None = None
    medicines: Annotated[list[Medicine], Field(max_length=config.MAX_MEDICINES)]
    consent: bool = False  # the person being rung agreed; needed with a number

    @field_validator("lang")
    @classmethod
    def known_language(cls, lang: str) -> str:
        """Only languages the app can call in."""
        if lang not in config.LANGUAGES:
            raise ValueError("unsupported language")
        return lang


class Note(BaseModel):
    """What the child wants passed on."""

    text: Annotated[str, Field(max_length=2000)]  # notes.save holds it to its real length


class ClientTiming(BaseModel):
    """What the browser measured for one turn."""

    turn: Annotated[int, Field(ge=0, le=1000)]
    record_ms: Measure
    speech_detected: bool
    audio_bytes: Measure
    round_trip_ms: Measure
    silence_to_audio_ms: Measure


@router.get("/health")
def health() -> dict:
    """Is the server up, is a Sarvam key configured and can it ring telephones."""
    return {"ok": True, "sarvam_key": config.has_sarvam_key(), "phone": config.phone_enabled()}


@router.get("/languages")
def languages() -> list[dict]:
    """Languages the parent can be called in."""
    return [{"code": code, "label": label} for code, label in config.LANGUAGES.items()]


@router.post("/prescription")
def read_prescription(file: UploadFile) -> dict:
    """Extract medicines from a photo or PDF. Saves nothing."""
    kind = file.content_type or ""
    if not (kind.startswith("image/") or kind == "application/pdf"):
        raise HTTPException(400, "Upload a photo or a PDF of the prescription.")
    data = _read(file)
    limits.take_prescription()
    with metrics.timed("extract"):
        medicines = sarvam.extract_prescription(data, file.filename or "prescription")
    usage.record("read_prescription")
    return {"medicines": [_fit(medicine) for medicine in medicines[:config.MAX_MEDICINES]]}


def relation_of(family: dict) -> str:
    """The saved relation, or the one the name suggests."""
    if family["relation"] in get_args(Relation):
        return family["relation"]
    first = next(iter(family["parent_name"].casefold().split()), "")
    for name in (first, first.removesuffix("ji")):  # "Dadiji"
        for relation, names in NAMED.items():
            if name in names.split():
                return relation
    return "other"


@router.get("/setup")
def get_setup() -> dict:
    """The saved family and medicines of one person."""
    backend = store.current()
    family = backend.get_family()
    return {
        **family, "relation": relation_of(family), "medicines": backend.get_medicines(),
        "person": store.person_id(), "stopped": stops.view(),
    }


@router.put("/setup")
def put_setup(setup: Setup, person: str = "") -> dict:
    """Replace the family and medicines. With person="new", of a person added for them."""
    if (setup.phone or setup.child_phone) and limits.is_guest():
        raise accounts.Refused(403, "Sign up to call a real phone.")
    if setup.phone and not setup.consent:
        raise HTTPException(422, "Please confirm they agreed to be called.")
    child = setup.child_phone
    if child is None:
        child = "" if person == "new" else store.current().get_family()["child_phone"]
    if child:
        number = limits.mobile(child)
        if not number:
            raise HTTPException(422, "Your number must be an Indian mobile, like +91 98765 43210.")
        if number[-10:] == re.sub(r"[ +-]", "", setup.phone)[-10:]:
            raise HTTPException(422, "Your number must be different from theirs.")
    if person != "new":
        return _save(setup, child)
    slot = accounts.add_person()  # only now: a refused setup adds nobody
    with store.as_account(accounts.space_of(store.owner_id(), slot)):
        return _save(setup, child)


def _save(setup: Setup, child: str) -> dict:
    # The first save with a time only: doses due before it were never going to be called.
    timed = any(medicine.times for medicine in setup.medicines)
    store.current().save_setup(
        setup.model_dump(exclude={"medicines", "consent"}, exclude_none=True),
        [medicine.model_dump() for medicine in setup.medicines],
        config.now().strftime(config.TIMESTAMP) if timed else None,
    )
    accounts.saved_setup(setup.lang, setup.phone, child)
    log.info("setup saved lang=%s medicines=%s", setup.lang, len(setup.medicines))
    return get_setup()


@router.get("/people")
def people() -> dict:
    """Everyone this account cares for, with what needs attention."""
    account, rows = store.owner_id(), []
    for slot in accounts.slots(accounts.profile()):
        with store.as_account(accounts.space_of(account, slot)):
            rows.append(_overview())
    return {"max": accounts.MAX_PEOPLE, "people": rows}


def _overview() -> dict:
    """One person's line of GET /api/people."""
    family, week = calls.family(), calls.week()  # newest first
    # the newest urgent call, unless one after it was answered (web/src/child/useUrgent.ts)
    at = next((index for index, call in enumerate(week) if call["urgent"]), None)
    urgent = None
    if at is not None and all(call["status"] != "done" for call in week[:at]):
        urgent = {"id": week[at]["id"], "created_at": week[at]["created_at"]}
    today = config.now().date().isoformat()
    finished = (
        call["outcome"] for call in week
        if call["date"] == today and call["status"] in ("done", "unanswered")
    )
    return {
        "id": store.person_id(), "name": family["parent_name"], "relation": relation_of(family),
        "set_up": family["setup_saved_at"] is not None, "live": bool(store.current().open_calls()),
        "urgent": urgent, "today": next(finished, None),
    }


@router.delete("/people/{person_id}", status_code=204)
def remove_person(person_id: str) -> None:
    """Remove a person and everything saved for them."""
    with store.as_account(accounts.space(person_id)):
        calls.expire_unanswered()  # one that rang out is not being waited for
        if store.current().open_calls():
            raise calls.WrongState("Wait for the call to end.")
    accounts.remove_person(person_id)


class Stop(BaseModel):
    days: Annotated[int, Field(ge=1, le=30)] | None  # None: until started again


@router.put("/stop")
def stop_calls(stop: Stop) -> dict:
    """Stop the scheduled calls to one person. "Call now" still works."""
    stops.stop(stop.days)
    return {"stopped": stops.view()}


@router.delete("/stop")
def start_calls() -> dict:
    """Start the scheduled calls again."""
    stops.start()
    return {"stopped": None}


@router.post("/calls")
def call_now() -> dict:
    """Ring them now about every medicine that has a time."""
    items = [calls.to_item(medicine) for medicine in get_setup()["medicines"] if medicine["times"]]
    if not items:
        raise HTTPException(400, "Add a medicine with a daily time and save before calling.")
    return {"call_id": calls.start(config.now().strftime("%H:%M"), items, manual=True)}


@router.get("/parent/incoming")
def incoming() -> dict:
    """The call ringing the browser page, polled by it. Telephone calls are not listed."""
    call = calls.ringing()
    if call is None:
        return {"call": None}
    family = calls.family()
    return {"call": {"id": call["id"], "parent_name": family["parent_name"], "lang": family["lang"]}}


@router.websocket("/calls/{call_id}/live")
async def live_call(socket: WebSocket, call_id: CallId) -> None:
    """Pick up the call and talk, streaming both ways."""
    await live.run(socket, call_id)


@router.post("/phone/webhook")
def phone_webhook(payload: dict, token: str = "") -> dict:
    """Sarvam reports how a telephone call went."""
    calls.phone_result(token, payload)
    return {"ok": True}


async def _ref(request: Request) -> object:
    """The "ref" of a small JSON body, read no further than it needs to be: anyone can post here."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_ANSWERED_BYTES:
            raise HTTPException(413, "That request is too large.")
    try:
        body = json.loads(data)
    except (ValueError, RecursionError):
        return None
    return body.get("ref") if isinstance(body, dict) else None


@router.post("/phone/answered")
def phone_answered(ref: Annotated[object, Depends(_ref)]) -> dict:
    """The phone agent says the call was picked up."""
    calls.phone_answered(ref)
    return {"ok": True}


@router.post("/calls/{call_id}/decline")
def decline(call_id: CallId) -> dict:
    """Reject the call."""
    calls.decline(call_id)
    return {"ok": True}


@router.post("/calls/{call_id}/hangup")
def hang_up(call_id: CallId) -> dict:
    """End the call."""
    calls.hang_up(call_id)
    return {"ok": True}


@router.post("/calls/{call_id}/client-timing")
def client_timing(call_id: CallId, timing: ClientTiming) -> dict:
    """Keep what the browser measured next to the server's own timings."""
    calls.detail(call_id)  # 404 for an unknown call
    rest = timing.model_dump(exclude={"turn", "silence_to_audio_ms"})
    metrics.record(call_id, timing.turn, "client", timing.silence_to_audio_ms, detail=json.dumps(rest))
    return {"ok": True}


@router.get("/calls/{call_id}/trace")
def trace(call_id: CallId) -> dict:
    """Everything about one call: what happened and why, what was said, how long each step took."""
    call, events = calls.detail(call_id), metrics.events(call_id)
    return {"call": call, "events": events, "diagnosis": diagnosis.diagnose(call, events, config.now())}


@router.get("/calls/{call_id}/recording")
def recording(call_id: CallId, part: Annotated[int, Query(ge=0, le=1000)] = 0) -> Response:
    """One slice of a phone call's recording. X-Parts says how many there are.

    Nothing is kept: each slice is fetched from Sarvam again.
    """
    interaction = calls.recording_of(call_id)
    audio = phone.recording(interaction) if interaction else None
    size = config.RECORDING_PART_BYTES
    parts = math.ceil(len(audio or b"") / size)
    if part >= parts:
        raise HTTPException(404, "No recording for this call.")
    return Response(
        audio[part * size : (part + 1) * size], media_type="audio/wav",
        headers={"Cache-Control": "no-store", "X-Parts": str(parts)},
    )


@router.get("/config/phone")
def phone_config() -> dict:
    """What still stops calls going to a real telephone, by name. Needs a session."""
    missing = config.phone_missing()
    if not phone.E164.fullmatch(calls.family()["phone"].replace(" ", "").replace("-", "")):
        missing.append(f"{calls.family()['parent_name']}'s phone number with a country code (setup page)")
    return {"ready": not missing, "missing": missing}


@router.get("/metrics")
def read_metrics() -> dict:
    """Latency per step, recent failures and recent calls."""
    return {
        "steps": metrics.summary(),
        "recent_errors": metrics.recent_errors(),
        "recent_calls": calls.recent(config.METRICS_CALLS),
    }


@router.get("/week")
def week() -> dict:
    """The last 7 days of calls."""
    return {"calls": calls.week()}


@router.get("/week/summary")
def week_summary() -> dict:
    """The last 7 days in two sentences."""
    return summary.week()


@router.post("/note/dictate")
def dictate_note(file: UploadFile) -> dict:
    """A spoken note as text. Saves nothing."""
    if file.content_type not in ("audio/wav", "audio/x-wav", "audio/wave"):
        raise HTTPException(400, "Send the recording as a WAV file.")
    data = _read(file, config.MAX_NOTE_AUDIO_BYTES, "That recording is too long. Keep it under 30 seconds.")
    silent = HTTPException(422, "We didn't hear anything. Please try again.")
    if _peak(data) <= config.NOTE_SILENCE_PEAK:
        raise silent
    limits.take_dictation()
    text = sarvam.dictate(data)
    if not text:
        raise silent
    return {"text": text}


@router.get("/note")
def get_note() -> dict:
    """The note for the parent, and whether they have heard it."""
    return notes.view()


@router.put("/note")
def put_note(note: Note) -> dict:
    """Leave a note for the next call, in place of any earlier one."""
    return notes.save(note.text)


@router.delete("/note")
def delete_note() -> dict:
    return notes.delete()


def _peak(wav: bytes) -> int:
    """The loudest sample of a 16-bit WAV. HTTPException if it is not one."""
    try:
        with wave.open(io.BytesIO(wav)) as audio:
            if audio.getsampwidth() == 2:
                frames = audio.readframes(audio.getnframes())
                return max(map(abs, array("h", frames[: len(frames) // 2 * 2])), default=0)
    except (wave.Error, EOFError):
        pass
    raise HTTPException(400, "Send the recording as a WAV file.")


def _fit(medicine: dict) -> dict:
    """An extracted medicine cut to what PUT /api/setup accepts, so saving it cannot fail on length."""
    return {
        "name": medicine["name"][:config.MAX_NAME_LENGTH],
        "dose": medicine.get("dose", "")[:config.MAX_DOSE_LENGTH],
        "purpose": medicine.get("purpose", "")[:config.MAX_PURPOSE_LENGTH],
        "times": medicine.get("times", [])[:config.MAX_TIMES_PER_MEDICINE],
        "notes": medicine.get("notes", "")[:config.MAX_NOTES_LENGTH],
    }


def _read(upload: UploadFile, most: int | None = None, too_large: str = "") -> bytes:
    # ponytail: Starlette has already spooled the body to disk; cap it at a proxy if exposed.
    most = config.MAX_UPLOAD_BYTES if most is None else most
    data = bytearray()
    while chunk := upload.file.read(config.UPLOAD_CHUNK_BYTES):
        data += chunk
        if len(data) > most:
            limit = f"That file is too large. The limit is {most // (1024 * 1024)} MB."
            raise HTTPException(400, too_large or limit)
    return bytes(data)
