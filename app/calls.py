"""Call lifecycle. The only module that changes call rows.

ringing -> active -> done, or ringing/active -> unanswered. A phone call stays ringing until its
webhook reports how it went. Every status change is a guarded
UPDATE, so the scheduler thread and request threads cannot move the same call twice.
"""
import json
import logging
import secrets
import sqlite3
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from datetime import datetime, timedelta

from app import config, conversation, db, metrics, phone, sarvam, sarvam_stream

log = logging.getLogger(__name__)

CALL_COLUMNS = "id, date, dose_time, medicines, status, outcome, message, callback_at, created_at, channel"

CUT_OFF = " was cut off. Please call them."

# Opening line and audio being made while the phone rings, by call id.
_prepared: dict[int, Future] = {}


class UnknownCall(LookupError):
    """No call has this id."""


class WrongState(ValueError):
    """The call (or the line) is not in a state that allows this."""


class Forbidden(PermissionError):
    """A webhook that does not carry its call's token."""


def start(dose_time: str, items: list[dict], date: str | None = None, callback_of: int | None = None) -> int:
    """Ring the parent and return the call id. WrongState if a call is already in progress.

    The telephone rings when phone calls are set up and there is a number, else the browser page.
    With `callback_of`, that call's pending callback is used up in the same transaction.
    """
    now = config.now()
    stamp = now.strftime(config.TIMESTAMP)
    parent = family()
    by_phone = config.phone_enabled() and bool(parent["phone"])
    token = secrets.token_urlsafe(24) if by_phone else None
    with db.connect() as conn:
        if callback_of is not None:
            claimed = conn.execute(
                "UPDATE calls SET callback_at = NULL WHERE id = ? AND callback_at IS NOT NULL",
                (callback_of,),
            )
            if not claimed.rowcount:
                raise WrongState(f"Call {callback_of} has no pending callback.")
        inserted = conn.execute(
            "INSERT INTO calls (date, dose_time, medicines, items, created_at, updated_at, "
            "channel, webhook_token) SELECT ?, ?, ?, ?, ?, ?, ?, ? "
            "WHERE NOT EXISTS (SELECT 1 FROM calls WHERE status IN ('ringing', 'active'))",
            (
                date or now.date().isoformat(), dose_time, ", ".join(map(describe, items)),
                json.dumps(items), stamp, stamp, "phone" if by_phone else "browser", token,
            ),
        )
        if not inserted.rowcount:
            raise WrongState("A call is already in progress.")  # rolls back the callback claim
    call_id = inserted.lastrowid
    log.info("call %s ringing dose_time=%s callback_of=%s", call_id, dose_time, callback_of)
    if by_phone:
        call = {"id": call_id, "dose_time": dose_time, "items": items, "webhook_token": token}
        _dial(call, parent)
    else:
        _prepare(call_id)
    return call_id


def ringing() -> dict | None:
    """The call ringing the browser page now, if any."""
    with db.connect() as conn:
        return db.to_dict(conn.execute(
            "SELECT * FROM calls WHERE status = 'ringing' AND channel = 'browser'"
        ).fetchone())


def phone_result(token: str, payload: dict) -> None:
    """Apply a phone call's webhook. A repeat, or one that comes after the call closed, is ignored."""
    call, family = _webhook_call(token, payload)
    result = phone.parse_webhook(payload, family["parent_name"])
    with db.connect() as conn:
        applied = conn.execute(
            "UPDATE calls SET status = 'active', updated_at = ? "
            "WHERE id = ? AND status = 'ringing' AND channel = 'phone'",
            (_stamp(), call["id"]),
        ).rowcount
        if applied:
            _close_phone_call(conn, call, family["parent_name"], result)
    if not applied:
        log.warning("call %s webhook ignored status=%s", call["id"], result["status"])
        return
    metrics.record(
        call["id"], 0, "phone_call", result["duration"] * 1000, result["status"] != "failed",
        f"{result['status']} {result['reason']}".strip(),
    )
    log.info("call %s phone status=%s outcome=%s", call["id"], result["status"], result["outcome"])


def answer(call_id: int) -> dict:
    """Pick up a ringing call and return the opening line as text, PCM16 audio and timings."""
    started = time.perf_counter()
    with db.connect() as conn:
        _browser_only(conn, call_id)
        _transition(conn, call_id, "ringing", "active")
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
    with db.connect() as conn:
        conn.execute(
            "UPDATE calls SET status = 'ringing', transcript = '[]', updated_at = ? "
            "WHERE id = ? AND status = 'active'",
            (_stamp(), call_id),
        )


def think(call_id: int, heard: str) -> dict:
    """The reply to `heard`, saving nothing: conversation.reply's result plus "llm_ms"."""
    call, family = _active(call_id)
    started = time.perf_counter()
    result = conversation.reply(
        family["lang"], call["items"], call["transcript"] + [_parent_line(heard)],
        parent_name=family["parent_name"],
        child_name=family.get("child_name", ""),
        now=config.now().strftime("%H:%M"),
    )
    return {**result, "llm_ms": round((time.perf_counter() - started) * 1000)}


def commit(call_id: int, heard: str, result: dict) -> None:
    """Save the parent's words and the reply `think` made, finishing the call when it says so."""
    call, _ = _active(call_id)
    _save_reply(call, heard, result)
    log.info(
        'call %s parent="%s" outcome=%s done=%s', call_id, heard, result.get("outcome"), result["done"]
    )


def note_heard(call_id: int, heard: str) -> None:
    """Keep the parent's words when no reply could be made."""
    call, _ = _active(call_id)
    _save_transcript(call_id, call["transcript"], call["transcript"] + [_parent_line(heard)])


def family() -> dict:
    """The parent being called: parent_name, lang, phone."""
    with db.connect() as conn:
        return _family(conn)


def decline(call_id: int) -> None:
    """The parent rejected a ringing call."""
    with db.connect() as conn:
        _browser_only(conn, call_id)
        if not _miss(conn, config.now(), "answer", "id = ? AND status = 'ringing'", call_id):
            raise WrongState(f"Call {call_id} is {_get(conn, call_id)['status']}, not ringing.")
    _prepared.pop(call_id, None)
    log.info("call %s declined", call_id)


def hang_up(call_id: int) -> None:
    """The parent ended the call. A call that is already over is left as it is."""
    with db.connect() as conn:
        status = _get(conn, call_id)["status"]
        conn.execute(
            "UPDATE calls SET status = 'done', outcome = COALESCE(outcome, 'unanswered'), "
            "message = (SELECT parent_name FROM family) || ' ended the call early.', updated_at = ? "
            "WHERE id = ? AND status = 'active'",
            (_stamp(), call_id),
        )
    if status == "ringing":
        decline(call_id)
    log.info("call %s hung up while %s", call_id, status)


def close_abandoned() -> None:
    """At startup: no socket survives a restart, so an open browser call was cut off.

    A phone call carries on without us, so it waits for its webhook.
    """
    with db.connect() as conn:
        closed = conn.execute(
            "UPDATE calls SET status = 'unanswered', outcome = 'unanswered', "
            "message = 'The call with ' || (SELECT parent_name FROM family) || ? , updated_at = ? "
            "WHERE status IN ('ringing', 'active') AND channel = 'browser'",
            (CUT_OFF, _stamp()),
        ).rowcount
    if closed:
        log.warning("closed %s call(s) left open by the last run", closed)


def expire_unanswered(now: datetime | None = None) -> None:
    """Close calls that rang too long or were answered and then abandoned."""
    now = now or config.now()
    with db.connect() as conn:
        for status, timeout, verb in (
            ("ringing", config.RING_TIMEOUT_SECONDS, "answer"),
            ("active", config.ACTIVE_TIMEOUT_SECONDS, "finish"),
        ):
            where = "status = ? AND channel = 'browser' AND updated_at <= ?"
            for call_id in _miss(conn, now, verb, where, status, _before(now, timeout)):
                _prepared.pop(call_id, None)
                log.info("call %s expired while %s", call_id, status)
        for call_id in _close(
            conn, now,
            "'We got no result for the ' || dose_time || ' call to ' "
            "|| (SELECT parent_name FROM family) || '. Please call them.'",
            "status = 'ringing' AND channel = 'phone' AND updated_at <= ?",
            _before(now, config.PHONE_RESULT_TIMEOUT_SECONDS),
        ):
            log.warning("call %s had no phone result", call_id)


def due_callbacks(now: datetime | None = None) -> list[dict]:
    """Calls whose promised callback time has arrived and is not stale."""
    now = now or config.now()
    oldest = now - timedelta(minutes=config.CALLBACK_MAX_AGE_MINUTES)
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM calls WHERE callback_at BETWEEN ? AND ? ORDER BY callback_at",
            (oldest.strftime(config.TIMESTAMP), now.strftime(config.TIMESTAMP)),
        ).fetchall()
    return [db.to_dict(row) for row in rows]


def dose_schedule() -> dict[str, list[dict]]:
    """Each dose time -> the items due then, e.g. {"08:00": [to_item(medicine), ...]}."""
    schedule: dict[str, list[dict]] = {}
    with db.connect() as conn:
        for row in conn.execute("SELECT * FROM medicines ORDER BY id"):
            medicine = db.to_dict(row)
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
    with db.connect() as conn:
        return conn.execute(
            "SELECT 1 FROM calls WHERE date = ? AND dose_time = ?", (date, dose_time)
        ).fetchone() is not None


def week() -> list[dict]:
    """Calls from the last 7 days, newest first."""
    since = (config.now().date() - timedelta(days=6)).isoformat()
    return _list("WHERE date >= ? ORDER BY created_at DESC, id DESC", since)


def recent(limit: int) -> list[dict]:
    """The latest calls, newest first."""
    return _list("ORDER BY id DESC LIMIT ?", limit)


def detail(call_id: int) -> dict:
    """One call with everything that was said."""
    with db.connect() as conn:
        call = _get(conn, call_id)
    return {key: call[key] for key in (*CALL_COLUMNS.split(", "), "transcript")}


def _list(clause: str, *params: object) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(f"SELECT {CALL_COLUMNS} FROM calls {clause}", params).fetchall()
    return [dict(row) for row in rows]


def _stamp() -> str:
    return config.now().strftime(config.TIMESTAMP)


def _get(conn: sqlite3.Connection, call_id: int) -> dict:
    call = db.to_dict(conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone())
    if call is None:
        raise UnknownCall(f"No call with id {call_id}.")
    return call


def _family(conn: sqlite3.Connection) -> dict:
    return dict(conn.execute("SELECT * FROM family WHERE id = 1").fetchone())


def _transition(conn: sqlite3.Connection, call_id: int, old: str, new: str) -> None:
    changed = conn.execute(
        "UPDATE calls SET status = ?, updated_at = ? WHERE id = ? AND status = ?",
        (new, _stamp(), call_id, old),
    )
    if not changed.rowcount:
        raise WrongState(f"Call {call_id} is {_get(conn, call_id)['status']}, not {old}.")


def _miss(conn: sqlite3.Connection, now: datetime, verb: str, where: str, *params: object) -> list[int]:
    """Mark the matching calls unanswered ("Ma didn't <verb> the 08:00 call.") and return their ids."""
    message = f"(SELECT parent_name FROM family) || ' didn''t {verb} the ' || dose_time || ' call.'"
    return _close(conn, now, message, where, *params)


def _close(
    conn: sqlite3.Connection, now: datetime, message: str, where: str, *params: object
) -> list[int]:
    """Mark the matching calls unanswered with `message` (SQL text) and return their ids."""
    rows = conn.execute(
        f"UPDATE calls SET status = 'unanswered', outcome = 'unanswered', message = {message}, "
        f"updated_at = ? WHERE {where} RETURNING id",
        (now.strftime(config.TIMESTAMP), *params),
    ).fetchall()
    return [row["id"] for row in rows]


def _before(now: datetime, seconds: int) -> str:
    return (now - timedelta(seconds=seconds)).strftime(config.TIMESTAMP)


def _prepare(call_id: int) -> None:
    """Make the browser call's opening line while it rings."""
    _prepared[call_id] = _in_background(_make_opening, call_id)


def _dial(call: dict, family: dict) -> None:
    """Ring the telephone; if that fails, ring the browser page so the dose is not skipped."""
    try:
        attempt_id = phone.place_call(call, family)
    except phone.PhoneError as error:
        log.warning("call %s not placed, ringing the browser instead: %s", call["id"], error)
        metrics.record(call["id"], 0, "phone_call", 0, False, str(error))
        with db.connect() as conn:
            conn.execute(
                "UPDATE calls SET channel = 'browser', updated_at = ? "
                "WHERE id = ? AND status = 'ringing'",
                (_stamp(), call["id"]),
            )
        _prepare(call["id"])
        return
    with db.connect() as conn:
        conn.execute("UPDATE calls SET attempt_id = ? WHERE id = ?", (attempt_id, call["id"]))
    log.info("call %s placed by phone attempt=%s", call["id"], attempt_id)


def _browser_only(conn: sqlite3.Connection, call_id: int) -> None:
    if _get(conn, call_id)["channel"] != "browser":
        raise WrongState(f"Call {call_id} is on the telephone.")


def _webhook_call(token: str, payload: dict) -> tuple[dict, dict]:
    """The call and family a webhook is for; Forbidden unless both copies of the token match."""
    config_echo = payload.get("webhook_config")
    metadata = config_echo.get("metadata") if isinstance(config_echo, dict) else None
    metadata = metadata if isinstance(metadata, dict) else {}
    call_id = metadata.get("call_id")
    if type(call_id) is int and 0 < call_id < 2**62:
        with db.connect() as conn:
            call = db.to_dict(conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone())
            family = _family(conn)
        expected = ((call or {}).get("webhook_token") or "").encode()
        given = (token, str(metadata.get("token", "")))
        if expected and all(secrets.compare_digest(expected, one.encode()) for one in given):
            return call, family
    raise Forbidden("This webhook is not for one of our calls.")


def _close_phone_call(conn: sqlite3.Connection, call: dict, parent_name: str, result: dict) -> None:
    """Finish a phone call (already moved to active) from its parsed webhook."""
    if result["connected"]:
        _write_turn(conn, call, result["transcript"], {**result, "done": True})
    elif result["status"] == "failed":
        message = "'The call to ' || (SELECT parent_name FROM family) || ' could not be placed.'"
        _close(conn, config.now(), message, "id = ?", call["id"])
        log.warning("call %s failed: %s", call["id"], result["reason"])
    else:
        _miss(conn, config.now(), "answer", "id = ?", call["id"])


def cut_off(call_id: int, parent_name: str) -> None:
    """Close a call that broke mid-way, so the child knows and the line is free. Active calls only."""
    with db.connect() as conn:
        closed = conn.execute(
            "UPDATE calls SET status = 'unanswered', outcome = 'unanswered', message = ?, updated_at = ? "
            "WHERE id = ? AND status = 'active'",
            (f"The call with {parent_name}{CUT_OFF}", _stamp(), call_id),
        )
    if closed.rowcount:
        log.warning("call %s cut off", call_id)


def _active(call_id: int) -> tuple[dict, dict]:
    """The call and family for a turn, marking activity so a slow turn is not expired mid-way."""
    with db.connect() as conn:
        call, family = _get(conn, call_id), _family(conn)
        conn.execute(
            "UPDATE calls SET updated_at = ? WHERE id = ? AND status = 'active'", (_stamp(), call_id)
        )
    if call["status"] != "active":
        raise WrongState(f"Call {call_id} is {call['status']}, not active.")
    return call, family


def _parent_line(heard: str) -> dict:
    return {"role": "parent", "text": heard}


def _in_background(work: Callable, *args: object) -> Future:
    """Run `work` on a daemon thread; its result or error is in the returned future."""
    future: Future = Future()

    def run() -> None:
        try:
            future.set_result(work(*args))
        except Exception as error:
            log.warning("background %s%s failed: %s", work.__name__, args, error)
            future.set_exception(error)

    threading.Thread(target=run, daemon=True).start()
    return future


def _make_opening(call_id: int) -> dict:
    """The first line of a call as text and PCM16 audio, with what each step took."""
    with db.connect() as conn:
        call, family = _get(conn, call_id), _family(conn)
    with metrics.timed("opening_llm", call_id) as llm:
        text = conversation.opening(
            family["parent_name"], family["lang"], call["items"], family.get("child_name", "")
        )
    with metrics.timed("tts", call_id) as tts:
        pcm = sarvam_stream.tts_pcm(text, family["lang"])
    return {"text": text, "pcm": pcm, "llm_ms": llm["ms"], "tts_ms": tts["ms"]}


def _ready_opening(call_id: int) -> dict | None:
    """The opening prepared while ringing (waiting for it if still being made), or None."""
    future = _prepared.pop(call_id, None)
    if future is None or future.exception() is not None:
        return None
    return dict(future.result())


def _save_transcript(call_id: int, old: list[dict], new: list[dict]) -> None:
    with db.connect() as conn:
        saved = conn.execute(
            "UPDATE calls SET transcript = ?, updated_at = ? "
            # transcript in the WHERE: two overlapping turns cannot both be saved
            "WHERE id = ? AND status = 'active' AND json(transcript) = json(?)",
            (json.dumps(new), _stamp(), call_id, json.dumps(old)),
        )
    if not saved.rowcount:
        raise WrongState(f"Call {call_id} changed while this was being processed.")


def _save_reply(call: dict, heard: str, result: dict) -> None:
    """Store both lines of a turn and, when the call is over, its result."""
    said = [_parent_line(heard), {"role": "agent", "text": result["say"]}]
    with db.connect() as conn:
        _write_turn(conn, call, said, result)


def _write_turn(conn: sqlite3.Connection, call: dict, said: list[dict], result: dict) -> None:
    """Add what was said to an active call and, when the call is over, its result."""
    done = result["done"]
    message = result.get("message") if done else None
    callback = _callback_at(result) if done else None
    if callback:
        message = f"{message} We will call again at {callback.strftime('%I:%M %p').lstrip('0')}."
    saved = conn.execute(
        "UPDATE calls SET transcript = ?, status = ?, outcome = ?, message = ?, callback_at = ?, "
        # transcript in the WHERE: two overlapping turns cannot both be saved
        "updated_at = ? WHERE id = ? AND status = 'active' AND json(transcript) = json(?)",
        (
            json.dumps(call["transcript"] + said),
            "done" if done else "active",
            result.get("outcome") if done else None,
            message,
            callback and callback.strftime(config.TIMESTAMP),
            _stamp(),
            call["id"],
            json.dumps(call["transcript"]),
        ),
    )
    if not saved.rowcount:
        raise WrongState(f"Call {call['id']} changed while this turn was being processed.")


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
    with db.connect() as conn:
        call, lang = _get(conn, call_id), _family(conn)["lang"]
    if call["status"] in ("ringing", "active") or lang == "en-IN":
        return
    for line in call["transcript"]:
        if line["role"] == "parent" and line["text"]:
            try:
                line["en"] = sarvam.translate(line["text"], lang)
            except sarvam.SarvamError as error:
                log.warning("call %s line not translated: %s", call_id, error)
    with db.connect() as conn:
        conn.execute(
            "UPDATE calls SET transcript = ? WHERE id = ?", (json.dumps(call["transcript"]), call_id)
        )
