"""Where rows are kept: SQLite (the default) or DynamoDB (serverless hosting), as config.STORE says.

Both modules have the same functions and return the same plain dicts. Family, medicines, calls and
events belong to the current space (`as_account`): one person of an account. Records (accounts,
sessions, limits) do not. The first person's space id is the account id, the others' "<account>-<n>".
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
    """The space being served: one person's rows."""
    account = _account.get()
    if not account:
        raise NoAccount("No current account.")
    return account


def owner_id() -> str:
    """The account that space belongs to: sign-in, keys, usage and limits are its."""
    return account_id().partition("-")[0]


def person_id() -> str:
    """Which of the account's people is being served: "1" to "5"."""
    return account_id().partition("-")[2] or "1"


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
