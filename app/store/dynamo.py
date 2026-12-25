"""The store on one DynamoDB table (string keys pk and sk, no indexes).

pk "FAMILY" the family and medicines, "CALL" and "EVENT" one item per row with the id zero-padded
in sk, "COUNTER" the last id of each, "LINE" present only while a call is ringing or active.
JSON columns are JSON strings, as in SQLite, so a transcript compares exactly. A None is left out.
"""
import json
import time
from collections.abc import Callable, Iterator
from decimal import Decimal
from functools import cache
from itertools import islice

import boto3
from botocore.exceptions import ClientError

from app import config, db
from app.store import WrongState

FAMILY = {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": "", "setup_saved_at": None}
NULLABLE_CALL = dict.fromkeys(("outcome", "message", "callback_at", "attempt_id", "webhook_token"))
FAMILY_KEY = {"pk": "FAMILY", "sk": "FAMILY"}
LINE_KEY = {"pk": "LINE", "sk": "LINE"}
CONFLICT_ATTEMPTS = 5  # a write that collided with another Lambda's transaction is tried again


def get_family() -> dict:
    """parent_name, child_name, lang, phone, setup_saved_at."""
    item = _item(FAMILY_KEY) or {}
    return {name: item.get(name, default) for name, default in FAMILY.items()}


def get_medicines() -> list[dict]:
    """The medicines in the order they were saved."""
    return json.loads((_item(FAMILY_KEY) or {}).get("medicines", "[]"))


def save_setup(family: dict, medicines: list[dict], saved_at: str | None) -> None:
    """Replace the family and medicines. The first `saved_at` given is the one kept."""
    values = {**family, "medicines": json.dumps(medicines)}
    sets = [f"#{name} = :{name}" for name in values]
    if saved_at is not None:
        values["setup_saved_at"] = saved_at
        sets.append("#setup_saved_at = if_not_exists(#setup_saved_at, :setup_saved_at)")
    _client().update_item(
        TableName=config.TABLE, Key=FAMILY_KEY, UpdateExpression=f"SET {', '.join(sets)}",
        ExpressionAttributeNames={f"#{name}": name for name in values},
        ExpressionAttributeValues={f":{name}": value for name, value in values.items()},
    )


def create_call(call: dict, callback_of: int | None = None) -> int:
    """Insert a ringing call, using up `callback_of`'s callback. WrongState if the line is busy."""
    call_id = _next_id("call")
    item = {column: db.encode(column, value) for column, value in call.items() if value is not None}
    writes = [
        {"Put": {
            "TableName": config.TABLE, "Item": {**LINE_KEY, "call_id": call_id},
            "ConditionExpression": "attribute_not_exists(pk)",
        }},
        {"Put": {"TableName": config.TABLE, "Item": {**_key("CALL", call_id), **item, "id": call_id}}},
    ]
    if callback_of is not None:
        writes.append({"Update": {
            "TableName": config.TABLE, "Key": _key("CALL", callback_of),
            "UpdateExpression": "REMOVE callback_at",
            "ConditionExpression": "attribute_exists(callback_at)",
        }})
    try:
        _retrying(lambda: _client().transact_write_items(TransactItems=writes))
    except ClientError as error:
        failed = [code == "ConditionalCheckFailed" for code in _reasons(error)]
        if callback_of is not None and failed[2:] == [True]:
            raise WrongState(f"Call {callback_of} has no pending callback.") from error
        if failed[:1] == [True]:
            raise WrongState("A call is already in progress.") from error
        raise
    return call_id


def update_call(call_id: int, changes: dict, updated_by: str | None = None, **expected: object) -> bool:
    """Change a call only if its columns still equal `expected` (and it was last updated at or
    before `updated_by`). Whether it did. A change that ends the call frees the line with it."""
    names, values, sets, removes = {}, {}, [], []
    conditions = ["attribute_exists(pk)"]
    for column, value in changes.items():
        names[f"#{column}"] = column
        if value is None:
            removes.append(f"#{column}")
        else:
            sets.append(f"#{column} = :{column}")
            values[f":{column}"] = db.encode(column, value)
    for column, value in expected.items():
        names[f"#{column}"] = column
        conditions.append(f"#{column} = :was_{column}")
        values[f":was_{column}"] = db.encode(column, value)
    if updated_by is not None:
        names["#updated_at"] = "updated_at"
        conditions.append("#updated_at <= :updated_by")
        values[":updated_by"] = updated_by
    clauses = (("SET", sets), ("REMOVE", removes))
    update = {
        "TableName": config.TABLE, "Key": _key("CALL", call_id),
        "UpdateExpression": " ".join(f"{verb} {', '.join(parts)}" for verb, parts in clauses if parts),
        "ConditionExpression": " AND ".join(conditions),
        "ExpressionAttributeNames": names,
        **({"ExpressionAttributeValues": values} if values else {}),
    }
    try:
        if changes.get("status") in ("done", "unanswered"):
            free = {
                "TableName": config.TABLE, "Key": LINE_KEY,
                "ConditionExpression": "attribute_not_exists(pk) OR call_id = :id",
                "ExpressionAttributeValues": {":id": call_id},
            }
            _retrying(lambda: _client().transact_write_items(
                TransactItems=[{"Update": update}, {"Delete": free}]
            ))
        else:
            _retrying(lambda: _client().update_item(**update))
    except ClientError as error:
        code = error.response["Error"]["Code"]
        if code == "ConditionalCheckFailedException" or "ConditionalCheckFailed" in _reasons(error):
            return False
        raise
    return True


def get_call(call_id: int) -> dict | None:
    """Every column of one call."""
    item = _item(_key("CALL", call_id))
    return _call(item) if item else None


def open_calls() -> list[dict]:
    """The calls ringing or being talked on: at most one."""
    line = _item(LINE_KEY)
    call = get_call(int(line["call_id"])) if line else None
    return [call] if call and call["status"] in ("ringing", "active") else []


def has_call(date: str, dose_time: str) -> bool:
    """Whether a call exists for this dose on this date."""
    return any(call["date"] == date and call["dose_time"] == dose_time for call in _calls())


def calls_since(date: str) -> list[dict]:
    """Calls dated `date` or later, newest first."""
    found = [call for call in _calls() if call["date"] >= date]
    return sorted(found, key=lambda call: (call["created_at"], call["id"]), reverse=True)


def recent_calls(limit: int) -> list[dict]:
    """The latest calls, newest first."""
    return list(islice(_calls(newest_first=True), limit))


def due_callbacks(oldest: str, latest: str) -> list[dict]:
    """Calls whose callback time is between the two, earliest first."""
    found = [call for call in _calls() if oldest <= (call["callback_at"] or "") <= latest]
    return sorted(found, key=lambda call: call["callback_at"])


def add_event(event: dict) -> None:
    """Keep one timing event."""
    event_id = _next_id("event")
    item = {name: value for name, value in event.items() if value is not None}
    _client().put_item(TableName=config.TABLE, Item={**_key("EVENT", event_id), **item, "id": event_id})


def events_for(call_id: int) -> list[dict]:
    """One call's events, in order."""
    # ponytail: reads every event to find one call's; key them by call if the history grows large.
    return [event for event in _events() if event["call_id"] == call_id]


def recent_events(limit: int) -> list[dict]:
    """The latest events, newest first."""
    return list(islice(_events(newest_first=True), limit))


def recent_errors(limit: int) -> list[dict]:
    """The latest failed events, newest first."""
    return list(islice((event for event in _events(newest_first=True) if not event["ok"]), limit))


@cache
def _client():
    """The resource's client: thread-safe, and it takes and gives plain Python values."""
    return boto3.resource("dynamodb").meta.client


def _key(kind: str, row_id: int) -> dict:
    return {"pk": kind, "sk": f"{row_id:019d}"}  # 19 digits: any id the API accepts, in order


def _item(key: dict) -> dict | None:
    return _client().get_item(TableName=config.TABLE, Key=key, ConsistentRead=True).get("Item")


def _query(kind: str, newest_first: bool) -> Iterator[dict]:
    pages = _client().get_paginator("query").paginate(
        TableName=config.TABLE, KeyConditionExpression="pk = :pk",
        ExpressionAttributeValues={":pk": kind}, ConsistentRead=True,
        ScanIndexForward=not newest_first,
    )
    for page in pages:
        yield from page["Items"]


def _plain(item: dict) -> dict:
    """The row without its keys, numbers as int like SQLite's."""
    return {
        name: int(value) if isinstance(value, Decimal) else value
        for name, value in item.items() if name not in ("pk", "sk")
    }


def _call(item: dict) -> dict:
    return db.to_dict({**NULLABLE_CALL, **_plain(item)})


def _calls(newest_first: bool = False) -> Iterator[dict]:
    return map(_call, _query("CALL", newest_first))


def _events(newest_first: bool = False) -> Iterator[dict]:
    return ({"call_id": None, **_plain(item)} for item in _query("EVENT", newest_first))


def _next_id(name: str) -> int:
    """Count up atomically. A create that then fails leaves a gap."""
    updated = _retrying(lambda: _client().update_item(
        TableName=config.TABLE, Key={"pk": "COUNTER", "sk": name},
        UpdateExpression="ADD last_id :one", ExpressionAttributeValues={":one": 1},
        ReturnValues="UPDATED_NEW",
    ))
    return int(updated["Attributes"]["last_id"])


def _reasons(error: ClientError) -> list[str]:
    """Why each write of a cancelled transaction failed, in order."""
    return [reason.get("Code", "") for reason in error.response.get("CancellationReasons", [])]


def _retrying(write: Callable[[], dict]) -> dict:
    for attempt in range(1, CONFLICT_ATTEMPTS):
        try:
            return write()
        except ClientError as error:
            conflict = error.response["Error"]["Code"] == "TransactionConflictException"
            if not conflict and "TransactionConflict" not in _reasons(error):
                raise
            time.sleep(0.02 * 2 ** attempt)
    return write()
