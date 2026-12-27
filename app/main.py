"""App wiring: logging, sign-in, startup, error mapping, the built frontend."""
import asyncio
import logging
from contextlib import asynccontextmanager
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from app import accounts, accounts_api, api, calls, config, db, limits, mcp, phone, sarvam, scheduler, store

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

# Only errors raised on purpose. Anything else is a bug: 500, details in the log only.
ERROR_STATUS = {
    sarvam.SarvamError: 502, calls.Forbidden: 403,
    calls.UnknownCall: 404, calls.WrongState: 409, limits.Limited: 429,
    phone.RecordingError: 502,
}
NOT_BUILT = "<!doctype html><title>Dose Call</title><p>Run <code>./run.sh</code> to build the app."
BAD_KEY = "That key is not right. Make a new one in Dose Call: account menu, Connect your AI agent."


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Prepare the database and run the scheduler while the app is up."""
    db.init()
    accounts.each(calls.close_abandoned)
    if not config.has_sarvam_key():
        log.warning("No Sarvam API key: set SARVAM_API_KEY or ~/.sarvam/credentials. Calls will fail.")
    task = asyncio.create_task(scheduler.run())
    yield
    task.cancel()


# the hosted server publishes no map of itself
HIDDEN = {"docs_url": None, "redoc_url": None, "openapi_url": None} if config.SERVERLESS else {}
app = FastAPI(title="Dose Call", lifespan=lifespan, **HIDDEN)
app.include_router(api.router)
app.include_router(accounts_api.router)
app.include_router(mcp.router)
if config.SERVERLESS:  # only there: it starts the Lambda that holds a call, and needs boto3
    from app import live_start

    app.include_router(live_start.router)


OPEN_PATHS = {  # everything else under /api needs a session
    "/api/health", "/api/languages", "/api/accounts", "/api/login", "/api/guest",
    "/api/phone/webhook",  # checks its own per-call token
    "/api/phone/answered",  # checks its own per-call signature
    "/api/admin/usage",  # checks its own key
}


class SignIn:
    """/api needs `Authorization: Bearer <token>`, or ?token= (a WebSocket). Sets the space: the
    account's person named by ?person=, else its first. Nothing else reads that to choose rows.

    POST /mcp needs a personal agent key instead; neither works in the other's place.
    """

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.inner(scope, receive, send)
        path, account = scope.get("path", ""), None
        agent = path == "/mcp" and scope.get("method") == "POST"
        # a browser's preflight carries no headers
        api_path = path.startswith("/api/") and path not in OPEN_PATHS and scope.get("method") != "OPTIONS"
        if agent or api_path:
            try:
                if agent:  # its tools choose the person themselves
                    account = await asyncio.to_thread(accounts.resolve_agent_key, _token(scope))
                else:
                    account = await asyncio.to_thread(accounts.resolve, _token(scope), _person(scope))
            except accounts.Refused as error:
                if scope["type"] == "websocket":
                    return await send({"type": "websocket.close", "code": 4000 + error.status})
                return await JSONResponse({"detail": str(error)}, error.status)(scope, receive, send)
            if account is None:
                if scope["type"] == "websocket":
                    return await send({"type": "websocket.close", "code": 4401})
                detail = BAD_KEY if agent else "Please sign in."
                return await JSONResponse({"detail": detail}, 401)(scope, receive, send)
        with store.as_account(account):
            await self.inner(scope, receive, send)


def _token(scope) -> str:
    header = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
    if header.startswith("Bearer "):
        return header.removeprefix("Bearer ")
    if scope["type"] != "websocket":  # a browser cannot give a WebSocket a header
        return ""
    return _query(scope).get("token", [""])[0]


def _person(scope) -> str:
    person = _query(scope).get("person", [""])[-1]  # the last one, as FastAPI reads it
    # "new" is only for saving a setup, which then makes the person (app.api.put_setup)
    saving = scope.get("method") == "PUT" and scope.get("path") == "/api/setup"
    return "" if person == "new" and saving else person


def _query(scope) -> dict[str, list[str]]:
    return parse_qs(scope.get("query_string", b"").decode("latin-1"))


app.add_middleware(SignIn)
if config.WEB_ORIGIN:  # added last so it wraps the sign-in check: a 401 still carries CORS headers
    app.add_middleware(
        CORSMiddleware, allow_origins=[config.WEB_ORIGIN], allow_methods=["*"], allow_headers=["*"],
        expose_headers=["X-Parts"],
    )


def _error_handler(status: int):
    def handle(request: Request, error: Exception) -> JSONResponse:
        log.warning("%s %s -> %s: %s", request.method, request.url.path, status, error)
        return JSONResponse({"detail": str(error)}, status)

    return handle


for error_type, status_code in ERROR_STATUS.items():
    app.add_exception_handler(error_type, _error_handler(status_code))


@app.exception_handler(accounts.Refused)
def refused(request: Request, error: accounts.Refused) -> JSONResponse:
    return _error_handler(error.status)(request, error)


@app.exception_handler(Exception)
def unexpected(request: Request, error: Exception) -> JSONResponse:
    """A bug: log it in full, tell the user nothing internal."""
    log.error("%s %s -> 500", request.method, request.url.path, exc_info=error)
    return JSONResponse({"detail": "Something went wrong on our side."}, 500)


@app.exception_handler(RequestValidationError)
def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """Validation errors as one readable line, which the pages show as is."""
    detail = "; ".join(
        f"{'.'.join(str(part) for part in e['loc'][1:])}: {e['msg']}" for e in error.errors()
    )
    log.warning("%s %s -> 422: %s", request.method, request.url.path, detail)
    return JSONResponse({"detail": detail}, 422)


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str) -> Response:
    """A file from web/dist, else the single-page app (it routes /, /parent and /debug itself)."""
    # MCP clients look under .well-known for sign-in settings: there are none, and HTML confuses them
    if path == "api" or path.startswith("api/") or ".well-known" in path.split("/"):
        raise HTTPException(404, "Not found.")
    dist = config.WEB_DIST.resolve()
    if not (dist / "index.html").is_file():
        return HTMLResponse(NOT_BUILT)
    file = (dist / path).resolve()
    if file.is_file() and file.is_relative_to(dist):
        return FileResponse(file)
    if path.startswith("assets/"):  # a stale build must not get HTML where it asked for a script
        raise HTTPException(404, "Not found.")
    return FileResponse(dist / "index.html")
