# Deploy Dose Call to AWS (Mumbai, ap-south-1)

```sh
deploy/deploy.sh
```

Needs `uv`, `zip`, the AWS CLI (logged in) and, the first time, a Sarvam key (`SARVAM_API_KEY` or
`~/.sarvam/credentials`). At the end it prints the live link; anyone can sign up there. The owner's
usage page is at `/admin` and opens with `DOSE_CALL_ADMIN_KEY`. Settings you do not supply (keys,
`DOSE_CALL_VA_*`) keep their deployed values; `none` clears a `DOSE_CALL_VA_*` one.

## Automatic deploy

A push to `main` runs the tests and web checks (`.github/workflows/ci.yml`), then `deploy.sh` through
the role in `deploy/github-role.yaml`. GitHub holds no app secrets. CI cannot change IAM, or create
the table or AppSync API: run `deploy.sh` from a laptop for those.

- **Why did it fail?** GitHub → Actions → the run → the red step (`gh run view --log-failed`). For a
  stack failure read CloudFormation → `dose-call` → Events in the AWS console.
- **Roll back:** `git revert <commit> && git push`. Faster: re-run the last good run's Deploy job.

## What it creates (stack `dose-call`)

| Piece | Job |
|---|---|
| Lambda `dose-call-api` + Function URL | the HTTP API |
| Lambda `dose-call-session` | holds one live call (up to 15 minutes) |
| Lambda `dose-call-tick` + EventBridge rule | rings due doses every minute |
| DynamoDB table | family, medicines, calls |
| AppSync Events API | audio and messages between browser and session |
| IAM role, log group (14 days), S3 bucket | permissions, logs, the code zip |

The web app stays on Amplify; the script repoints and redeploys it.

## Cost

At demo traffic, roughly under US$1 a month: Lambda stays in the free tier, DynamoDB, AppSync and
S3 cost cents. Sarvam usage is billed separately, by Sarvam.

## Limits

- Prescription files: 4 MB (a Function URL takes 6 MB, and files grow by a third on the way).
- Telephone calls need all seven `DOSE_CALL_VA_*` settings ([voice-agent.md](voice-agent.md)).
- The AppSync key lasts 364 days. Any deploy extends it.

## Delete

`deploy/destroy.sh` removes the backend, its data and the S3 bucket. The Amplify web app stays.
