"""The store on one DynamoDB table (string keys pk and sk, no indexes).

An account's rows carry its id in pk: "FAMILY#<account>" the family and medicines, "CALL#<account>"
and "EVENT#<account>" one item per row with the id zero-padded in sk, "COUNTER#<account>" the last id
of each, "LINE#<account>" present only while a call is ringing or active. Records outside any
account are pk=kind, sk=key (app.accounts, app.limits, app.usage); "COUNT" holds the limit counters.
JSON columns are JSON strings, as in SQLite, so a transcript compares exactly. A None is left out.
"""
import json
import time
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from decimal import Decimal
from functools import cache
from itertools import islice, takewhile

import boto3
from botocore.exceptions import ClientError

from app import config, db
from app.store import WrongState, account_id

FAMILY = {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": "", "setup_saved_at": None,
          "child_phone": "", "relation": ""}
NULLABLE_CALL = dict.fromkeys(
    ("outcome", "message", "callback_at", "attempt_id", "webhook_token", "number_hash", "interaction_id",
     "answered_at", "mood", "intent", "urgent")
)
RECENT_PAGE = 25  # the scheduler reads only the newest calls, this many at a time
CONFLICT_ATTEMPTS = 5  # a write that collided with another Lambda's transaction is tried again


def get_family() -> dict:
    """parent_name, child_name, lang, phone, setup_saved_at, child_phone, relation."""
    item = _item(_family_key()) or {}
    return {name: item.get(name, default) for name, default in FAMILY.items()}


def get_medicines() -> list[dict]:
    """The medicines in the order they were saved."""
    return json.loads((_item(_family_key()) or {}).get("medicines", "[]"))


def save_setup(family: dict, medicines: list[dict], saved_at: str | None) -> None:
    """Replace the family and medicines. The first `saved_at` given is the one kept."""
    values = {**family, "medicines": json.dumps(medicines)}
    sets = [f"#{name} = :{name}" for name in values]
    if saved_at is not None:
        values["setup_saved_at"] = saved_at
        sets.append("#setup_saved_at = if_not_exists(#setup_saved_at, :setup_saved_at)")
    _client().update_item(
        TableName=config.TABLE, Key=_family_key(), UpdateExpression=f"SET {', '.join(sets)}",
        ExpressionAttributeNames={f"#{name}": name for name in values},
        ExpressionAttributeValues={f":{name}": value for name, value in values.items()},
    )


def create_call(call: dict, callback_of: int | None = None) -> int:
    """Insert a ringing call, using up `callback_of`'s callback. WrongState if the line is busy."""
    call_id = _next_id("call")
    item = {column: db.encode(column, value) for column, value in call.items() if value is not None}
    writes = [
        {"Put": {
            "TableName": config.TABLE, "Item": {**_line_key(), "call_id": call_id},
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
        if value is None:
            conditions.append(f"attribute_not_exists(#{column})")
            continue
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
                "TableName": config.TABLE, "Key": _line_key(),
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
    line = _item(_line_key())
    call = get_call(int(line["call_id"])) if line else None
    return [call] if call and call["status"] in ("ringing", "active") else []


def has_call(date: str, dose_time: str) -> bool:
    """Whether a call exists for this dose on this date."""
    return any(call["date"] == date and call["dose_time"] == dose_time for call in _calls_from(date))


def calls_since(date: str) -> list[dict]:
    """Calls dated `date` or later, newest first."""
    found = [call for call in _calls() if call["date"] >= date]
    return sorted(found, key=lambda call: (call["created_at"], call["id"]), reverse=True)


def recent_calls(limit: int) -> list[dict]:
    """The latest calls, newest first."""
    return list(islice(_calls(newest_first=True), limit))


def due_callbacks(oldest: str, latest: str) -> list[dict]:
    """Calls whose callback time is between the two, earliest first."""
    # a callback is at most hours after its call was made: a day's margin is plenty
    since = (date.fromisoformat(oldest[:10]) - timedelta(days=1)).isoformat()
    found = [call for call in _calls_from(since) if oldest <= (call["callback_at"] or "") <= latest]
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


def delete_data(keep_ids: bool = False) -> None:
    """Everything the current space saved and every call made for it. `keep_ids` keeps the id
    counters, so that whoever uses the space next never gets an old call's id."""
    keys = [_family_key(), _line_key()]
    if not keep_ids:
        keys += [{"pk": _pk("COUNTER"), "sk": name} for name in ("call", "event")]
    for kind in ("CALL", "EVENT"):
        keys += [{"pk": item["pk"], "sk": item["sk"]} for item in _query(_pk(kind))]
    for key in keys:
        _client().delete_item(TableName=config.TABLE, Key=key)


# --- records: rows outside any account, found by (kind, key) ---------------------------------

def add_record(kind: str, key: str, data: dict) -> bool:
    """Insert unless it is there already. Whether it did."""
    try:
        _retrying(lambda: _client().put_item(
            TableName=config.TABLE, Item={**data, "pk": kind, "sk": key},
            ConditionExpression="attribute_not_exists(pk)",
        ))
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
    return True


def get_record(kind: str, key: str) -> dict | None:
    item = _item({"pk": kind, "sk": key})
    return _plain(item) if item else None


def update_record(kind: str, key: str, changes: dict) -> None:
    """Set fields of a record that exists."""
    try:
        _retrying(lambda: _client().update_item(
            TableName=config.TABLE, Key={"pk": kind, "sk": key},
            UpdateExpression="SET " + ", ".join(f"#{name} = :{name}" for name in changes),
            ConditionExpression="attribute_exists(pk)",
            ExpressionAttributeNames={f"#{name}": name for name in changes},
            ExpressionAttributeValues={f":{name}": value for name, value in changes.items()},
        ))
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def swap_record(kind: str, key: str, name: str, was: object, value: object) -> bool:
    """Set one field only if it still equals `was` (None: is not there). Whether it did."""
    try:
        _retrying(lambda: _client().update_item(
            TableName=config.TABLE, Key={"pk": kind, "sk": key},
            UpdateExpression="SET #name = :value",
            ConditionExpression="attribute_exists(pk) AND "
            + ("attribute_not_exists(#name)" if was is None else "#name = :was"),
            ExpressionAttributeNames={"#name": name},
            ExpressionAttributeValues={":value": value, **({} if was is None else {":was": was})},
        ))
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return False
    return True


def delete_record(kind: str, key: str) -> None:
    _client().delete_item(TableName=config.TABLE, Key={"pk": kind, "sk": key})


def records(kind: str, since: str = "") -> list[tuple[str, dict]]:
    """Every (key, data) of a kind from key `since` on, in key order."""
    return [(item["sk"], _plain(item)) for item in _query(kind, since=since)]


def take(counters: list[tuple[str, int]]) -> int | None:
    """Add one to every (key, limit) counter, or to none: the index of the first one full."""
    for index, (_, limit) in enumerate(counters):
        if limit < 1:
            return index
    writes = [{"Update": {
        "TableName": config.TABLE, "Key": {"pk": "COUNT", "sk": key},
        "UpdateExpression": "ADD n :one",
        "ConditionExpression": "attribute_not_exists(n) OR n < :limit",
        "ExpressionAttributeValues": {":one": 1, ":limit": limit},
    }} for key, limit in counters]
    try:
        _retrying(lambda: _client().transact_write_items(TransactItems=writes))
    except ClientError as error:
        failed = [code == "ConditionalCheckFailed" for code in _reasons(error)]
        if any(failed):
            return failed.index(True)
        raise
    return None


def give_back(keys: list[str]) -> None:
    """Undo `take` for something that did not happen."""
    for key in keys:
        _retrying(lambda: _client().update_item(
            TableName=config.TABLE, Key={"pk": "COUNT", "sk": key},
            UpdateExpression="ADD n :less", ExpressionAttributeValues={":less": -1},
        ))


def count(key: str) -> int:
    return int((_item({"pk": "COUNT", "sk": key}) or {}).get("n", 0))


@cache
def _client():
    """The resource's client: thread-safe, and it takes and gives plain Python values."""
    return boto3.resource("dynamodb").meta.client


def _pk(kind: str) -> str:
    return f"{kind}#{account_id()}"


def _key(kind: str, row_id: int) -> dict:
    return {"pk": _pk(kind), "sk": f"{row_id:019d}"}  # 19 digits: any id the API accepts, in order


def _family_key() -> dict:
    return {"pk": _pk("FAMILY"), "sk": "FAMILY"}


def _line_key() -> dict:
    return {"pk": _pk("LINE"), "sk": "LINE"}


def _item(key: dict) -> dict | None:
    return _client().get_item(TableName=config.TABLE, Key=key, ConsistentRead=True).get("Item")


def _query(pk: str, newest_first: bool = False, since: str = "", page: int = 0) -> Iterator[dict]:
    pages = _client().get_paginator("query").paginate(
        TableName=config.TABLE, ConsistentRead=True, ScanIndexForward=not newest_first,
        KeyConditionExpression="pk = :pk AND sk >= :since" if since else "pk = :pk",
        ExpressionAttributeValues={":pk": pk, **({":since": since} if since else {})},
        **({"PaginationConfig": {"PageSize": page}} if page else {}),
    )
    for found in pages:
        yield from found["Items"]


def _plain(item: dict) -> dict:
    """The row without its keys, numbers as int like SQLite's."""
    return {
        name: int(value) if isinstance(value, Decimal) else value
        for name, value in item.items() if name not in ("pk", "sk")
    }


def _call(item: dict) -> dict:
    return db.to_dict({**NULLABLE_CALL, **_plain(item)})


def _calls(newest_first: bool = False, page: int = 0) -> Iterator[dict]:
    return map(_call, _query(_pk("CALL"), newest_first, page=page))


def _calls_from(day: str) -> Iterator[dict]:
    """Calls made on `day` or later, newest first, reading no further back than that."""
    return takewhile(
        lambda call: call["created_at"][:10] >= day, _calls(newest_first=True, page=RECENT_PAGE)
    )


def _events(newest_first: bool = False) -> Iterator[dict]:
    return ({"call_id": None, **_plain(item)} for item in _query(_pk("EVENT"), newest_first))


def _next_id(name: str) -> int:
    """Count up atomically. A create that then fails leaves a gap."""
    updated = _retrying(lambda: _client().update_item(
        TableName=config.TABLE, Key={"pk": _pk("COUNTER"), "sk": name},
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
