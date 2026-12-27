"""Routes for accounts and for the owner's usage page."""
import hmac
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app import accounts, calls, config, guest, limits, usage

router = APIRouter(prefix="/api")

Text = Annotated[str, Field(max_length=200)]


class Credentials(BaseModel):
    username: Text
    password: Text
    source: Text = Field("", alias="from")  # ?from= in the link that brought them
    tz: Text = ""


class Visitor(BaseModel):
    source: Text = Field("", alias="from")
    tz: Text = ""


class Password(BaseModel):
    password: Text


@router.post("/accounts", status_code=201)
def sign_up(body: Credentials, request: Request) -> dict:
    address = request.client.host if request.client else ""  # never X-Forwarded-For
    token, username = accounts.sign_up(
        body.username, body.password, address, body.tz,
        request.headers.get("user-agent", ""), body.source,
    )
    return {"token": token, "username": username}


@router.post("/guest", status_code=201)
def try_sample(body: Visitor, request: Request) -> dict:
    address = request.client.host if request.client else ""  # never X-Forwarded-For
    token, username = guest.create(address, body.tz, request.headers.get("user-agent", ""), body.source)
    return {"token": token, "username": username}


@router.post("/login")
def log_in(body: Credentials, request: Request) -> dict:
    token, username = accounts.log_in(
        body.username, body.password, body.tz, request.headers.get("user-agent", ""), body.source
    )
    return {"token": token, "username": username}


@router.post("/logout")
def log_out(request: Request) -> dict:
    accounts.log_out(request.headers.get("authorization", "").removeprefix("Bearer "))
    return {"ok": True}


@router.get("/me")
def me() -> dict:
    return {
        "username": accounts.profile()["username"],
        "guest": limits.is_guest(),
        "phone_calls_left_today": limits.phone_calls_left(calls.family()["phone"]),
    }


@router.delete("/me")
def delete_me(body: Password) -> dict:
    accounts.delete(body.password)
    return {"ok": True}


@router.get("/agent-key")
def agent_key() -> dict:
    return {"created_at": accounts.agent_key_made()}


@router.post("/agent-key", status_code=201)
def make_agent_key() -> dict:
    key, made = accounts.new_agent_key()
    return {"key": key, "created_at": made}


@router.delete("/agent-key")
def drop_agent_key() -> dict:
    accounts.drop_agent_key()
    return {"ok": True}


@router.get("/admin/usage")
def admin_usage(
    days: Annotated[int, Query(ge=1, le=30)] = 7, x_admin_key: Annotated[str, Header()] = ""
) -> dict:
    if not config.ADMIN_KEY:
        raise HTTPException(404, "Not found.")
    if not hmac.compare_digest(x_admin_key.encode(), config.ADMIN_KEY.encode()):
        raise HTTPException(403, "That key is not right.")
    return usage.report(days)
