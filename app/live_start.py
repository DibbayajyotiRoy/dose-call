"""Serverless hosting: start the Lambda that will hold a live call (see app.events)."""
import json
import secrets

import boto3
from fastapi import APIRouter

from app import calls, config
from app.api import CallId

router = APIRouter(prefix="/api")


@router.post("/calls/{call_id}/live-start")
def live_start(call_id: CallId) -> dict:
    """The channel to meet the session on. The random part keeps others off it."""
    status = calls.detail(call_id)["status"]
    if status != "ringing":
        raise calls.WrongState(f"Call {call_id} is {status}, not ringing.")
    channel = f"/calls/{call_id}/{secrets.token_hex(16)}"
    boto3.client("lambda").invoke(
        FunctionName=config.SESSION_FUNCTION, InvocationType="Event",
        Payload=json.dumps({"call_id": call_id, "channel": channel}),
    )
    return {"channel": channel}
