"""The Lambda that holds one live call: app.live over AppSync Events (app.events)."""
import asyncio
import logging

from app import calls, config, events, live

logging.getLogger().setLevel(config.LOG_LEVEL)  # Lambda has already added the handler


async def _serve(call_id: int, channel: str) -> None:
    await live.run(await events.connect(channel), call_id)


def handler(event: dict, context: object) -> None:
    """`event` is {"call_id", "channel"}, sent by app.live_start."""
    try:
        asyncio.run(_serve(event["call_id"], event["channel"]))
    finally:
        # Lambda freezes the process on return: finish what was left to background threads.
        getattr(calls, "drain", lambda: None)()
