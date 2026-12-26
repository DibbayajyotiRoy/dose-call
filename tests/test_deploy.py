"""What deploy.sh sends to CloudFormation: a parameter left out keeps the stack's value."""
import importlib.util

import pytest

from app import config

spec = importlib.util.spec_from_file_location("deploy_parameters", config.ROOT / "deploy" / "parameters.py")
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)

ALWAYS = {"WebOrigin", "EventsKeyExpires"}


def run(tmp_path, exists, env=None, credentials=None, dotenv=None):
    for name, text in (("credentials", credentials), (".env", dotenv)):
        if text is not None:
            (tmp_path / name).write_text(text)
    env = {"WEB_URL": "https://web.example", **(env or {})}
    return deploy.parameters(env, exists, tmp_path / "credentials", tmp_path / ".env")


def test_existing_stack_keeps_what_is_not_supplied(tmp_path):
    """CI: no key, admin key or phone settings. Sending "" would switch phone calls off."""
    assert set(run(tmp_path, exists=True)) == ALWAYS


def test_empty_phone_settings_are_not_supplied(tmp_path):
    values = run(tmp_path, exists=True, dotenv="DOSE_CALL_VA_API_KEY=\nDOSE_CALL_VA_ORG_ID=\n")
    assert set(values) == ALWAYS


def test_supplied_values_are_sent(tmp_path):
    values = run(
        tmp_path,
        exists=True,
        env={"DOSE_CALL_ADMIN_KEY": "chosen-key", "DOSE_CALL_VA_APP_ID": "from-env"},
        credentials="api_key = from-file\n",
        dotenv="DOSE_CALL_VA_APP_ID=from-dotenv\nDOSE_CALL_VA_ORG_ID='org'\nDOSE_CALL_VA_AGENT_NUMBER=none\n",
    )
    assert values["SarvamApiKey"] == "from-file"
    assert values["AdminKey"] == "chosen-key"
    assert (values["VaAppId"], values["VaOrgId"], values["VaAgentNumber"]) == ("from-env", "org", "")
    assert "VaApiKey" not in values


def test_first_deploy_needs_a_key(tmp_path):
    with pytest.raises(SystemExit, match="No Sarvam key"):
        run(tmp_path, exists=False)
    assert set(run(tmp_path, exists=False, env={"SARVAM_API_KEY": "k"})) == ALWAYS | {"SarvamApiKey"}


def test_the_admin_key_can_come_from_dotenv_or_be_cleared(tmp_path):
    assert run(tmp_path, exists=True, dotenv="DOSE_CALL_ADMIN_KEY=k\n")["AdminKey"] == "k"
    assert run(tmp_path, exists=True, env={"DOSE_CALL_ADMIN_KEY": "none"})["AdminKey"] == ""
