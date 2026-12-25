"""App wiring: logging, startup, error mapping, the built frontend."""
import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from app import api, calls, config, db, sarvam, scheduler

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

# Only errors raised on purpose. Anything else is a bug: 500, details in the log only.
ERROR_STATUS = {
    sarvam.SarvamError: 502, calls.Forbidden: 403,
    calls.UnknownCall: 404, calls.WrongState: 409,
}
NOT_BUILT = "<!doctype html><title>Dose Call</title><p>Run <code>./run.sh</code> to build the app."


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Prepare the database and run the scheduler while the app is up."""
    db.init()
    calls.close_abandoned()
    if not config.has_sarvam_key():
        log.warning("No Sarvam API key: set SARVAM_API_KEY or ~/.sarvam/credentials. Calls will fail.")
    task = asyncio.create_task(scheduler.run())
    yield
    task.cancel()


app = FastAPI(title="Dose Call", lifespan=lifespan)
app.include_router(api.router)
if config.SERVERLESS:  # only there: it starts the Lambda that holds a call, and needs boto3
    from app import live_start

    app.include_router(live_start.router)


OPEN_PATHS = {"/api/health", "/api/phone/webhook"}  # the webhook checks its own per-call token


class Passcode:
    """With DOSE_CALL_PASSCODE set, /api needs it: header X-Passcode, or ?key= (a WebSocket)."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        guarded = (
            config.PASSCODE and scope["type"] in ("http", "websocket")
            and path.startswith("/api/") and path not in OPEN_PATHS
            and scope.get("method") != "OPTIONS"  # a browser's preflight carries no headers
        )
        if not guarded or hmac.compare_digest(_passcode(scope).encode(), config.PASSCODE.encode()):
            return await self.inner(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 4401})
        await JSONResponse({"detail": "Passcode needed."}, 401)(scope, receive, send)


def _passcode(scope) -> str:
    header = dict(scope.get("headers") or []).get(b"x-passcode", b"").decode("latin-1")
    return header or parse_qs(scope.get("query_string", b"").decode()).get("key", [""])[0]


app.add_middleware(Passcode)
if config.WEB_ORIGIN:  # added last so it wraps the passcode check: a 401 still carries CORS headers
    app.add_middleware(
        CORSMiddleware, allow_origins=[config.WEB_ORIGIN], allow_methods=["*"], allow_headers=["*"]
    )


def _error_handler(status: int):
    def handle(request: Request, error: Exception) -> JSONResponse:
        log.warning("%s %s -> %s: %s", request.method, request.url.path, status, error)
        return JSONResponse({"detail": str(error)}, status)

    return handle


for error_type, status_code in ERROR_STATUS.items():
    app.add_exception_handler(error_type, _error_handler(status_code))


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
    if path == "api" or path.startswith("api/"):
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
