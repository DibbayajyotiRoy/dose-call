#!/usr/bin/env bash
# Put Dose Call on AWS: the backend (deploy/template.yaml), then the web app on Amplify.
# Safe to run again. `--build-only` just builds the Lambda zip and says where it is.
# Optional: SARVAM_API_KEY (else ~/.sarvam/credentials), DOSE_CALL_PASSCODE.
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH" AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1 AWS_PAGER=""
STACK=dose-call
AMPLIFY=(--app dose-call --env preview)
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BUILD=$(mktemp -d) # only this user can read it

for tool in uv zip python3; do
  command -v "$tool" >/dev/null || { echo "Please install '$tool'." >&2; exit 1; }
done

echo "== Building the Lambda package"
cd "$ROOT"
uv export --quiet --frozen --no-dev --no-emit-project --prune boto3 -o "$BUILD/requirements.txt" # Lambda has boto3
uv pip install --quiet --target "$BUILD/package" --python-platform x86_64-manylinux2014 \
  --python-version 3.13 --only-binary=:all: -r "$BUILD/requirements.txt"
cp -R app "$BUILD/package/app"
(cd "$BUILD/package" && zip -qr "$BUILD/code.zip" . -x '*__pycache__*')
cp deploy/template.yaml "$BUILD/template.yaml"
echo "$BUILD/code.zip: $(du -h "$BUILD/code.zip" | cut -f1) zipped, $(du -sh "$BUILD/package" | cut -f1) unzipped"
[[ ${1:-} == --build-only ]] && exit 0
trap 'rm -rf "$BUILD"' EXIT # it will hold the secrets file

command -v aws >/dev/null || { echo "Please install the AWS CLI." >&2; exit 1; }
account=$(aws sts get-caller-identity --query Account --output text)
web_url=$(aws amplifygen3 env get "${AMPLIFY[@]}" --query Url --output text)
web_url=${web_url%/}

# Does the stack exist already? Then its passcode is kept.
if status=$(aws cloudformation describe-stacks --stack-name "$STACK" \
  --query 'Stacks[0].StackStatus' --output text 2>"$BUILD/error"); then
  if [[ $status == ROLLBACK_COMPLETE || $status == REVIEW_IN_PROGRESS ]]; then
    echo "The first deploy of '$STACK' failed. Run deploy/destroy.sh, then this again." >&2
    exit 1
  fi
elif grep -q "does not exist" "$BUILD/error"; then
  status=""
else
  cat "$BUILD/error" >&2
  exit 1
fi

passcode=${DOSE_CALL_PASSCODE:-}
if [[ -z $passcode && -n $status ]]; then
  passcode=$(aws lambda get-function-configuration --function-name "$STACK-api" \
    --query 'Environment.Variables.DOSE_CALL_PASSCODE' --output text)
fi
if [[ -z $passcode ]]; then
  passcode=$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')
fi

# Parameters go through a private file, so no secret shows in the process list or on screen.
PASSCODE="$passcode" WEB_URL="$web_url" python3 - "$BUILD/parameters.json" <<'PY'
import json, os, re, sys, time
from pathlib import Path

key = os.environ.get("SARVAM_API_KEY", "").strip()
credentials = Path.home() / ".sarvam" / "credentials"
if not key and credentials.exists():
    for line in credentials.read_text().splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "api_key":
            key = value.strip()
if not key:
    sys.exit("No Sarvam key: set SARVAM_API_KEY or ~/.sarvam/credentials.")
values = {
    "SarvamApiKey": key,
    "Passcode": os.environ["PASSCODE"],
    "WebOrigin": os.environ["WEB_URL"],
    "EventsKeyExpires": int(time.time()) + 364 * 24 * 3600,
}
# Phone settings: the environment, else .env (see .env.example). Empty means browser calls.
dotenv = {}
if Path(".env").exists():
    for line in Path(".env").read_text().splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.startswith("#"):
            dotenv[name.strip()] = value.strip().strip("\"'")
for name in ("ApiKey", "OrgId", "WorkspaceId", "AppId", "AppVersion", "ConnectionId", "AgentNumber"):
    setting = "DOSE_CALL_VA_" + re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()
    values["Va" + name] = os.environ.get(setting, dotenv.get(setting, ""))
with open(sys.argv[1], "w") as file:
    json.dump([f"{name}={value}" for name, value in values.items()], file)
PY

echo "== Deploying the backend"
bucket="$STACK-artifacts-$account-$AWS_REGION"
if ! aws s3api head-bucket --bucket "$bucket" 2>/dev/null; then
  aws s3api create-bucket --bucket "$bucket" \
    --create-bucket-configuration "LocationConstraint=$AWS_REGION" >/dev/null
fi
aws cloudformation package --template-file "$BUILD/template.yaml" --s3-bucket "$bucket" \
  --output-template-file "$BUILD/packaged.yaml" >/dev/null
aws cloudformation deploy --template-file "$BUILD/packaged.yaml" --stack-name "$STACK" \
  --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset \
  --parameter-overrides "file://$BUILD/parameters.json"

output() {
  aws cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
api_url=$(output ApiUrl)
api_url=${api_url%/}
events_http=$(output EventsHttp)
events_realtime=$(output EventsRealtime)
events_key=$(output EventsKey)
curl -fsS --retry 5 --retry-all-errors --max-time 30 "$api_url/api/health" >/dev/null ||
  { echo "The backend does not answer at $api_url. See the log group /aws/lambda/$STACK." >&2; exit 1; }

echo "== Deploying the web app"
# Vite writes VITE_* into the JavaScript at build time: set them first, then redeploy. None is secret.
aws amplifygen3 var set VITE_API_URL "$api_url" "${AMPLIFY[@]}"
aws amplifygen3 var set VITE_EVENTS_HTTP "$events_http" "${AMPLIFY[@]}"
aws amplifygen3 var set VITE_EVENTS_REALTIME "$events_realtime" "${AMPLIFY[@]}"
aws amplifygen3 var set VITE_EVENTS_KEY "$events_key" "${AMPLIFY[@]}"
(cd "$ROOT/web" && aws amplifygen3 deploy "${AMPLIFY[@]}")

encoded=$(PASSCODE="$passcode" python3 -c 'import os, urllib.parse; print(urllib.parse.quote(os.environ["PASSCODE"], safe=""))')
echo
echo "Live: $web_url/?key=$encoded"
