"""Telephone calls through Sarvam Voice Agents: place one, and read what its webhook reports.

The agent itself lives on Sarvam's platform (docs/voice-agent.md). This module only sends it the
variables for one call and checks what comes back.
"""
import logging
import math
import re
import time
from datetime import datetime
from urllib.parse import quote

import httpx

from app import accounts, config, limits, notes, store

log = logging.getLogger(__name__)

OUTCOMES = ("taken", "not_yet", "problem")
E164 = re.compile(r"\+[1-9]\d{7,14}")
WEBHOOK_FIELDS = {  # as documented (instant outbound, webhook payload)
    "attempt_id", "status", "channel_info", "app_id", "app_version", "duration", "interaction_id",
    "failure_reason", "final_agent_variables", "webhook_config", "interaction_transcript",
}

_client = httpx.Client(timeout=config.PHONE_REQUEST_TIMEOUT_SECONDS)
# httpx logs every URL, and a recording's carries the call's interaction id
logging.getLogger("httpx").addFilter(lambda record: "/recordings/" not in record.getMessage())


class RecordingError(RuntimeError):
    """Sarvam would not give a recording. The message is plain and carries nothing of ours."""


def recording(interaction_id: str) -> bytes | None:
    """One call's WAV, fetched from Sarvam and kept nowhere. None if Sarvam has none."""
    url = (
        f"{config.VA_ANALYTICS_URL}/{config.VA_ORG_ID}/{config.VA_WORKSPACE_ID}/{config.VA_APP_ID}"
        f"/recordings/{quote(interaction_id, safe='')}"
    )
    failed = RecordingError("The recording could not be fetched just now. Please try again.")
    deadline = time.monotonic() + config.RECORDING_TIMEOUT_SECONDS
    audio = bytearray()
    try:
        with _client.stream("GET", url, headers={"X-API-Key": config.VA_API_KEY}) as response:
            if response.status_code == 404:
                return None
            if not response.is_success:
                log.warning("recording refused: HTTP %s", response.status_code)
                raise failed
            for chunk in response.iter_bytes():
                audio += chunk
                if len(audio) > config.MAX_RECORDING_BYTES or time.monotonic() > deadline:
                    log.warning("recording too large or too slow")
                    raise failed
    except httpx.HTTPError as error:
        log.warning("recording request failed: %s", type(error).__name__)  # its text has the URL
        raise failed from None
    return bytes(audio) or None


class PhoneError(RuntimeError):
    """The call could not be placed. The message is plain; `code` and `detail` say why."""

    def __init__(self, message: str, code: str, detail: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.detail = detail


def place_call(call: dict, family: dict) -> str | None:
    """Ring the parent's telephone about `call`: Sarvam's attempt id, None if it was not confirmed."""
    number = re.sub(r"[ -]", "", family["phone"])
    if not E164.fullmatch(number):
        raise PhoneError("The phone number needs a country code, like +91.", "bad_number")
    url = (
        f"{config.VA_BASE_URL}/orgs/{config.VA_ORG_ID}"
        f"/workspaces/{config.VA_WORKSPACE_ID}/outbounds"
    )
    try:
        response = _client.post(
            url, headers={"X-API-Key": config.VA_API_KEY}, json=_body(call, family, number)
        )
    except httpx.ReadTimeout:
        # Sarvam may well be ringing already. The result still arrives by webhook, and a call
        # with no result is closed as missed, so never ring a second time from here.
        log.warning("call %s: Sarvam did not confirm the call in time", call["id"])
        return None
    except httpx.HTTPError as error:
        log.warning("call %s: outbound request failed: %r", call["id"], error)
        raise PhoneError(
            "The phone service could not be reached.", "unreachable", type(error).__name__
        ) from error
    try:
        attempt_id = response.json()["attempt_id"] if response.is_success else None
    except (ValueError, KeyError, TypeError):
        attempt_id = None
    if not attempt_id or not isinstance(attempt_id, str):
        reason = _refusal(response, number, call["webhook_token"])
        log.warning("call %s: outbound refused: %s %s", call["id"], response.status_code, reason)
        raise PhoneError(
            "The phone service did not accept the call.", "refused",
            f"HTTP {response.status_code} {reason}".strip(),
        )
    return attempt_id


def call_ref(account: str, call_id: int) -> str:
    """What the agent quotes to say a call was picked up. It opens nothing else."""
    return f"{account}.{call_id}.{limits.mac(f'answered {account} {call_id}')}"


def parse_webhook(payload: dict, parent_name: str = "Your parent") -> dict:
    """What a webhook means for the call: nothing in it is trusted without a check."""
    # Sarvam documents no transfer or end reason here. Note the name of anything new, never values,
    # except an end reason that is plainly a code like CALL_TRANSFER.
    new = sorted(set(payload) - WEBHOOK_FIELDS)
    if new:
        reason = payload.get("end_reason")
        code = reason if isinstance(reason, str) and re.fullmatch(r"[A-Z_]{1,40}", reason) else ""
        log.info("webhook fields not in the docs: %.200s %s", new, code)
    status = payload.get("status")
    if status not in ("connected", "no_answer", "busy"):
        status = "failed"
    duration = payload.get("duration")
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
        duration = 0
    connected = status == "connected"
    result = {
        "status": status,
        "connected": connected,
        "duration": duration,
        "reason": _scrub(_line(payload.get("failure_reason"))),
        "unclear": False,
        "outcome": None,
        "message": None,
        "callback_minutes": None,
        "note_delivered": False,
        "interaction_id": _interaction_id(payload.get("interaction_id")) if connected else None,
        "transcript": _transcript(payload.get("interaction_transcript")) if connected else [],
    }
    if connected:
        result |= _verdict(payload.get("final_agent_variables"), parent_name)
    return result


def _interaction_id(value: object) -> str | None:
    """What Sarvam calls the conversation, used later to fetch its recording."""
    return value if isinstance(value, str) and re.fullmatch(r"[\w/.:-]{1,200}", value) else None


def _refusal(response: httpx.Response, *secrets: str) -> str:
    """Sarvam's own words for a refusal. Never the echo of what we sent."""
    try:
        body = response.json()
    except ValueError:
        return ""
    body = body if isinstance(body, dict) else {}
    found = body.get("detail") or body.get("message") or body.get("error")
    if isinstance(found, dict):
        found = found.get("message")
    if isinstance(found, list):  # validation errors; their "input" is our request
        found = "; ".join(
            f"{'.'.join(map(str, item.get('loc', [])))}: {item.get('msg', '')}"
            for item in found if isinstance(item, dict)
        )
    return _scrub(_line(found), *secrets)


def _scrub(text: str, *secrets: str) -> str:
    """Outside text fit to keep: short, with no secret of ours and nothing like a phone number."""
    for secret in (*secrets, config.VA_API_KEY):
        if secret:
            text = text.replace(secret, "***")
    return re.sub(r"\+?\d[\d -]{5,}\d", "[number]", text)[:200]


def _body(call: dict, family: dict, number: str) -> dict:
    language = config.LANGUAGES[family["lang"]]
    token = call["webhook_token"]
    note_id, note = notes.pending(family["lang"]) or (None, "")
    metadata = {"token": token, "call_id": call["id"], "account": store.account_id()}
    if note_id:
        metadata["note"] = note_id  # comes back with the webhook: which note the agent was given
    return {
        "app_config": {
            "app_id": config.VA_APP_ID,
            "app_version": int(config.VA_APP_VERSION),
            "connection_config": {
                "connection_id": config.VA_CONNECTION_ID,
                "agent_phone_number": config.VA_AGENT_NUMBER,
            },
            "agent_variables": {
                "parent_name": family["parent_name"],
                "child_name": family["child_name"] or accounts.profile()["username"],
                "language": language,
                "medicines_spoken": _spoken(call["items"]),
                "medicines_detail": "\n".join(map(_detail, call["items"])),
                "dose_time": _clock(call["dose_time"]),
                "child_note": note,
                "call_ref": call_ref(store.account_id(), call["id"]),
                "transfer_to": call.get("transfer_to", ""),
                "can_transfer": "yes" if call.get("transfer_to") else "no",
            },
            "app_overrides": {"initial_language_name": language},
        },
        "user_config": {"user_phone_number": number},
        "webhook_config": {
            "url": f"{config.PUBLIC_URL}/api/phone/webhook?token={token}",
            "metadata": metadata,
        },
    }


def _spoken(items: list[dict]) -> str:
    """"blood pressure and diabetes medicines"; a medicine with no purpose goes by its name."""
    purposes = [item["purpose"] for item in items if item.get("purpose")]
    parts = []
    if purposes:
        noun = "medicines" if len(purposes) > 1 else "medicine"
        parts.append(f"{_join(list(dict.fromkeys(purposes)))} {noun}")
    parts += [item["name"] for item in items if not item.get("purpose")]
    return _join(parts)


def _detail(item: dict) -> str:
    """One medicine as the agent may quote it."""
    fields = {
        "purpose": item.get("purpose"),
        "name": item["name"],
        "dose": item.get("dose"),
        "notes": item.get("notes"),
        "daily times": ", ".join(map(_clock, item.get("times", []))),
    }
    return "; ".join(f"{label}: {_line(value)}" for label, value in fields.items() if value)


def _join(parts: list[str]) -> str:
    """["a", "b", "c"] -> "a, b and c"."""
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} and {parts[-1]}"


def _clock(hhmm: str) -> str:
    """"20:00" -> "8:00 PM"."""
    return datetime.strptime(hhmm, "%H:%M").strftime("%I:%M %p").lstrip("0")


def _line(value: object) -> str:
    """Outside text as one line; "" if it is not text."""
    return " ".join(value.split()) if isinstance(value, str) else ""


def _transcript(lines: object) -> list[dict]:
    """Sarvam's English transcript in our shape; anything malformed is left out."""
    roles = {"agent": "agent", "user": "parent"}
    return [
        {"role": roles[line["role"]], "text": _line(line["en_text"])}
        for line in (lines if isinstance(lines, list) else [])
        if isinstance(line, dict) and line.get("role") in ("agent", "user") and _line(line.get("en_text"))
    ]


def _verdict(variables: object, parent_name: str) -> dict:
    """Outcome, line for the child and call back from the agent's output variables."""
    variables = variables if isinstance(variables, dict) else {}
    unclear = False
    outcome = variables.get("outcome")
    summary = _line(variables.get("summary"))[:config.MAX_PHONE_MESSAGE_CHARS]
    minutes = variables.get("callback_minutes")
    if type(minutes) is int and minutes >= 0:  # the agent sends a number or digits
        minutes = str(minutes)
    minutes = minutes or ""
    minutes_ok = isinstance(minutes, str) and re.fullmatch(r"[0-9]{0,4}", minutes.strip())
    if outcome not in OUTCOMES or not summary or not minutes_ok:
        # names only: the values are about what the parent said
        log.warning("unusable agent variables, got %.300s", sorted(map(str, variables)))
        unclear, outcome, minutes = True, "problem", ""
        summary = f"{parent_name} answered, but the result was unclear. Please call them."
    passed_on = _line(variables.get("message_for_child"))[:config.MAX_PHONE_MESSAGE_CHARS]
    if passed_on:
        summary = f"{summary} {parent_name} asked us to tell you: {passed_on}"
    stop = _line(variables.get("stop_calls")).lower() == "yes"  # the published agent may not send it
    if stop:
        outcome, minutes, unclear = "problem", "", False
        summary = f"{parent_name} asked us to stop calling. We will not ring that number again."
        if passed_on:
            summary = f"{summary} {parent_name} asked us to tell you: {passed_on}"
    minutes = int(minutes.strip() or 0)
    return {
        "note_delivered": _line(variables.get("note_delivered")).lower() == "yes",  # nor this
        "stop": stop,
        "outcome": outcome,
        "message": summary,
        "callback_minutes": minutes if outcome == "not_yet" and minutes else None,
        "unclear": unclear,
    }
