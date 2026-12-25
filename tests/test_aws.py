"""The Lambda entry points, with no AWS calls."""
import base64
import os
import subprocess
import sys

from app import config, sarvam


def _request(method, path, body=b"", content_type=None):
    """A Function URL event (payload format 2.0); it sends a binary body as base64."""
    return {
        "version": "2.0",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"content-type": content_type} if content_type else {},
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
    monkeypatch.setattr(config, "PASSCODE", "")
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


def test_tick_handler_ticks(clock):
    from app.aws import tick

    assert tick.handler({}, None) is None


def test_on_lambda_the_app_can_start_sessions(tmp_path):
    """A new interpreter: what Lambda's environment switches on is decided at import."""
    check = "from app.aws import api; assert '/api/calls/{call_id}/live-start' in api.app.openapi()['paths']"
    env = {**os.environ, "AWS_LAMBDA_FUNCTION_NAME": "x", "DOSE_CALL_DB": str(tmp_path / "x.db")}
    subprocess.run([sys.executable, "-c", check], env=env, cwd=config.ROOT, check=True)
