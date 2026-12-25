"""Telephone calls through Sarvam Voice Agents: place one, and read what its webhook reports.

The agent itself lives on Sarvam's platform (docs/voice-agent.md). This module only sends it the
variables for one call and checks what comes back.
"""
import logging
import math
import re
from datetime import datetime

import httpx

from app import config

log = logging.getLogger(__name__)

OUTCOMES = ("taken", "not_yet", "problem")
E164 = re.compile(r"\+[1-9]\d{7,14}")

_client = httpx.Client(timeout=config.PHONE_REQUEST_TIMEOUT_SECONDS)


class PhoneError(RuntimeError):
    """The call could not be placed. The message is plain; the detail is in the log."""


def place_call(call: dict, family: dict) -> str:
    """Ring the parent's telephone about `call` and return Sarvam's attempt id."""
    number = re.sub(r"[ -]", "", family["phone"])
    if not E164.fullmatch(number):
        raise PhoneError("The phone number needs a country code, like +91.")
    url = (
        f"{config.VA_BASE_URL}/orgs/{config.VA_ORG_ID}"
        f"/workspaces/{config.VA_WORKSPACE_ID}/outbounds"
    )
    try:
        response = _client.post(
            url, headers={"X-API-Key": config.VA_API_KEY}, json=_body(call, family, number)
        )
    except httpx.HTTPError as error:
        log.warning("call %s: outbound request failed: %r", call["id"], error)
        raise PhoneError("The phone service could not be reached.") from error
    try:
        attempt_id = response.json()["attempt_id"] if response.is_success else None
    except (ValueError, KeyError, TypeError):
        attempt_id = None
    if not attempt_id or not isinstance(attempt_id, str):
        log.warning(
            "call %s: outbound refused: %s %.500s", call["id"], response.status_code, response.text
        )
        raise PhoneError("The phone service did not accept the call.")
    return attempt_id


def parse_webhook(payload: dict, parent_name: str = "Your parent") -> dict:
    """What a webhook means for the call: nothing in it is trusted without a check."""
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
        "reason": _line(payload.get("failure_reason")),
        "outcome": None,
        "message": None,
        "callback_minutes": None,
        "transcript": _transcript(payload.get("interaction_transcript")) if connected else [],
    }
    if connected:
        result |= _verdict(payload.get("final_agent_variables"), parent_name)
    return result


def _body(call: dict, family: dict, number: str) -> dict:
    language = config.LANGUAGES[family["lang"]]
    token = call["webhook_token"]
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
                "child_name": family["child_name"] or "your child",
                "language": language,
                "medicines_spoken": _spoken(call["items"]),
                "medicines_detail": "\n".join(map(_detail, call["items"])),
                "dose_time": _clock(call["dose_time"]),
            },
            "app_overrides": {"initial_language_name": language},
        },
        "user_config": {"user_phone_number": number},
        "webhook_config": {
            "url": f"{config.PUBLIC_URL}/api/phone/webhook?token={token}",
            "metadata": {"token": token, "call_id": call["id"]},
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
    outcome = variables.get("outcome")
    summary = _line(variables.get("summary"))[:config.MAX_PHONE_MESSAGE_CHARS]
    minutes = variables.get("callback_minutes") or ""
    minutes_ok = isinstance(minutes, str) and re.fullmatch(r"[0-9]{0,4}", minutes.strip())
    if outcome not in OUTCOMES or not summary or not minutes_ok:
        log.warning("unusable agent variables: %.300r", variables)
        outcome, minutes = "problem", ""
        summary = f"{parent_name} answered, but the result was unclear. Please call them."
    passed_on = _line(variables.get("message_for_child"))[:config.MAX_PHONE_MESSAGE_CHARS]
    if passed_on:
        summary = f"{summary} {parent_name} asked us to tell you: {passed_on}"
    minutes = int(minutes.strip() or 0)
    return {
        "outcome": outcome,
        "message": summary,
        "callback_minutes": minutes if outcome == "not_yet" and minutes else None,
    }
