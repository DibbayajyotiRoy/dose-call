#!/usr/bin/env bash
# Remove the Dose Call backend, its data and its build files. The Amplify web app stays.
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH" AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1 AWS_PAGER=""
STACK=dose-call

read -r -p "Delete the '$STACK' backend and all its data? Type '$STACK' to confirm: " answer
[[ $answer == "$STACK" ]] || { echo "Nothing deleted."; exit 1; }

account=$(aws sts get-caller-identity --query Account --output text)
aws cloudformation delete-stack --stack-name "$STACK"
aws cloudformation wait stack-delete-complete --stack-name "$STACK"
bucket="$STACK-artifacts-$account-$AWS_REGION"
if aws s3api head-bucket --bucket "$bucket" 2>/dev/null; then
  aws s3 rb "s3://$bucket" --force
fi
echo "Backend removed. The web app is still online but has no server."
