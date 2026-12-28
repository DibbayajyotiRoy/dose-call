"""MCP (Model Context Protocol) over Streamable HTTP, so a user's AI agent can use their account.

Stateless, one JSON answer per request and no stream: Lambda keeps nothing between requests. The
SignIn middleware has already set the account from the personal key, so every tool sees only that one.
Each tool then picks which of the account's people it is about (_run): it never guesses whom to
change or ring.
These are the versions that start with `initialize`; newer clients fall back to it.
"""
import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app import accounts, api, calls, config, limits, notes, store, usage

log = logging.getLogger(__name__)
router = APIRouter(include_in_schema=False)

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")  # newest first
MAX_BODY_BYTES = 64 * 1024
INSTRUCTIONS = (
    "Dose Call rings the people the user looks after at each medicine time and reports what they "
    "said. With more than one person, say which with `person`. "
    "Change times or place a call only when the user asks."
)
# Errors raised on purpose: their message is a plain sentence for the person.
EXPECTED = (limits.Limited, store.WrongState, calls.UnknownCall, accounts.Refused)


class Nothing(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArguments(Nothing):
    person: str | None = Field(
        None, max_length=config.MAX_PARENT_NAME_LENGTH,
        description="Whom this is about: a name or id from get_people. Needed to change or ring "
        "anything when there are several people.",
    )


class NewTimes(NoArguments):
    medicine: str = Field(min_length=1, max_length=config.MAX_NAME_LENGTH,
                          description="The medicine's name, as get_schedule shows it.")
    times: list[api.ClockTime] = Field(
        max_length=config.MAX_TIMES_PER_MEDICINE,
        description='All its daily times, 24-hour "HH:MM". An empty list stops calls for it.',
    )


class NewNote(NoArguments):
    text: str = Field(min_length=1, max_length=config.MAX_NOTE_LENGTH,
                      description="The message, in any Indian language or English.")


def get_people(_: Nothing) -> dict:
    return api.people()


def get_schedule(_: NoArguments) -> dict:
    saved = api.get_setup()
    return {
        "parent_name": saved["parent_name"],
        "language": config.LANGUAGES[saved["lang"]],
        "medicines": saved["medicines"],
        "calls_ring": _rings(saved["phone"]),
        "calls_stopped": saved["stopped"],
        "phone_calls_left_today": limits.phone_calls_left(saved["phone"]),
    }


def get_today(_: NoArguments) -> dict:
    today = config.now().date().isoformat()
    made = [_call(call) for call in calls.week() if call["date"] == today]
    latest = {call["time"]: call["status"] for call in reversed(made)}  # the newest one wins
    doses = [
        {"time": clock, "medicines": [calls.describe(item) for item in items],
         "status": latest.get(clock, "not called")}
        for clock, items in calls.dose_schedule().items()
    ]
    note = notes.view()["note"]
    waiting = note["text"] if note and not note["delivered_at"] else None
    return {"date": today, "time_now": config.now().strftime("%H:%M"), "doses": doses, "calls": made,
            "note_waiting": waiting}


def get_week(_: NoArguments) -> dict:
    return {"calls": [_call(call) for call in calls.week()]}


def set_medicine_times(new: NewTimes) -> dict:
    saved = api.get_setup()
    names = [medicine["name"] for medicine in saved["medicines"]]
    wanted = new.medicine.strip().casefold()
    found = [index for index, name in enumerate(names) if name.casefold() == wanted]
    if len(found) != 1:
        problem = "More than one medicine has" if found else "No medicine has"
        raise HTTPException(400, f"{problem} that name. The medicines are: {', '.join(names) or 'none'}.")
    saved["medicines"][found[0]]["times"] = new.times
    # consent: the number is unchanged, and they agreed when it was saved
    after = api.put_setup(api.Setup(**saved | {"consent": True, "relation": None}))  # None: as saved
    return {"medicine": names[found[0]], "times": after["medicines"][found[0]]["times"]}


def leave_note(new: NewNote) -> dict:
    return notes.save(new.text)


def call_parent_now(_: NoArguments) -> dict:
    call_id = api.call_now()["call_id"]
    phone = calls.detail(call_id)["channel"] == "phone"
    return {"call_id": call_id, "ringing": "their telephone" if phone else "the browser page"}


def _rings(phone: str) -> str:
    if limits.is_guest() or not config.phone_enabled():
        return "the browser page"
    return "their telephone" if limits.mobile(phone) else "nothing until a phone number is added on the website"


def _call(call: dict) -> dict:
    """A call without what was said."""
    keys = ("date", "medicines", "status", "outcome", "message", "callback_at", "channel", "mood", "intent",
            "urgent")
    said = {"time": call["dose_time"], **{key: call[key] for key in keys}}
    if call["status"] == "ringing" and call["answered_at"]:
        said["status"] = "on the call now"
    return said


def _tool(work, arguments: type[BaseModel], description: str, **hints: bool) -> tuple:
    listed = {
        "name": work.__name__, "description": description,
        "inputSchema": arguments.model_json_schema(), "annotations": hints,
    }
    return work.__name__, (work, arguments, listed)


TOOLS = dict([
    _tool(get_people, Nothing, "The people looked after: name, relation, id and how each is doing "
          "today.", readOnlyHint=True),
    _tool(get_schedule, NoArguments, "Who is called, in which language, the medicines and their "
          "times, and whether calls can ring their telephone.", readOnlyHint=True),
    _tool(get_today, NoArguments, "Today's doses and calls: whether each was answered, what came of "
          "it, the message from it, any promised call back and a note still waiting to be passed "
          "on.", readOnlyHint=True),
    _tool(get_week, NoArguments, "The calls of the last 7 days and what came of each.",
          readOnlyHint=True),
    _tool(set_medicine_times, NewTimes, "Change the daily times of one medicine already on the "
          "schedule. Use only when the user asks.", readOnlyHint=False, destructiveHint=True),
    _tool(leave_note, NewNote, "Leave a short message the call agent passes on to the person in their "
          "next call. Use only when the user asks.", readOnlyHint=False, destructiveHint=True),
    _tool(call_parent_now, NoArguments, "Places a real phone call to the person right now, about "
          "every medicine with a time (it rings the browser page if phone calls are not set up). Use "
          "only when the user asks for a call.", readOnlyHint=False, destructiveHint=True),
])


async def _body(request: Request) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BODY_BYTES:
            raise HTTPException(413, "That request is too large.")
    return bytes(data)


@router.api_route("/mcp", methods=["GET", "DELETE"])
def no_stream() -> Response:
    """There is no stream to open and no session to end."""
    return JSONResponse({"detail": "Send POST requests here."}, 405, headers={"Allow": "POST"})


@router.post("/mcp")
def mcp(request: Request, raw: Annotated[bytes, Depends(_body)]) -> Response:
    """One JSON-RPC message."""
    origin = request.headers.get("origin")
    if origin and origin != config.WEB_ORIGIN:  # MCP asks for this: no other site's pages
        return JSONResponse({"detail": "Not from this website."}, 403)
    try:
        message = json.loads(raw)
    except (ValueError, RecursionError):
        return _error(None, -32700, "That is not JSON.", 400)
    if isinstance(message, list):
        return _error(None, -32600, "Batches are not supported.", 400)
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error(None, -32600, "Not a JSON-RPC 2.0 request.", 400)
    method, request_id = message.get("method"), message.get("id")
    if method is None and ("result" in message or "error" in message):
        return Response(status_code=202)  # an answer to us, who never ask anything
    if not isinstance(method, str) or ("id" in message and type(request_id) not in (str, int)):
        return _error(None, -32600, "Not a JSON-RPC 2.0 request.", 400)
    if "id" not in message:
        return Response(status_code=202)  # a notification
    version = request.headers.get("mcp-protocol-version")
    if method != "initialize" and version and version not in VERSIONS:
        # a plain 400 is what tells a newer client to fall back to `initialize`
        return _error(request_id, -32000, f"Supported versions: {', '.join(VERSIONS)}.", 400)
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        return _result(request_id, {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "dose-call", "title": "Dose Call", "version": "1.0.0"},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return _result(request_id, {})
    if method == "tools/list":
        return _result(request_id, {"tools": [listed for _, _, listed in TOOLS.values()]})
    if method != "tools/call":
        return _error(request_id, -32601, "Unknown method.")
    name, arguments = params.get("name"), params.get("arguments")
    if not isinstance(name, str) or name not in TOOLS:
        return _error(request_id, -32602, "Unknown tool.")
    return _result(request_id, _run(name, {} if arguments is None else arguments))


def _run(name: str, arguments: object) -> dict:
    """A tool's answer. A refusal is an answer too, so the agent can read it and tell the person."""
    work, model, _ = TOOLS[name]
    usage.record("agent_call")
    try:
        result = _for_person(name, work, model.model_validate(arguments))
        return _text(json.dumps(result, ensure_ascii=False))
    except ValidationError as error:  # never str(error): it repeats the values
        wrong = "; ".join(
            f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}" for e in error.errors()
        )
        return _text(wrong, failed=True)
    except HTTPException as error:
        return _text(str(error.detail), failed=True)
    except EXPECTED as error:
        return _text(str(error), failed=True)
    except Exception:
        log.exception("tool %s failed", name)
        return _text("Something went wrong on our side.", failed=True)


def _for_person(name: str, work, arguments: BaseModel) -> dict:
    """Run a tool as the person it names. With none named: the only one there is; else a tool
    that only reads answers for each of them, labelled, and any other refuses."""
    if not isinstance(arguments, NoArguments):
        return work(arguments)  # about the account, not one person
    account, rows = store.owner_id(), []
    for slot in accounts.slots(accounts.profile()):
        where = accounts.space_of(account, slot)
        with store.as_account(where):
            rows.append((slot, store.current().get_family()["parent_name"], where))
    wanted = (arguments.person or "").strip().casefold()
    found = rows
    if wanted:
        found = [row for row in rows if row[0] == wanted] or [
            row for row in rows if row[1].casefold() == wanted
        ]
    listed = ", ".join(f"{who} (id {slot})" for slot, who, _ in rows)
    if wanted and len(found) != 1:
        problem = "More than one person has" if found else "No one has"
        raise HTTPException(400, f"{problem} that name or id. The people are: {listed}.")
    if len(found) > 1 and not TOOLS[name][2]["annotations"]["readOnlyHint"]:
        raise HTTPException(400, f"Say which person, with `person`: {listed}.")
    answers = []
    for slot, who, where in found:
        with store.as_account(where):
            answers.append({"id": slot, "person": who, **work(arguments)})
    if len(rows) == 1:  # as it was before there could be several
        return {key: value for key, value in answers[0].items() if key not in ("id", "person")}
    return answers[0] if len(answers) == 1 else {"people": answers}


def _text(text: str, failed: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def _result(request_id: str | int, result: dict) -> Response:
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": result})


def _error(request_id: str | int | None, code: int, message: str, status: int = 200) -> Response:
    error = {"code": code, "message": message}
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "error": error}, status)
