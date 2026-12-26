"""Every log line made while handling a call starts "[call N]", and no URL secret is printed."""
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_call: ContextVar[int | None] = ContextVar("call_id", default=None)
_SECRET = re.compile(r"([?&](?:token|key)=)[^&\s\"']+")  # webhook token, session token in a WebSocket URL
_factory = logging.getLogRecordFactory()


@contextmanager
def about(call_id: int) -> Iterator[None]:
    """Mark what is logged inside as this call's, including from tasks and to_thread started here."""
    token = _call.set(call_id)
    try:
        yield
    finally:
        _call.reset(token)


def _record(*args: object, **kwargs: object) -> logging.LogRecord:
    record = _factory(*args, **kwargs)
    if isinstance(record.args, tuple):  # uvicorn logs request paths with their query strings
        record.args = tuple(
            _SECRET.sub(r"\1***", arg) if isinstance(arg, str) else arg for arg in record.args
        )
    call_id = _call.get()
    if call_id is not None:
        record.msg = f"[call {call_id}] {record.msg}"
    return record


logging.setLogRecordFactory(_record)
