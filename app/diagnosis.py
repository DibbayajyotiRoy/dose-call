"""What happened to a call, and why: a plain verdict from its row and its events."""
from datetime import datetime

from app import config

# Sarvam's own work during a browser call, by the step its failure is recorded under.
WORK = {
    "opening_llm": "writing the opening line", "tts": "making the opening audio",
    "stt_final": "listening", "llm": "thinking of a reply", "tts_first": "speaking the reply",
}
NOT_PLACED = {
    "bad_number": "The parent's phone number cannot be rung",
    "unreachable": "Sarvam could not be reached to place the call",
    "refused": "Sarvam refused the outbound call",
    "limit": "The phone was not rung",
}
ENDED = {  # how a browser call closed -> (verdict, step, next thing to check)
    "declined": ("The parent declined the call.", "ringing", "Ring again later."),
    "no_answer": ("The browser rang but nobody picked up.", "ringing", "Was /parent open on the phone?"),
    "inactive": (
        "The call was answered, then nothing happened until it timed out.", "answered",
        "Search the logs for this call: the process holding it probably stopped.",
    ),
    "cut_off": ("The call was cut off.", "answered", "Search the logs for this call."),
    "restarted": (
        "The server restarted during the call.", "answered", "Check why the server stopped.",
    ),
}
LOGS = "Search the logs for [call {id}]."
SESSION_START_SECONDS = 30  # a Lambda cold start is well inside this


def diagnose(call: dict, events: list[dict], now: datetime) -> dict:
    """{"verdict", "step": where it stopped, "check": what to look at next}."""
    verdict, step, check = _diagnose(call, events, now)
    return {"verdict": verdict, "step": step, "check": check.format(id=call["id"])}


def _diagnose(call: dict, events: list[dict], now: datetime) -> tuple[str, str, str]:
    last = {event["step"]: event for event in events}
    why = _code(last.get("ended"))
    if why == "completed":
        if "unusable_result" in last.get("phone_call", {}).get("detail", ""):
            return (
                "Answered, but the phone agent's result could not be read.", "ended",
                "Check the agent's output variables (docs/voice-agent.md).",
            )
        return f"The call finished: the outcome is {call['outcome']}.", "ended", "Nothing to fix."
    if why == "hung_up":
        return "The parent ended the call early.", "ended", "Ask them why, or ring again."
    if call["status"] == "done" and not why:
        return f"The call finished: the outcome is {call['outcome']}.", "ended", "Nothing to fix."
    if not events:
        return "Nothing was recorded for this call.", "unknown", LOGS
    if call["channel"] == "phone":
        return _phone(call, last, why, now)
    verdict, step, check = _browser(call, events, why, now)
    placed = last.get("phone_placed")
    if placed and not placed["ok"]:  # the telephone failed first: that is what to fix
        code, _, detail = placed["detail"].partition(": ")
        verdict = f"{NOT_PLACED.get(code, 'The phone call was not placed')}: {detail}. Rang the browser instead. {verdict}"
        step, check = "phone_placed", "Check GET /api/config/phone and the parent's number."
    return verdict, step, check


def _phone(call: dict, last: dict, why: str, now: datetime) -> tuple[str, str, str]:
    result = last.get("phone_call")
    if result:
        status, _, reason = result["detail"].partition(" ")
        if status == "no_answer":
            return "The phone rang but nobody answered.", "ringing", "Ring again, or call them yourself."
        if status == "busy":
            return "The parent's line was busy.", "ringing", "Ring again later."
        return (
            f"Sarvam could not connect the call: {reason or 'no reason given'}.", "phone_call",
            "Look up the attempt id in Sarvam's call logs.",
        )
    if "webhook_rejected" in last:
        return (
            "Sarvam sent a result but it was refused: the token did not match.", "webhook_rejected",
            "Check DOSE_CALL_PUBLIC_URL points at the server that placed the call.",
        )
    if "webhook_ignored" in last:
        return (
            "Sarvam's result arrived after the call had been closed.", "webhook_ignored",
            "The call ran longer than PHONE_RESULT_TIMEOUT_SECONDS, or Sarvam was slow.",
        )
    attempt = last.get("phone_placed", {}).get("detail", "no attempt id")
    answered = call.get("answered_at")
    if call["status"] == "ringing" and answered:
        return (
            f"Answered {_minutes(answered, now)} min ago, waiting for the result.",
            "phone_answered", "Wait for the call to end.",
        )
    if answered:
        return (
            "The parent answered, but no result ever came back from Sarvam.", "phone_answered",
            f"Check DOSE_CALL_PUBLIC_URL is reachable, and look up {attempt} in Sarvam's call logs.",
        )
    if call["status"] == "ringing":
        return (
            f"Waiting for the phone result for {_minutes(call['created_at'], now)} min.",
            "phone_placed", f"Look up {attempt} in Sarvam's call logs.",
        )
    return (
        "No result ever came back from Sarvam for the phone call.", "phone_placed",
        f"Check DOSE_CALL_PUBLIC_URL is reachable, and look up {attempt} in Sarvam's call logs.",
    )


def _browser(call: dict, events: list[dict], why: str, now: datetime) -> tuple[str, str, str]:
    # A call may be picked up again after a failure: only the latest try counts.
    tries = [
        at for at, event in enumerate(events)
        if event["step"] == "session_invoked" and event["ok"]
    ] or [at for at, event in enumerate(events) if event["step"] == "browser_connected"]
    attempt = events[tries[-1]:] if tries else events
    last = {event["step"]: event for event in attempt}
    invoked = last.get("session_invoked")
    if invoked and not invoked["ok"]:
        return (
            f"The session could not be started: {invoked['detail']}.", "session_invoked",
            "Check the API function's permission to invoke the session function.",
        )
    if "session_failed" in last:
        return (
            f"The session failed: {last['session_failed']['detail']}.", "session_failed",
            "Check the AppSync settings, then the session function's logs for [call {id}].",
        )
    if invoked and not {"session_started", "browser_connected"} & last.keys():
        if call["status"] == "ringing" and _seconds(invoked["created_at"], now) < SESSION_START_SECONDS:
            return "The session is starting.", "session_invoked", "Wait a few seconds."
        return (
            "The session never started: it was asked for but never ran.", "session_invoked",
            "Check the session function's errors and logs (import or permission failure).",
        )
    connected = last.get("browser_connected")
    if connected and not connected["ok"]:
        return (
            "The session started but the browser never connected.", "browser_connected",
            "Check the parent page's console, its network, and the AppSync key.",
        )
    for event in attempt:
        if event["step"] in WORK and not event["ok"] and event["detail"] != "fallback line used":
            return (
                f"The call broke while {WORK[event['step']]}: {event['detail']}", event["step"], LOGS,
            )
    if "live_error" in last:
        code, _, detail = last["live_error"]["detail"].partition(": ")
        if code == "browser_gone":
            return (
                f"The browser connection dropped mid-call: {detail}.", "live_error",
                "Check the parent's network and whether the page was closed.",
            )
        return f"The call broke: {detail}", "live_error", LOGS
    if why in ENDED:
        return ENDED[why]
    if call["status"] == "ringing":
        return (
            f"Ringing in the browser for {_minutes(call['created_at'], now)} min; not picked up yet.",
            "ringing", "Open /parent on the phone.",
        )
    if "opening_sent" not in last:
        return "Answered; the opening line has not been sent yet.", "answered", LOGS
    return "The call is in progress.", "opening_sent", "Wait for it to end."


def _code(event: dict | None) -> str:
    return event["detail"].partition(":")[0] if event else ""


def _seconds(stamp: str, now: datetime) -> float:
    return (now - datetime.strptime(stamp, config.TIMESTAMP)).total_seconds()


def _minutes(stamp: str, now: datetime) -> int:
    return max(0, int(_seconds(stamp, now) // 60))
