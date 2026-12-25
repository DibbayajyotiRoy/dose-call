"""The HTTP API on Lambda, behind a Function URL."""
from mangum import Mangum

from app import calls, config, db
from app.main import app

# A Function URL takes 6 MB per request and sends files as base64 (a third bigger), so a file over
# about 4.5 MB is refused by AWS before the app sees it. Stay under that to give a readable error.
if config.SERVERLESS:
    config.MAX_UPLOAD_BYTES = 4 * 1024 * 1024

db.init()
# No lifespan: Mangum would run it on every request, and it closes "abandoned" calls (here: the one
# the session function is holding) and starts the scheduler (here: the tick function's job).
_asgi = Mangum(app, lifespan="off")


def handler(event: dict, context: object) -> dict:
    """One Function URL request."""
    if not config.PUBLIC_URL:  # this function's own URL, which its environment cannot hold
        config.PUBLIC_URL = f"https://{event['requestContext']['domainName']}"
    response = _asgi(event, context)
    calls.drain()  # Lambda freezes on return: let background work (transcript translation) finish
    return response
