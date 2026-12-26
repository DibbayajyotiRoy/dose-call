"""Where rows are kept: SQLite (the default) or DynamoDB (serverless hosting), as config.STORE says.

Both modules have the same functions and return the same plain dicts. Family, medicines, calls and
events belong to the current account (`as_account`); records (accounts, sessions, limits) do not.
"""
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from importlib import import_module
from types import ModuleType

from app import config

BACKENDS = {"sqlite": "app.store.sqlite", "dynamodb": "app.store.dynamo"}


class WrongState(ValueError):
    """The call (or the line) is not in a state that allows this."""


class NoAccount(RuntimeError):
    """An account's rows were asked for outside any account: a bug, never a shared space."""


_account: ContextVar[str | None] = ContextVar("account", default=None)


def account_id() -> str:
    """The account being served."""
    account = _account.get()
    if not account:
        raise NoAccount("No current account.")
    return account


@contextmanager
def as_account(account: str | None) -> Iterator[None]:
    """Serve `account` (None: nobody) inside, including threads and tasks started with this context."""
    token = _account.set(account)
    try:
        yield
    finally:
        _account.reset(token)


def current() -> ModuleType:
    """The configured backend. Imported on first use, so a laptop never loads boto3."""
    return import_module(BACKENDS[config.STORE])
