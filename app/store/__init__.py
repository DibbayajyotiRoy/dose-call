"""Where rows are kept: SQLite (the default) or DynamoDB (serverless hosting), as config.STORE says.

Both modules have the same functions and return the same plain dicts.
"""
from importlib import import_module
from types import ModuleType

from app import config

BACKENDS = {"sqlite": "app.store.sqlite", "dynamodb": "app.store.dynamo"}


class WrongState(ValueError):
    """The call (or the line) is not in a state that allows this."""


def current() -> ModuleType:
    """The configured backend. Imported on first use, so a laptop never loads boto3."""
    return import_module(BACKENDS[config.STORE])
