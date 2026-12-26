"""The scheduler on Lambda: one tick each time EventBridge calls, every minute."""
from app import calls, config, db, scheduler

db.init()


def handler(event: dict, context: object) -> None:
    """Ring whatever is due, then let background work finish before Lambda freezes the process."""
    scheduler.tick_all(config.now())
    calls.drain()
