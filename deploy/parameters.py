"""Write the stack's parameter overrides for deploy.sh: `parameters.py OUT.json [STACK_STATUS]`.

A parameter left out of the overrides keeps the value the stack already has (`aws cloudformation
deploy` sends UsePreviousValue), so a machine without the secrets, such as CI, changes none of them.
STACK_STATUS is empty on a first deploy.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

PHONE = ("ApiKey", "OrgId", "WorkspaceId", "AppId", "AppVersion", "ConnectionId", "AgentNumber")


def read_env_file(path: Path) -> dict:
    if not path.is_file():
        return {}
    lines = (line.partition("=") for line in path.read_text().splitlines())
    return {k.strip(): v.strip().strip("\"'") for k, sep, v in lines if sep and not k.startswith("#")}


def parameters(env: dict, exists: bool, credentials: Path, dotenv: Path) -> dict:
    values = {"WebOrigin": env["WEB_URL"], "EventsKeyExpires": int(time.time()) + 364 * 24 * 3600}

    key = env.get("SARVAM_API_KEY", "").strip() or read_env_file(credentials).get("api_key", "")
    if key:
        values["SarvamApiKey"] = key
    elif not exists:
        sys.exit("No Sarvam key: set SARVAM_API_KEY or ~/.sarvam/credentials.")

    # The admin key and phone settings: the environment, else .env. Empty is "not supplied"; "none" clears one.
    local = read_env_file(dotenv)
    admin = env.get("DOSE_CALL_ADMIN_KEY") or local.get("DOSE_CALL_ADMIN_KEY", "")
    if admin:  # the owner's usage page, off while empty
        values["AdminKey"] = "" if admin == "none" else admin
    for name in PHONE:
        setting = "DOSE_CALL_VA_" + re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()
        value = env.get(setting) or local.get(setting, "")
        if value:
            values["Va" + name] = "" if value == "none" else value
    return values


if __name__ == "__main__":
    out, status = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    values = parameters(
        dict(os.environ), bool(status), Path.home() / ".sarvam" / "credentials", Path(".env")
    )
    Path(out).write_text(json.dumps([f"{name}={value}" for name, value in values.items()]))
