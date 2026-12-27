"""What the owner sees: who does what. Never names of people, relations, medicines, numbers or what was said."""
import logging
import secrets
from collections import Counter
from datetime import datetime, timedelta

from app import config, store

log = logging.getLogger(__name__)

COUNTS = {  # column of the owner's page -> the action it counts
    "logins": "logged_in", "prescriptions": "read_prescription",
    "phone_calls": "phone_call", "browser_calls": "browser_call", "agent_uses": "agent_call",
    "notes": "note",
}


def record(action: str) -> None:
    """Keep one action of the current account. Never raises: counting must not break a request."""
    try:
        backend, account = store.current(), store.owner_id()
        row = backend.get_record("ACCOUNT", account)
        if not row:
            return
        at = config.now().strftime(config.TIMESTAMP)
        backend.add_record("USAGE", f"{at}#{secrets.token_hex(8)}", {
            "at": at, "account": account, "action": action,
            "region": row["region"], "device": row["device"],
        })
    except Exception:
        log.exception("could not record action=%s", action)


def report(days: int) -> dict:
    """The owner's page: today's totals, every account, and `days` days of activity and counts."""
    backend, today = store.current(), config.now().date()
    since = (today - timedelta(days=days - 1)).isoformat()
    rows = [row for _, row in backend.records("USAGE", since)]  # ponytail: rows are never pruned
    accounts = backend.records("ACCOUNT")
    today = today.isoformat()
    names = {account: row["username"] for account, row in accounts}
    signed_up = [row for _, row in accounts if not row.get("guest")]
    done = Counter(row["action"] for row in rows if row["at"].startswith(today))
    counted = Counter((row["account"], row["action"]) for row in rows)
    return {
        "totals": {
            "accounts": len(signed_up),
            "guests": len(accounts) - len(signed_up),
            "active_today": sum(row["last_seen_at"].startswith(today) for row in signed_up),
            "phone_calls_today": done["phone_call"],
            "browser_calls_today": done["browser_call"],
            "prescriptions_today": done["read_prescription"],
        },
        "limits": {"phone_calls_per_day": config.PHONE_CALLS_PER_DAY},
        "accounts": [
            {
                "username": row["username"], "guest": bool(row.get("guest")), "joined_at": _iso(row["joined_at"]),
                "last_seen_at": _iso(row["last_seen_at"]), "region": row["region"],
                "device": row["device"], "from": row["from"], "people": len(row.get("people") or ["1"]),
                **{column: counted[account, action] for column, action in COUNTS.items()},
                "parent_lang": row["parent_lang"], "phone_masked": row["phone_masked"],
                "child_phone_masked": row.get("child_phone_masked", ""),
            }
            for account, row in sorted(accounts, key=lambda one: one[1]["last_seen_at"], reverse=True)
        ],
        "recent": [
            {
                "at": _iso(row["at"]), "action": row["action"],
                "username": names.get(row["account"], "(deleted)"),
                "region": row["region"], "device": row["device"],
            }
            for row in rows[::-1][:config.USAGE_RECENT]
        ],
    }


def _iso(stamp: str) -> str:
    """A stored time as ISO 8601 with its offset."""
    return datetime.strptime(stamp, config.TIMESTAMP).replace(tzinfo=config.TIMEZONE).isoformat()
