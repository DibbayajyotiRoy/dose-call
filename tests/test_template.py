"""The CloudFormation template against what the app reads. Nothing here talks to AWS."""
import re

from app import config

TEMPLATE = (config.ROOT / "deploy" / "template.yaml").read_text()
PARAMETERS_PY = (config.ROOT / "deploy" / "parameters.py").read_text()
READ_BY_APP = set(re.findall(r'"(DOSE_CALL_[A-Z_]+)"', (config.ROOT / "app" / "config.py").read_text()))
# the phone settings the app needs, as the template names their parameters: VA_ORG_ID -> VaOrgId
PHONE = {
    name: name.removeprefix("DOSE_CALL_").title().replace("_", "")
    for name in READ_BY_APP if name.startswith("DOSE_CALL_VA_")
}


def _function(name: str) -> str:
    return TEMPLATE.split(f"\n  {name}:\n", 1)[1].split("\n\n", 1)[0]


def test_the_functions_get_variables_the_app_reads():
    for name in ("SessionFunction", "ApiFunction", "TickFunction"):
        given = set(re.findall(r"^          (DOSE_CALL_\w+):", _function(name), re.MULTILINE))
        assert given <= READ_BY_APP, f"{name}: {given - READ_BY_APP} is read by nothing"
        assert {"DOSE_CALL_STORE", "DOSE_CALL_TABLE", "DOSE_CALL_TZ"} <= given, name


def test_every_phone_setting_reaches_the_two_functions_that_ring():
    assert PHONE
    for name in ("ApiFunction", "TickFunction"):
        assert dict(re.findall(r"(DOSE_CALL_VA_\w+): !Ref (Va\w+)", _function(name))) == PHONE, name
    sent = re.search(r"PHONE = \((.*?)\)", PARAMETERS_PY, re.DOTALL).group(1)
    assert {"Va" + name for name in re.findall(r'"(\w+)"', sent)} == set(PHONE.values())


def test_the_admin_key_is_secret_off_by_default_and_only_for_the_api():
    parameter = TEMPLATE.split("\n  AdminKey:\n", 1)[1].split("\n  WebOrigin:", 1)[0]
    assert 'Default: ""' in parameter and "NoEcho: true" in parameter
    assert "DOSE_CALL_ADMIN_KEY: !Ref AdminKey" in _function("ApiFunction")
    assert TEMPLATE.count("DOSE_CALL_ADMIN_KEY") == 1 and "Passcode" not in TEMPLATE
