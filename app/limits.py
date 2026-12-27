"""Daily limits, and the numbers that asked not to be rung. Counted atomically in app.store.

A phone number or client address is only ever kept as an HMAC of it.
"""
import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from app import config, store

INDIAN_MOBILE = re.compile(r"\+91[6-9][0-9]{9}")


class Limited(RuntimeError):
    """A limit is reached. The message is a plain sentence for the person."""


def mac(text: str) -> str:
    """HMAC-SHA256 under the server's secret.

    The secret is made once and kept in the store, so it survives every redeploy and needs no setting.
    """
    backend = store.current()
    row = backend.get_record("SECRET", "hmac")
    if row is None:
        backend.add_record("SECRET", "hmac", {"value": secrets.token_hex(32)})  # first one wins
        row = backend.get_record("SECRET", "hmac")
    if not (row or {}).get("value"):
        raise RuntimeError("The server secret is missing.")  # never hash with an empty key
    return hmac.new(row["value"].encode(), text.encode(), hashlib.sha256).hexdigest()


def mobile(phone: str) -> str | None:
    """The number as dialled if it is an Indian mobile, else None."""
    number = re.sub(r"[ -]", "", phone)
    return number if INDIAN_MOBILE.fullmatch(number) else None


def take(counters: list[tuple[str, int, str]]) -> list[str]:
    """Count one against every (name, limit, message) for today, or raise Limited and count none."""
    today = config.now().date().isoformat()
    keys = [f"{today}#{name}" for name, _, _ in counters]
    full = store.current().take([(key, limit) for key, (_, limit, _) in zip(keys, counters)])
    if full is not None:
        raise Limited(counters[full][2])
    return keys


def give_back(keys: list[str]) -> None:
    store.current().give_back(keys)


def take_phone(number: str) -> list[str]:
    """Count one call to `number` (see mobile) by the current account, or raise Limited."""
    hashed = mac(number)
    now = config.now().replace(tzinfo=config.TIMEZONE).astimezone(config.CALL_WINDOW_ZONE)
    first, last = config.CALL_WINDOW
    if not first <= now.strftime("%H:%M") <= last:
        raise Limited("Phone calls can only be made between 7:00 AM and 10:30 PM India time.")
    if store.current().get_record("BLOCKED", hashed) is not None:
        raise Limited("That number asked us to stop calling, so we will not ring it.")
    used = _numbers_used()
    if hashed not in used and len(used) >= config.NUMBERS_PER_ACCOUNT:
        raise Limited(
            f"You can ring at most {config.NUMBERS_PER_ACCOUNT} different numbers "
            f"in {config.NUMBER_DAYS} days."
        )
    return take([
        (f"phone#{store.owner_id()}", config.PHONE_CALLS_PER_ACCOUNT,
         "You have used all of today's phone calls. Please try again tomorrow."),
        (f"to#{hashed}", config.PHONE_CALLS_PER_NUMBER,
         "That number has had all the calls it can have today."),
        ("phone#all", config.PHONE_CALLS_PER_DAY,
         "Dose Call has made all of today's phone calls. Please try again tomorrow."),
    ])


def take_transfer(phone: str) -> tuple[str, list[str]]:
    """(number, counter keys) if one more call may be transferred to `phone` today, else ("", [])."""
    number = mobile(phone)
    if number and store.current().get_record("BLOCKED", hashed := mac(number)) is None:
        try:
            return number, take([(f"transfer#{hashed}", config.TRANSFERS_PER_NUMBER, "")])
        except Limited:
            pass
    return "", []


def note_number(number: str) -> None:
    """Remember that the current account rang `number`, for NUMBERS_PER_ACCOUNT."""
    backend, kind, hashed = store.current(), f"NUMBER#{store.owner_id()}", mac(number)
    day = config.now().date().isoformat()
    if not backend.add_record(kind, hashed, {"day": day}):
        backend.update_record(kind, hashed, {"day": day})


def is_guest() -> bool:
    """Whether the current account is a sample family's."""
    return (store.current().get_record("ACCOUNT", store.owner_id()) or {}).get("guest") is True


def take_browser() -> list[str]:
    message = "That is all the calls in the browser for today. Please try again tomorrow."
    return take([
        (f"browser#{store.owner_id()}",
         config.GUEST_BROWSER_CALLS if is_guest() else config.BROWSER_CALLS_PER_ACCOUNT, message),
        ("browser#all", config.BROWSER_CALLS_PER_DAY, message),
    ])


def take_prescription() -> None:
    message = "That is all the prescriptions we can read today. Please try again tomorrow."
    take([
        (f"prescription#{store.owner_id()}",
         config.GUEST_PRESCRIPTIONS if is_guest() else config.PRESCRIPTIONS_PER_ACCOUNT, message),
        ("prescription#all", config.PRESCRIPTIONS_PER_DAY, message),
    ])


def take_dictation() -> None:
    message = "That is all the recordings we can take today. You can still type the note."
    take([
        (f"dictation#{store.owner_id()}", config.DICTATIONS_PER_ACCOUNT, message),
        ("dictation#all", config.DICTATIONS_PER_DAY, message),
    ])


def take_note() -> list[str]:
    message = "That is all the notes for today. Please try again tomorrow."
    return take([
        (f"note#{store.owner_id()}", config.NOTES_PER_ACCOUNT, message),
        ("note#all", config.NOTES_PER_DAY, message),
    ])


def take_summary() -> None:
    message = "That is all the weekly summaries for today."
    take([
        (f"summary#{store.owner_id()}", config.SUMMARIES_PER_ACCOUNT, message),
        ("summary#all", config.SUMMARIES_PER_DAY, message),
    ])


def take_signup(address: str) -> list[str]:
    message = "Too many new accounts today. Please try again tomorrow."
    today = config.now().date().isoformat()
    return take([
        (f"signup#{mac(f'{today} {address}')}", config.SIGNUPS_PER_ADDRESS, message),
        ("signup#all", config.SIGNUPS_PER_DAY, message),
    ])


def take_guest(address: str) -> None:
    message = "No more sample families today. Please sign up instead."
    today = config.now().date().isoformat()
    take([
        (f"guest#{mac(f'{today} {address}')}", config.GUESTS_PER_ADDRESS, message),
        ("guest#all", config.GUESTS_PER_DAY, message),
    ])


def block(number_hash: str) -> None:
    """Never ring this number again, for any account."""
    store.current().add_record("BLOCKED", number_hash, {"at": config.now().strftime(config.TIMESTAMP)})


def phone_calls_left(phone: str) -> int:
    """How many more telephone calls the current account can make today."""
    today, backend = config.now().date().isoformat(), store.current()
    number = mobile(phone)
    caps = [
        (f"phone#{store.owner_id()}", config.PHONE_CALLS_PER_ACCOUNT),
        ("phone#all", config.PHONE_CALLS_PER_DAY),
        *([(f"to#{mac(number)}", config.PHONE_CALLS_PER_NUMBER)] if number else []),
    ]
    return max(0, min(limit - backend.count(f"{today}#{name}") for name, limit in caps))


def _numbers_used() -> set[str]:
    """Hashes of the numbers the current account rang in the last NUMBER_DAYS days."""
    since = (config.now().date() - timedelta(days=config.NUMBER_DAYS - 1)).isoformat()
    rows = store.current().records(f"NUMBER#{store.owner_id()}")
    return {hashed for hashed, row in rows if row["day"] >= since}
