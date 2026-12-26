"""The Lambda entry points, with no AWS calls."""
import base64
import os
import subprocess
import sys

from app import calls, config, phone, sarvam, store
from tests.conftest import ACCOUNT, AUTH, faked

MEDICINE = {"name": "Amlodipine", "dose": "5 mg", "purpose": "bp", "times": ["08:00"], "notes": ""}


def _request(method, path, body=b"", content_type=None):
    """A Function URL event (payload format 2.0); it sends a binary body as base64."""
    return {
        "version": "2.0",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"authorization": AUTH["Authorization"]} | ({"content-type": content_type} if content_type else {}),
        "requestContext": {
            "domainName": "abc.lambda-url.ap-south-1.on.aws",
            "http": {"method": method, "path": path, "sourceIp": "1.2.3.4"},
        },
        "body": base64.b64encode(body).decode(),
        "isBase64Encoded": True,
    }


def test_api_handler_takes_a_photo_upload(monkeypatch):
    from app.aws import api

    monkeypatch.setattr(config, "PUBLIC_URL", "")
    photo = bytes(range(256)) * 100
    seen = {}
    monkeypatch.setattr(sarvam, "extract_prescription", lambda data, name: seen.update(data=data) or [])
    body = (
        b'--x\r\nContent-Disposition: form-data; name="file"; filename="p.jpg"\r\n'
        b"Content-Type: image/jpeg\r\n\r\n" + photo + b"\r\n--x--\r\n"
    )
    response = api.handler(
        _request("POST", "/api/prescription", body, "multipart/form-data; boundary=x"), None
    )
    assert response["statusCode"] == 200
    assert seen["data"] == photo
    assert config.PUBLIC_URL == "https://abc.lambda-url.ap-south-1.on.aws"


def test_tick_handler_rings_what_is_due_then_waits_for_background_work(monkeypatch, clock):
    from app.aws import tick

    did = []
    faked(monkeypatch, calls, "drain", lambda: did.append([call["dose_time"] for call in calls.week()]))
    family = {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": ""}
    store.current().save_setup(family, [MEDICINE], "2026-03-10 07:00:00")
    tick.handler({}, None)
    assert did == [["08:00"]]  # drained once, after the call was made


def test_api_handler_waits_for_background_work(monkeypatch):
    from app.aws import api

    did = []
    faked(monkeypatch, calls, "drain", lambda: did.append(True))
    assert api.handler(_request("GET", "/api/health"), None)["statusCode"] == 200
    assert did == [True]  # without it Lambda freezes before the transcript is translated


def test_on_lambda_the_app_can_start_sessions(tmp_path):
    """A new interpreter: what Lambda's environment switches on is decided at import."""
    check = "from app.aws import api; assert '/api/calls/{call_id}/live-start' in api.app.openapi()['paths']"
    env = {**os.environ, "AWS_LAMBDA_FUNCTION_NAME": "x", "DOSE_CALL_DB": str(tmp_path / "x.db")}
    subprocess.run([sys.executable, "-c", check], env=env, cwd=config.ROOT, check=True)


def test_api_handler_sends_audio_as_binary(monkeypatch):
    from app.aws import api

    family = {"parent_name": "Ma", "child_name": "", "lang": "hi-IN", "phone": ""}
    store.current().save_setup(family, [MEDICINE], None)
    wav = b"RIFF" + bytes(range(256))
    monkeypatch.setattr(calls, "recording_of", lambda call_id: "i")
    monkeypatch.setattr(phone, "recording", lambda interaction: wav)
    response = api.handler(_request("GET", "/api/calls/1/recording"), None)
    assert response["isBase64Encoded"] is True
    assert base64.b64decode(response["body"]) == wav
    assert response["headers"]["x-parts"] == "1"


HOSTED = """
from fastapi.testclient import TestClient
from app import db, store
from app.aws import api
from tests.conftest import AUTH, add_account
add_account()
client = TestClient(api.app)
origin = {"Origin": "https://web.example"}
for method in ("PUT", "DELETE"):
    preflight = client.options("/api/me", headers=origin | {
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "authorization,content-type,x-admin-key",
    })
    assert preflight.status_code == 200, preflight.text
    assert method in preflight.headers["access-control-allow-methods"]
    allowed = preflight.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed and "x-admin-key" in allowed
for method, path in (("GET", "/api/setup"), ("POST", "/api/calls/1/live-start")):
    refused = client.request(method, path, headers=origin)
    assert refused.status_code == 401, (path, refused.status_code)
    assert refused.headers["access-control-allow-origin"] == "https://web.example", "401 without CORS"
got = client.get("/api/setup", headers=origin | AUTH)
assert got.status_code == 200
assert got.headers["access-control-expose-headers"] == "X-Parts"
for path in ("/openapi.json", "/docs"):
    assert "openapi" not in client.get(path).text and "swagger" not in client.get(path).text
"""


def test_on_lambda_the_web_app_can_reach_a_guarded_api(tmp_path):
    """CORS and sign-in are wired at import, in this order: a browser must be able to read a 401."""
    env = {
        **os.environ, "AWS_LAMBDA_FUNCTION_NAME": "x", "DOSE_CALL_DB": str(tmp_path / "x.db"),
        "DOSE_CALL_STORE": "sqlite", "DOSE_CALL_WEB_ORIGIN": "https://web.example/",
    }
    subprocess.run([sys.executable, "-c", HOSTED], env=env, cwd=config.ROOT, check=True)
