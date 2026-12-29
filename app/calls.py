"""Call lifecycle. The only module that changes call rows.

ringing -> active -> done, or ringing/active -> unanswered. A phone call stays ringing until its
webhook reports how it went. Every status change is a guarded
update in app.store, so the scheduler, request threads and other processes cannot move the same
call twice.
"""
import logging
import re
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, wait
from contextlib import contextmanager
from contextvars import copy_context
from datetime import datetime, timedelta

from app import (
    accounts, config, conversation, feelings, limits, logs, metrics, notes, phone, sarvam, sarvam_stream, store,
    usage,
)
from app.store import WrongState

log = logging.getLogger(__name__)

CALL_COLUMNS = "id, date, dose_time, medicines, status, outcome, message, callback_at, created_at, channel, answered_at, mood, intent, urgent"

CUT_OFF = " was cut off. Please call them."
CALL_AGAIN = " We will call again at "
FAULTS = ("cut_off", "restarted", "inactive", "no_result", "phone_failed", "not_placed")  # ends that are our failure
PHONE_BUSY = "That phone is on another call. Please try again in a few minutes."

# Opening line and audio being made while the phone rings, by (account, call id): ids repeat.
_prepared: dict[tuple[str, int], Future] = {}
# Background work not finished yet, for drain().
_running: set[Future] = set()


class UnknownCall(LookupError):
    """No call has this id."""


class Forbidden(PermissionError):
    """A request from the phone service that does not carry its call's proof."""


def start(
    dose_time: str, items: list[dict], date: str | None = None, callback_of: int | None = None,
    manual: bool = False,
) -> int:
    """Ring the parent and return the call id. WrongState if a call is already in progress.

    Where phone calls are set up only the telephone rings. If it cannot (no number, a limit), a
    `manual` call raises, and a scheduled one is kept as unanswered with the reason.
    The browser page rings only on a server without phone calls; a sample family is not called.
    With `callback_of`, that call's pending callback is used up in the same transaction.
    """
    now = config.now()
    stamp = now.strftime(config.TIMESTAMP)
    parent = family()
    number, taken, refused, reason = None, [], "", ""
    by_phone = config.phone_enabled()
    if by_phone and limits.is_guest():  # a guest never dials, and only telephones ring here
        raise WrongState("Sign up to call a real phone.")
    if by_phone:
        number = limits.mobile(parent["phone"])
        if not number:
            refused = "bad_number"
            reason = (
                "Only Indian mobile numbers (+91) can be called." if parent["phone"]
                else f"Add a phone number for {parent['parent_name'] or 'them'} first."
            )
            if manual:
                raise WrongState(reason)
    with _sole_call_to(number):  # held until the call's row says the phone is taken
        if number:
            try:
                taken = limits.take_phone(number)
            except limits.Limited as error:
                if manual:
                    raise
                refused, reason = "limit", str(error)
        if not by_phone:
            taken = limits.take_browser()
        transfer_to = ""
        if taken and by_phone:
            transfer_to, keys = limits.take_transfer(parent["child_phone"])
            taken += keys  # given back with the rest if no telephone rings
        token = secrets.token_urlsafe(24) if by_phone else None
        try:
            call_id = store.current().create_call({
                "date": date or now.date().isoformat(), "dose_time": dose_time,
                "medicines": ", ".join(map(describe, items)), "items": items, "status": "ringing",
                "transcript": [], "created_at": stamp, "updated_at": stamp,
                "channel": "phone" if by_phone else "browser", "webhook_token": token,
                "number_hash": limits.mac(number) if number else None,
            }, callback_of=callback_of)
        except Exception:
            limits.give_back(taken)
            raise
    with logs.about(call_id):
        log.info("call %s ringing dose_time=%s callback_of=%s", call_id, dose_time, callback_of)
        how = "phone" if by_phone else "browser"
        if parent["phone"] and not config.phone_enabled():
            how += f": phone settings missing: {', '.join(config.phone_missing())}"
        metrics.milestone(call_id, "ringing", how)
        if refused:
            metrics.milestone(call_id, "phone_placed", f"{refused}: {reason}", ok=False)
            message = f"We did not call {parent['parent_name']} at {dose_time}. {reason}"
            _close(call_id, now, message, "not_placed", status="ringing")
        elif by_phone:
            limits.note_number(number)
            call = {"id": call_id, "dose_time": dose_time, "items": items, "webhook_token": token,
                    "transfer_to": transfer_to}
            _dial(call, parent, taken)
        else:
            usage.record("browser_call")
            _prepare(call_id)
    return call_id


@contextmanager
def _sole_call_to(number: str | None) -> Iterator[None]:
    """WrongState if another person of this account is on a phone call to `number` (they may
    share a telephone). While inside, nobody else of the account can start one to it."""
    account = store.owner_id()
    people = accounts.slots(accounts.profile()) if number else []
    if len(people) < 2:
        yield
        return
    backend, hashed, mine = store.current(), limits.mac(number), store.account_id()
    # a counter of one as a lock; the minute in its name frees one that a crash left behind
    key = f"dial#{account}#{hashed}#{config.now():%Y%m%d%H%M}"
    if backend.take([(key, 1)]) is not None:
        raise WrongState(PHONE_BUSY)
    try:
        for space in (accounts.space_of(account, slot) for slot in people):
            if space == mine:
                continue
            with store.as_account(space):
                if any(
                    call["channel"] == "phone" and call["number_hash"] == hashed
                    for call in backend.open_calls()
                ):
                    raise WrongState(PHONE_BUSY)
        yield
    finally:
        backend.give_back([key])


def seed(call: dict, ended: str = "") -> None:
    """Keep a finished browser call that was never made: a sample family's history (app.guest).

    Created then closed, as a real one is, so the line is left free. Give them oldest first.
    """
    finished = {key: call[key] for key in ("status", "outcome", "message", "mood", "intent", "urgent")}
    call_id = store.current().create_call({
        **call, "status": "ringing", "medicines": ", ".join(map(describe, call["items"])),
        "channel": "browser", "outcome": None, "message": None, "mood": None, "intent": None,
        "urgent": None,
    })
    store.current().update_call(call_id, finished, status="ringing")
    if ended:  # what the call's trace page reads
        metrics.milestone(call_id, "ended", ended)


def ringing() -> dict | None:
    """The call ringing the browser page now, if any."""
    return next((
        call for call in store.current().open_calls()
        if call["status"] == "ringing" and call["channel"] == "browser"
    ), None)


def phone_result(token: str, payload: dict) -> None:
    """Apply a phone call's webhook. A repeat, or one that comes after the call closed, is ignored."""
    config_echo = payload.get("webhook_config")
    metadata = config_echo.get("metadata") if isinstance(config_echo, dict) else None
    metadata = metadata if isinstance(metadata, dict) else {}
    account = metadata.get("account")
    if not (isinstance(account, str) and re.fullmatch(r"[0-9a-z_-]{1,64}", account)):
        log.warning("phone webhook rejected: no account")
        raise Forbidden("This webhook is not for one of our calls.")
    with store.as_account(account):
        call, family = _webhook_call(token, metadata)
        with logs.about(call["id"]):
            result = phone.parse_webhook(payload, family["parent_name"])
            _apply_result(call, family, result, metadata.get("note"))


def phone_answered(ref: object) -> None:
    """The phone agent says a call was picked up. Kept once, while the call is still ringing.

    The status stays "ringing": only the webhook ends the call.
    """
    parts = ref.split(".") if isinstance(ref, str) else []
    if len(parts) == 3:
        account, number, _ = parts
        if re.fullmatch(r"[0-9a-z_-]{1,64}", account) and re.fullmatch(r"[1-9][0-9]{0,17}", number):
            call_id = int(number)
            if secrets.compare_digest(ref.encode(), phone.call_ref(account, call_id).encode()):
                with store.as_account(account), logs.about(call_id):
                    now = _stamp()
                    changes = {"answered_at": now, "updated_at": now}  # expiry counts from here
                    if store.current().update_call(
                        call_id, changes, status="ringing", channel="phone", answered_at=None
                    ):
                        metrics.milestone(call_id, "phone_answered")
                return
    log.warning("phone answered signal rejected")
    raise Forbidden("This is not one of our calls.")


def _apply_result(call: dict, family: dict, result: dict, note_id: object) -> None:
    if result.get("stop") and call["number_hash"]:
        limits.block(call["number_hash"])  # first: a late or repeated webhook must still be obeyed
    changes = _phone_changes(call, family["parent_name"], result)
    if not store.current().update_call(call["id"], changes, status="ringing", channel="phone"):
        log.warning("call %s webhook ignored status=%s", call["id"], result["status"])
        repeat = any(event["step"] == "phone_call" for event in metrics.events(call["id"]))
        why = "repeat" if repeat else "late"
        metrics.milestone(
            call["id"], "webhook_ignored", f"{why}: Sarvam reported {result['status']}", repeat
        )
        return
    if result["note_delivered"] and not result["stop"] and isinstance(note_id, str):
        notes.delivered(note_id)
    if result["status"] == "failed" and not result["connected"]:
        log.warning("call %s failed: %s", call["id"], result["reason"])
    said = f"{result['status']} {result['reason']}".strip()
    if result["unclear"]:
        said += " unusable_result"
    metrics.record(
        call["id"], 0, "phone_call", result["duration"] * 1000, result["status"] != "failed", said
    )
    _ended(
        call["id"],
        f"completed: {result['outcome']}" if result["connected"] else f"phone_{result['status']}",
    )
    log.info("call %s phone status=%s outcome=%s", call["id"], result["status"], result["outcome"])


def answer(call_id: int) -> dict:
    """Pick up a ringing call and return the opening line as text, PCM16 audio and timings."""
    started = time.perf_counter()
    _browser_only(call_id)
    _transition(call_id, "ringing", "active")
    metrics.milestone(call_id, "answered")
    try:
        opening = _ready_opening(call_id)
        if opening is None:
            opening = _make_opening(call_id)
        else:
            opening |= {"llm_ms": 0, "tts_ms": 0}  # made while ringing, nothing spent now
        _save_transcript(call_id, [], [{"role": "agent", "text": opening["text"]}])
    except Exception:
        ring_again(call_id)  # let the parent try again
        raise
    log.info("call %s answered", call_id)
    timings = {"stt_ms": 0, "llm_ms": opening["llm_ms"], "tts_ms": opening["tts_ms"]}
    timings["total_ms"] = round((time.perf_counter() - started) * 1000)
    return {"agent_text": opening["text"], "pcm": opening["pcm"], "timings": timings}


def ring_again(call_id: int) -> None:
    """Undo an answer that never reached the parent: active -> ringing, nothing said."""
    changes = {"status": "ringing", "transcript": [], "updated_at": _stamp()}
    store.current().update_call(call_id, changes, status="active")


def think(call_id: int, heard: str) -> dict:
    """The reply to `heard`, saving nothing: conversation.reply's result plus "llm_ms"."""
    call, family = _active(call_id)
    started = time.perf_counter()
    transcript = [*map(_without_note, call["transcript"]), _parent_line(heard)]
    result = conversation.reply(
        family["lang"], call["items"], transcript,
        parent_name=family["parent_name"],
        callback_allowed=not limits.is_guest(),  # nobody would ring a sample family back
        child_name=family.get("child_name", ""),
        now=config.now().strftime("%H:%M"),
    )
    # only to someone who has said something: a call that was silent throughout told nobody
    spoke = any(line["text"] for line in transcript if line["role"] == "parent")
    if result["done"] and result["outcome"] in phone.OUTCOMES and spoke and not result.get("urgent"):
        result = _with_note(result, family)
    return {**result, "llm_ms": round((time.perf_counter() - started) * 1000)}


def commit(call_id: int, heard: str, result: dict) -> None:
    """Save the parent's words and the reply `think` made, finishing the call when it says so.

    A finished call marks the note in its last line as heard: pass no "note_id" if it was not.
    """
    call, _ = _active(call_id)
    _save_reply(call, heard, result)
    # never the words themselves: logs are not the place for what a parent says
    log.info("call %s reply outcome=%s done=%s", call_id, result.get("outcome"), result["done"])


def note_heard(call_id: int, heard: str) -> None:
    """Keep the parent's words when no reply could be made."""
    call, _ = _active(call_id)
    _save_transcript(call_id, call["transcript"], call["transcript"] + [_parent_line(heard)])


def family() -> dict:
    """The parent being called: parent_name, lang, phone."""
    return store.current().get_family()


def decline(call_id: int) -> None:
    """The parent rejected a ringing call."""
    _browser_only(call_id)
    with logs.about(call_id):
        if not _miss(_get(call_id), config.now(), "answer", "declined", status="ringing"):
            raise WrongState(f"Call {call_id} is {_get(call_id)['status']}, not ringing.")
        _prepared.pop((store.account_id(), call_id), None)
        log.info("call %s declined", call_id)


def hang_up(call_id: int) -> None:
    """The parent ended the call. A call that is already over is left as it is."""
    call = _get(call_id)
    status = call["status"]
    with logs.about(call_id):
        if store.current().update_call(call_id, {
            "status": "done", "outcome": call["outcome"] or "unanswered",
            "message": f"{family()['parent_name']} ended the call early.", "updated_at": _stamp(),
        }, status="active"):
            _ended(call_id, "hung_up")
        if status == "ringing":
            decline(call_id)
        log.info("call %s hung up while %s", call_id, status)


def close_abandoned() -> None:
    """At startup: no socket survives a restart, so an open browser call was cut off.

    A phone call carries on without us, so it waits for its webhook. In Lambda a starting process
    says nothing about calls other processes hold, so expire_unanswered alone closes them.
    """
    if config.SERVERLESS:
        return
    message = f"The call with {family()['parent_name']}{CUT_OFF}"
    closed = sum(
        _close(call["id"], config.now(), message, "restarted", status=call["status"])
        for call in store.current().open_calls() if call["channel"] == "browser"
    )
    if closed:
        log.warning("closed %s call(s) left open by the last run", closed)


def expire_unanswered(now: datetime | None = None) -> None:
    """Close calls that rang too long or were answered and then abandoned."""
    now = now or config.now()
    for call in store.current().open_calls():
        status = call["status"]
        if call["channel"] == "browser":
            timeout, verb = (
                (config.RING_TIMEOUT_SECONDS, "answer") if status == "ringing"
                else (config.ACTIVE_TIMEOUT_SECONDS, "finish")
            )
            why = "no_answer" if status == "ringing" else "inactive"
            if _miss(call, now, verb, why, status=status, updated_by=_before(now, timeout)):
                _prepared.pop((store.account_id(), call["id"]), None)
                log.info("call %s expired while %s", call["id"], status)
        elif status == "ringing":
            message = (
                f"We got no result for the {call['dose_time']} call to {family()['parent_name']}. "
                "Please call them."
            )
            talk = config.PHONE_TALK_SECONDS if call.get("answered_at") else 0
            if family()["child_phone"]:  # it may have been put through to them
                talk += config.PHONE_TRANSFER_SECONDS
            stale = _before(now, config.PHONE_RESULT_TIMEOUT_SECONDS + talk)
            if _close(call["id"], now, message, "no_result", status=status, updated_by=stale):
                log.warning("call %s had no phone result", call["id"])


def due_callbacks(now: datetime | None = None) -> list[dict]:
    """Calls whose promised callback time has arrived and is not stale."""
    now = now or config.now()
    oldest = now - timedelta(minutes=config.CALLBACK_MAX_AGE_MINUTES)
    return store.current().due_callbacks(
        oldest.strftime(config.TIMESTAMP), now.strftime(config.TIMESTAMP)
    )


def dose_schedule() -> dict[str, list[dict]]:
    """Each dose time -> the items due then, e.g. {"08:00": [to_item(medicine), ...]}."""
    schedule: dict[str, list[dict]] = {}
    for medicine in store.current().get_medicines():
        for clock in medicine["times"]:
            schedule.setdefault(clock, []).append(to_item(medicine))
    return dict(sorted(schedule.items()))


def to_item(medicine: dict) -> dict:
    """The part of a medicine a call is about."""
    return {key: medicine[key] for key in ("name", "dose", "purpose", "times", "notes")}


def describe(item: dict) -> str:
    """A medicine as shown to the child: "name dose"."""
    return f"{item['name']} {item['dose']}".strip()


def has_call(date: str, dose_time: str) -> bool:
    """Whether this dose has already been rung on this date."""
    return store.current().has_call(date, dose_time)


def week() -> list[dict]:
    """Calls from the last 7 days, newest first."""
    since = (config.now().date() - timedelta(days=6)).isoformat()
    return [_summary(call) for call in store.current().calls_since(since)]


def recent(limit: int) -> list[dict]:
    """The latest calls, newest first."""
    return [_summary(call) for call in store.current().recent_calls(limit)]


def detail(call_id: int) -> dict:
    """One call with everything that was said."""
    call = _get(call_id)
    return {**_summary(call), "transcript": call["transcript"]}


def _summary(call: dict) -> dict:
    summary = {key: call[key] for key in CALL_COLUMNS.split(", ")}
    urgent = None if summary["urgent"] is None else bool(summary["urgent"])  # SQLite keeps 0 or 1
    return {**summary, "urgent": urgent, "has_recording": _recorded(call) is not None}


def recording_of(call_id: int) -> str | None:
    """Sarvam's id for the current account's answered phone call, or None. UnknownCall for others'."""
    return _recorded(_get(call_id))


def _recorded(call: dict) -> str | None:
    answered = call["channel"] == "phone" and call["status"] == "done"
    return call["interaction_id"] if answered else None


def _stamp() -> str:
    return config.now().strftime(config.TIMESTAMP)


def _get(call_id: int) -> dict:
    call = store.current().get_call(call_id)
    if call is None:
        raise UnknownCall(f"No call with id {call_id}.")
    return call


def _transition(call_id: int, old: str, new: str) -> None:
    changes = {"status": new, "updated_at": _stamp()}
    if not store.current().update_call(call_id, changes, status=old):
        raise WrongState(f"Call {call_id} is {_get(call_id)['status']}, not {old}.")


def _miss(call: dict, now: datetime, verb: str, why: str, **guard: object) -> bool:
    """Mark a call unanswered ("Ma didn't <verb> the 08:00 call.") if `guard` still holds."""
    message = f"{family()['parent_name']} didn't {verb} the {call['dose_time']} call."
    return _close(call["id"], now, message, why, **guard)


def _close(call_id: int, now: datetime, message: str, why: str, **guard: object) -> bool:
    """Mark a call unanswered with `message` if `guard` (see store.update_call) still holds."""
    closed = store.current().update_call(call_id, _unanswered(now, message), **guard)
    if closed:
        _ended(call_id, why)
    return closed


def _ended(call_id: int, why: str) -> None:
    metrics.milestone(call_id, "ended", why, ok=why.partition(":")[0] not in FAULTS)
    # once per call: every way here is behind a guarded update that only one caller wins
    if any(line["text"] for line in _get(call_id)["transcript"] if line["role"] == "parent"):
        # ponytail: a restart before this finishes leaves the call unclassified; queue it if that matters
        _in_background(_classify, call_id)


def _classify(call_id: int) -> None:
    """Note how the parent sounded, and raise the alarm if someone must act now.

    Runs after the result is saved, so a slow or failed Prism changes nothing. It can only make a
    result more serious.
    """
    call = _get(call_id)
    reading = feelings.read(call["transcript"]) or {}
    changes = {name: value for name, value in reading.items() if value is not None}
    if call["urgent"] or reading.get("urgent"):  # the live call's own alarm is never taken back
        changes |= _escalation(call, family()["parent_name"])
    if changes:
        store.current().update_call(call_id, changes, status=call["status"])


def _escalation(call: dict, parent_name: str) -> dict:
    message = call["message"] or ""
    if CALL_AGAIN in message:  # no longer true: the call back is cancelled
        before, _, after = message.partition(CALL_AGAIN)
        message = before + after.partition(".")[2]
    if not message.startswith(conversation.URGENT_PREFIX):
        message = f"{conversation.urgent_message(parent_name)} {message}".strip()
    return {"urgent": True, "outcome": "problem", "callback_at": None, "message": message}


def _unanswered(now: datetime, message: str) -> dict:
    return {
        "status": "unanswered", "outcome": "unanswered", "message": message,
        "updated_at": now.strftime(config.TIMESTAMP),
    }


def _before(now: datetime, seconds: int) -> str:
    return (now - timedelta(seconds=seconds)).strftime(config.TIMESTAMP)


def _prepare(call_id: int) -> None:
    """Make the browser call's opening line while it rings.

    Not in Lambda: the process that answers is another one, so `answer` makes the line itself.
    """
    if config.SERVERLESS:
        return
    _prepared[store.account_id(), call_id] = _in_background(_make_opening, call_id)


def _dial(call: dict, family: dict, taken: list[str]) -> None:
    """Ring the telephone; if that fails, close the call and ask the child to ring them."""
    try:
        attempt_id = phone.place_call(call, family)
    except phone.PhoneError as error:
        limits.give_back(taken)  # no telephone rang
        log.warning("call %s not placed: %s", call["id"], error)
        why = f"{error.code}: {error.detail or error}"
        metrics.milestone(call["id"], "phone_placed", why, ok=False)
        message = f"We could not place the call to {family['parent_name']}. Please call them."
        _close(call["id"], config.now(), message, "not_placed", status="ringing")
        return
    usage.record("phone_call")
    if attempt_id:
        store.current().update_call(call["id"], {"attempt_id": attempt_id})
    log.info("call %s placed by phone attempt=%s", call["id"], attempt_id)
    detail = f"attempt {attempt_id}" if attempt_id else "Sarvam did not confirm it in time"
    metrics.milestone(call["id"], "phone_placed", detail)


def _browser_only(call_id: int) -> None:
    if _get(call_id)["channel"] != "browser":
        raise WrongState(f"Call {call_id} is on the telephone.")


def _webhook_call(token: str, metadata: dict) -> tuple[dict, dict]:
    """The call and family a webhook is for; Forbidden unless both copies of the token match."""
    call_id = metadata.get("call_id")
    if type(call_id) is int and 0 < call_id < 2**62:
        call = store.current().get_call(call_id)
        expected = ((call or {}).get("webhook_token") or "").encode()
        given = (token, str(metadata.get("token", "")))
        if expected and all(secrets.compare_digest(expected, one.encode()) for one in given):
            return call, family()
        _note_rejected(call_id, call)
    log.warning("phone webhook rejected: no call with a matching token")
    raise Forbidden("This webhook is not for one of our calls.")


def _note_rejected(call_id: int, call: dict | None) -> None:
    """Note a bad token against a call still waiting. Once: anyone can post to the webhook."""
    with logs.about(call_id):
        log.warning("call %s: phone webhook with a wrong token", call_id)
        waiting = call and call["channel"] == "phone" and call["status"] == "ringing"
        if waiting and all(event["step"] != "webhook_rejected" for event in metrics.events(call_id)):
            metrics.milestone(call_id, "webhook_rejected", "bad_token", ok=False)


def _phone_changes(call: dict, parent_name: str, result: dict) -> dict:
    """What a phone call's parsed webhook makes of its ringing row."""
    if result["connected"]:
        changes = _turn_changes(call, result["transcript"], {**result, "done": True})
        return {**changes, "interaction_id": result["interaction_id"]}
    if result["status"] == "failed":
        message = f"The call to {parent_name} could not be placed."
    elif result["status"] == "busy":  # what a declined call is reported as
        message = f"{parent_name} declined the call, or was busy."
    else:
        message = f"{parent_name} didn't answer the {call['dose_time']} call."
    return _unanswered(config.now(), message)


def cut_off(call_id: int, parent_name: str) -> None:
    """Close a call that broke mid-way, so the child knows and the line is free. Active calls only."""
    message = f"The call with {parent_name}{CUT_OFF}"
    if _close(call_id, config.now(), message, "cut_off", status="active"):
        log.warning("call %s cut off", call_id)


def _active(call_id: int) -> tuple[dict, dict]:
    """The call and family for a turn, marking activity so a slow turn is not expired mid-way."""
    call = _get(call_id)
    store.current().update_call(call_id, {"updated_at": _stamp()}, status="active")
    if call["status"] != "active":
        raise WrongState(f"Call {call_id} is {call['status']}, not active.")
    return call, family()


def _parent_line(heard: str) -> dict:
    return {"role": "parent", "text": heard}


def _in_background(work: Callable, *args: object) -> Future:
    """Run `work` on a daemon thread; its result or error is in the returned future."""
    future: Future = Future()
    _running.add(future)
    future.add_done_callback(_running.discard)

    def run() -> None:
        try:
            future.set_result(work(*args))
        except Exception as error:
            log.warning("background %s%s failed: %s", work.__name__, args, error)
            future.set_exception(error)

    threading.Thread(target=copy_context().run, args=(run,), daemon=True).start()
    return future


def drain(timeout: float = 10) -> None:
    """Wait for background work. A Lambda handler calls this: returning freezes the process."""
    wait(list(_running), timeout)


def _make_opening(call_id: int) -> dict:
    """The first line of a call as text and PCM16 audio, with what each step took."""
    call, parent = _get(call_id), family()
    with metrics.timed("opening_llm", call_id) as llm:
        text = conversation.opening(
            parent["parent_name"], parent["lang"], call["items"], parent.get("child_name", "")
        )
    with metrics.timed("tts", call_id) as tts:
        pcm = sarvam_stream.tts_pcm(text, parent["lang"])
    return {"text": text, "pcm": pcm, "llm_ms": llm["ms"], "tts_ms": tts["ms"]}


def _ready_opening(call_id: int) -> dict | None:
    """The opening prepared while ringing (waiting for it if still being made), or None."""
    future = _prepared.pop((store.account_id(), call_id), None)
    if future is None or future.exception() is not None:
        return None
    return dict(future.result())


def _save_transcript(call_id: int, old: list[dict], new: list[dict]) -> None:
    # `transcript` in the guard: two overlapping turns cannot both be saved
    changes = {"transcript": new, "updated_at": _stamp()}
    if not store.current().update_call(call_id, changes, status="active", transcript=old):
        raise WrongState(f"Call {call_id} changed while this was being processed.")


def _with_note(result: dict, family: dict) -> dict:
    """The goodbye with the child's waiting note after it, or as it was."""
    waiting = notes.pending(family["lang"])
    if waiting is None:
        return result
    note_id, spoken = waiting
    line = conversation.note_line(family["lang"], family.get("child_name", ""), spoken)
    return {**result, "say": f"{result['say']} {line}", "note_id": note_id, "note_line": line}


def _without_note(line: dict) -> dict:
    """A transcript line as a model may see it: the note is the child's words, and stays out."""
    if "note" not in line:
        return line
    return {"role": line["role"], "text": line["text"].removesuffix(line["note"]).rstrip()}


def _save_reply(call: dict, heard: str, result: dict) -> None:
    """Store both lines of a turn and, when the call is over, its result."""
    agent = {"role": "agent", "text": result["say"]}
    if result.get("note_line"):
        agent["note"] = result["note_line"]
    said = [_parent_line(heard), agent]
    changes = _turn_changes(call, said, result)
    if not store.current().update_call(
        call["id"], changes, status="active", transcript=call["transcript"]
    ):
        raise WrongState(f"Call {call['id']} changed while this turn was being processed.")
    if result["done"]:
        if result.get("note_id"):
            notes.delivered(result["note_id"])
        _ended(call["id"], f"completed: {result.get('outcome')}")


def _turn_changes(call: dict, said: list[dict], result: dict) -> dict:
    """A call with what was said added and, when the call is over, its result."""
    done = result["done"]
    message = result.get("message") if done else None
    callback = _callback_at(result) if done else None
    if callback:
        message = f"{message}{CALL_AGAIN}{callback.strftime('%I:%M %p').lstrip('0')}."
    alarm = {"urgent": True} if result.get("urgent") else {}  # kept even if the goodbye is cut off
    return alarm | {
        "transcript": call["transcript"] + said,
        "status": "done" if done else "active",
        "outcome": result.get("outcome") if done else None,
        "message": message,
        "callback_at": callback and callback.strftime(config.TIMESTAMP),
        "updated_at": _stamp(),
    }


def _callback_at(result: dict) -> datetime | None:
    """When to ring again, or None."""
    minutes = result.get("callback_minutes")
    if result.get("outcome") != "not_yet" or not minutes or minutes < 0:
        return None
    return config.now() + timedelta(minutes=min(minutes, config.MAX_CALLBACK_MINUTES))


def translate_later(call_id: int) -> None:
    """Give the child an English version of what the parent said, without making anyone wait."""
    _in_background(_translate, call_id)


def _translate(call_id: int) -> None:
    """Add "en" to each parent line of a finished call. A line that fails is left without."""
    call, lang = _get(call_id), family()["lang"]
    if call["status"] in ("ringing", "active") or lang == "en-IN":
        return
    for line in call["transcript"]:
        if line["role"] == "parent" and line["text"]:
            try:
                line["en"] = sarvam.translate(line["text"], lang)
            except sarvam.SarvamError as error:
                log.warning("call %s line not translated: %s", call_id, error)
    store.current().update_call(call_id, {"transcript": call["transcript"]})
