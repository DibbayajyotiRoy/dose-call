"""The Lambda that holds one live call: app.live over AppSync Events (app.events)."""
import asyncio
import logging

from app import calls, config, events, live, logs, metrics, store

log = logging.getLogger(__name__)
logging.getLogger().setLevel(config.LOG_LEVEL)  # Lambda has already added the handler


async def _serve(call_id: int, channel: str) -> None:
    step = "events_connect"
    try:
        socket = await events.connect(channel)
        step = "crashed"
        await live.run(socket, call_id)
    except Exception as error:
        log.exception("call %s session failed", call_id)
        metrics.milestone(call_id, "session_failed", f"{step}: {type(error).__name__}", ok=False)
        raise


def handler(event: dict, context: object) -> None:
    """`event` is {"account", "call_id", "channel"}, sent by app.live_start."""
    call_id = event["call_id"]
    try:
        with store.as_account(event["account"]), logs.about(call_id):
            metrics.milestone(call_id, "session_started")
            asyncio.run(_serve(call_id, event["channel"]))
    finally:
        # Lambda freezes the process on return: finish what was left to background threads.
        getattr(calls, "drain", lambda: None)()
