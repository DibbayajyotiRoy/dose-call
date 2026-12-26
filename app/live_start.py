"""Serverless hosting: start the Lambda that will hold a live call (see app.events)."""
import json
import logging
import secrets

import boto3
from fastapi import APIRouter

from app import calls, config, logs, metrics, store
from app.api import CallId

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


@router.post("/calls/{call_id}/live-start")
def live_start(call_id: CallId) -> dict:
    """The channel to meet the session on. The random part keeps others off it."""
    status = calls.detail(call_id)["status"]
    if status != "ringing":
        raise calls.WrongState(f"Call {call_id} is {status}, not ringing.")
    channel = f"/calls/{call_id}/{secrets.token_hex(16)}"
    with logs.about(call_id):
        metrics.milestone(call_id, "session_invoked")  # before: the session records itself next
        try:
            boto3.client("lambda").invoke(
                FunctionName=config.SESSION_FUNCTION, InvocationType="Event",
                Payload=json.dumps(
                    {"account": store.account_id(), "call_id": call_id, "channel": channel}
                ),
            )
        except Exception as error:
            # the code only: AWS messages carry account ids
            code = getattr(error, "response", {}).get("Error", {}).get("Code") or type(error).__name__
            log.error("call %s session not invoked: %s", call_id, code)
            metrics.milestone(call_id, "session_invoked", f"invoke_failed: {code}", ok=False)
            raise
    return {"channel": channel}
