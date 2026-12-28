"""Sign up, log in, session tokens, the accounts themselves and the people each one cares for.

An account has 1 to 5 people, each a slot "1" to "5" with its own space in the store; the account
record's "people" lists the slots in use (missing: ["1"]).

Records: "USER" username -> account id (what makes names unique), "ACCOUNT" id -> the account,
"SESSION" sha256(token) -> account id and expiry, "AGENTKEY" sha256(key) -> account id (the account
holds the same digest: one key each). Neither token nor key is ever stored.
"""
import hashlib
import hmac
import logging
import re
import secrets
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import cache
from zoneinfo import available_timezones

from app import config, limits, notes, store, usage

log = logging.getLogger(__name__)

USERNAME = re.compile(r"[a-z0-9_]{3,24}")
SOURCE = re.compile(r"[a-z0-9_-]{1,30}")
AGENT_KEY_PREFIX = "dc_"
MAX_PEOPLE = 5
NOT_YOURS = "That person is not in your list."
DEVICES = (  # in this order: Android also says Linux, an iPhone also says Mac
    ("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPhone"), ("Windows", "Windows"),
    ("Macintosh", "Mac"), ("Linux", "Linux"),
)
OLD_ZONES = {  # names some browsers still send, which a server's time zone data may not have
    "Asia/Calcutta": "Asia/Kolkata", "Asia/Katmandu": "Asia/Kathmandu", "Asia/Dacca": "Asia/Dhaka",
    "Asia/Saigon": "Asia/Ho_Chi_Minh", "Asia/Rangoon": "Asia/Yangon", "Europe/Kiev": "Europe/Kyiv",
}


class Refused(Exception):
    """A request about an account that cannot be granted: the HTTP status and a plain sentence."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def sign_up(username: str, password: str, address: str, tz: str, agent: str, source: str) -> tuple[str, str]:
    """A new account: (session token, username)."""
    username = username.strip().lower()
    if not USERNAME.fullmatch(username):
        raise Refused(422, "A username is 3 to 24 letters, numbers or underscores.")
    if not config.MIN_PASSWORD_LENGTH <= len(password) <= config.MAX_PASSWORD_LENGTH:
        raise Refused(422, (
            f"A password is {config.MIN_PASSWORD_LENGTH} to {config.MAX_PASSWORD_LENGTH} characters."
        ))
    backend = store.current()
    taken = limits.take_signup(address)
    account = secrets.token_hex(16)
    if not backend.add_record("USER", username, {"account": account}):
        limits.give_back(taken)
        raise Refused(409, "That username is taken.")
    now, salt = _stamp(), secrets.token_bytes(16)
    backend.add_record("ACCOUNT", account, {
        "username": username, "salt": salt.hex(), "password": _hash(password, salt),
        "joined_at": now, "last_seen_at": now, **_seen_from(tz, agent),
        "from": source if SOURCE.fullmatch(source) else "", "parent_lang": "", "phone_masked": "",
    })
    with store.as_account(account):
        usage.record("signed_up")
    return _session(account), username


def log_in(username: str, password: str, tz: str, agent: str, source: str) -> tuple[str, str]:
    """(session token, username). The same refusal for an unknown name and a wrong password."""
    username = username.strip().lower()
    wrong = Refused(401, "That username or password is not right.")
    if not USERNAME.fullmatch(username):
        raise wrong
    backend = store.current()
    user = backend.get_record("USER", username)
    row = backend.get_record("ACCOUNT", user["account"]) if user else None
    if not _password_ok(username, row, password):
        raise wrong
    changes = {"last_seen_at": _stamp(), **_seen_from(tz, agent)}
    if not row["from"] and SOURCE.fullmatch(source):
        changes["from"] = source
    backend.update_record("ACCOUNT", user["account"], changes)
    with store.as_account(user["account"]):
        usage.record("logged_in")
    return _session(user["account"]), username


def new_guest(address: str, tz: str, agent: str, source: str) -> tuple[str, str, str]:
    """An empty sample family's account, two people: (session token, username, account id).

    It has no password, so nobody can log in to it: the token is the only way in (app.guest).
    """
    limits.take_guest(address)
    backend, account = store.current(), secrets.token_hex(16)
    username = f"guest_{secrets.token_hex(8)}"
    if not backend.add_record("USER", username, {"account": account}):
        raise Refused(409, "Please try again.")  # never share a name with a real account
    token, now = _session(account), _stamp()
    backend.add_record("ACCOUNT", account, {
        "username": username, "salt": secrets.token_hex(16), "password": "", "guest": True,
        "session": _digest(token), "people": ["1", "2"],
        "joined_at": now, "last_seen_at": now, **_seen_from(tz, agent),
        "from": source if SOURCE.fullmatch(source) else "", "parent_lang": "hi-IN", "phone_masked": "",
    })
    return token, username, account


def remove_guest(account: str) -> None:
    """Delete a sample family. Does nothing to an account that is not one."""
    backend = store.current()
    row = backend.get_record("ACCOUNT", account)
    if not row or row.get("guest") is not True:
        return
    backend.delete_record("SESSION", row["session"])
    _erase(account, row)


def expire_guests() -> None:
    """Delete the oldest sample families past their time, a few at a time (the minute tick)."""
    before = (config.now() - timedelta(hours=config.GUEST_HOURS)).strftime(config.TIMESTAMP)
    old = sorted(
        (row["joined_at"], account) for account, row in store.current().records("ACCOUNT")
        if row.get("guest") is True and row["joined_at"] <= before
    )
    for _, account in old[:config.GUEST_DELETES_PER_TICK]:
        try:
            remove_guest(account)
        except Exception:
            log.exception("could not delete guest %s", account[:8])


def log_out(token: str) -> None:
    """End a session. A sample family goes with it."""
    backend = store.current()
    session = backend.get_record("SESSION", _digest(token))
    backend.delete_record("SESSION", _digest(token))
    if session:
        remove_guest(session["account"])


def resolve(token: str, person: str = "") -> str | None:
    """The space of `person` ("": the first) in the account a session token is for, or None if
    the token is no good. Refused if that person is not the account's. Marks it as seen."""
    if not token:
        return None
    backend = store.current()
    session = backend.get_record("SESSION", _digest(token))
    if not session:
        return None
    if session["expires"] <= _stamp():
        log_out(token)
        return None
    row = backend.get_record("ACCOUNT", session["account"])
    if not row:
        return None
    _seen(session["account"], row)
    return _space_in(session["account"], row, person)


def slots(row: dict) -> list[str]:
    """The slots an account record has in use."""
    return row.get("people") or ["1"]


def space_of(account: str, slot: str) -> str:
    """Where one person's rows are kept. The first slot's is the account itself, as it always was."""
    return account if slot == "1" else f"{account}-{slot}"


def space(person: str = "") -> str:
    """The space of one of the current account's people ("": the first). Refused if not one."""
    return _space_in(store.owner_id(), profile(), person)


def add_person() -> str:
    """Take the lowest free slot of the current account, empty, and return it."""
    backend, account = store.current(), store.owner_id()
    while True:  # until nobody else changed the list in between
        row = profile()
        people = slots(row)
        if len(people) >= MAX_PEOPLE:
            raise Refused(409, f"You can add up to {MAX_PEOPLE} people.")
        slot = min(set(map(str, range(1, MAX_PEOPLE + 1))) - set(people))
        if backend.swap_record("ACCOUNT", account, "people", row.get("people"), sorted([*people, slot])):
            _wipe(space_of(account, slot), keep_ids=True)  # nothing late from whoever had the slot
            return slot


def remove_person(slot: str) -> None:
    """Remove one of the current account's people and everything saved for them."""
    backend, account = store.current(), store.owner_id()
    while True:
        row = profile()
        people = slots(row)
        if slot not in people:
            raise Refused(404, NOT_YOURS)
        if len(people) == 1:
            raise Refused(409, "You need at least one person.")
        rest = [other for other in people if other != slot]
        if backend.swap_record("ACCOUNT", account, "people", row.get("people"), rest):
            break
    # ponytail: the slot is free a moment before its rows are gone; adding wipes it again
    _wipe(space_of(account, slot), keep_ids=True)
    # the owner's page shows the last saved setup, which may have been theirs
    backend.update_record(
        "ACCOUNT", account, {"parent_lang": "", "phone_masked": "", "child_phone_masked": ""}
    )


def _space_in(account: str, row: dict, person: str) -> str:
    people = slots(row)
    if person and person not in people:
        raise Refused(404, NOT_YOURS)
    return space_of(account, person or people[0])


def _wipe(where: str, keep_ids: bool = False) -> None:
    """One person's setup, calls, timings, note and summary."""
    with store.as_account(where):
        store.current().delete_data(keep_ids=keep_ids)
        notes.delete()
        store.current().delete_record("SUMMARY", where)  # app/summary.py
        store.current().delete_record("STOP", where)  # app/stops.py


def resolve_agent_key(key: str) -> str | None:
    """The account a personal agent key is for, or None. Marks it as seen."""
    if not key.startswith(AGENT_KEY_PREFIX):
        return None
    backend, digest = store.current(), _digest(key)
    record = backend.get_record("AGENTKEY", digest)
    row = backend.get_record("ACCOUNT", record["account"]) if record else None
    # the account must name it too: two made at once would otherwise both work
    if not row or row.get("agent_key") != digest:
        return None
    _seen(record["account"], row)
    return record["account"]


def agent_key_made() -> str | None:
    """When the current account's agent key was made, or None if it has none."""
    return profile().get("agent_key_at") or None


def new_agent_key() -> tuple[str, str]:
    """(key, when made). The key before it stops working; this one is shown only now."""
    drop_agent_key()
    backend, account = store.current(), store.owner_id()
    key, made = AGENT_KEY_PREFIX + secrets.token_urlsafe(32), _stamp()
    backend.add_record("AGENTKEY", _digest(key), {"account": account})
    backend.update_record("ACCOUNT", account, {"agent_key": _digest(key), "agent_key_at": made})
    return key, made


def drop_agent_key() -> None:
    """Stop the current account's agent key working, if it has one."""
    backend, old = store.current(), profile().get("agent_key")
    if old:
        backend.delete_record("AGENTKEY", old)
        backend.update_record("ACCOUNT", store.owner_id(), {"agent_key": "", "agent_key_at": ""})


def profile() -> dict:
    """The current account's record."""
    row = store.current().get_record("ACCOUNT", store.owner_id())
    if not row:
        raise store.NoAccount("That account is gone.")
    return row


def saved_setup(lang: str, phone: str, child_phone: str) -> None:
    """Keep what the owner's page shows of a setup: the language and the numbers' last 4 digits."""
    changes = {
        "parent_lang": lang, "phone_masked": _masked(phone),
        "child_phone_masked": _masked(child_phone),
    }
    store.current().update_record("ACCOUNT", store.owner_id(), changes)
    usage.record("saved_setup")


def _masked(phone: str) -> str:
    number = re.sub(r"[ -]", "", phone)
    country = "+91 " if number.startswith("+91") else ""
    return f"{country}****** {number[-4:]}" if len(number) >= 8 else ""


def delete(password: str) -> None:
    """Remove the current account and everything saved under it."""
    backend, account, row = store.current(), store.owner_id(), profile()
    if not _password_ok(row["username"], row, password):
        raise Refused(403, "That password is not right.")  # not 401: the session is still good
    usage.record("deleted_account")
    # ponytail: reads every session to find this account's; index them by account if there are many.
    for digest, session in backend.records("SESSION"):
        if session["account"] == account:
            backend.delete_record("SESSION", digest)
    _erase(account, row)


def _erase(account: str, row: dict) -> None:
    """Everything saved under an account but its sessions. The account goes last, so a delete
    that fails part way can be done again."""
    backend = store.current()
    with store.as_account(account):
        drop_agent_key()
    for slot in range(1, MAX_PEOPLE + 1):  # every slot, so nothing of a removed person stays either
        _wipe(space_of(account, str(slot)))
    for hashed, _ in backend.records(f"NUMBER#{account}"):
        backend.delete_record(f"NUMBER#{account}", hashed)
    backend.delete_record("USER", row["username"])
    backend.delete_record("ACCOUNT", account)


def each(work: Callable[[], object]) -> None:
    """Run `work` once as every person of every account, several at a time. One failing does not
    stop the others."""
    def one(account: str) -> None:
        with store.as_account(account):
            try:
                work()
            except Exception:
                log.exception("account %s failed", account[:8])

    ids = [
        space_of(account, slot)
        for account, row in store.current().records("ACCOUNT")
        for slot in slots(row)
    ]
    # ponytail: a fixed pool; TICK_WORKERS stuck accounts would still hold up the rest.
    with ThreadPoolExecutor(config.TICK_WORKERS) as pool:
        list(pool.map(one, ids))


def _password_ok(username: str, row: dict | None, password: str) -> bool:
    """Check a password, counting failures: 429 after too many for one name."""
    backend = store.current()
    window = int(config.now().timestamp()) // config.LOGIN_WINDOW_SECONDS
    key = f"login#{window}#{username}"
    # counted before the check, so guesses sent all at once cannot pass the limit
    if backend.take([(key, config.LOGIN_FAILURES)]) is not None:
        raise Refused(429, "Too many wrong tries. Please wait 15 minutes.")
    salt = bytes.fromhex(row["salt"]) if row else _spare_salt()  # same work for an unknown name
    given = _hash(password[:config.MAX_PASSWORD_LENGTH], salt)
    good = hmac.compare_digest(given, row["password"] if row else "")
    if good:
        backend.give_back([key])
    return good


@cache
def _spare_salt() -> bytes:
    return secrets.token_bytes(16)


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(errors="surrogatepass"), salt=salt, n=2**14, r=8, p=1).hex()


def _seen(account: str, row: dict) -> None:
    seen = datetime.strptime(row["last_seen_at"], config.TIMESTAMP)
    if config.now() - seen > timedelta(seconds=config.LAST_SEEN_SECONDS):
        store.current().update_record("ACCOUNT", account, {"last_seen_at": _stamp()})


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _session(account: str) -> str:
    token = secrets.token_urlsafe(32)
    expires = (config.now() + timedelta(days=config.SESSION_DAYS)).strftime(config.TIMESTAMP)
    store.current().add_record("SESSION", _digest(token), {"account": account, "expires": expires})
    return token


@cache
def _zones() -> frozenset[str]:
    return frozenset(available_timezones())


def _seen_from(tz: str, agent: str) -> dict:
    device = next((name for mark, name in DEVICES if mark in agent), "Other")
    tz = OLD_ZONES.get(tz, tz)
    return {"region": tz if tz in _zones() else "", "device": device}


def _stamp() -> str:
    return config.now().strftime(config.TIMESTAMP)
