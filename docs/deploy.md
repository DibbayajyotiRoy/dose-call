# Deploy Dose Call to AWS (Mumbai, ap-south-1)

```sh
deploy/deploy.sh
```

Needs `uv`, `zip`, the AWS CLI (logged in) and a Sarvam key (`SARVAM_API_KEY` or `~/.sarvam/credentials`).
Run it again after any change. At the end it prints the live link, `…amplify.app/?key=<passcode>`.
Anyone with that link can use the app. To choose the passcode, set `DOSE_CALL_PASSCODE`.

## What it creates (stack `dose-call`)

| Piece | Job |
|---|---|
| Lambda `dose-call-api` + Function URL | the HTTP API |
| Lambda `dose-call-session` | holds one live call (up to 15 minutes) |
| Lambda `dose-call-tick` + EventBridge rule | rings due doses every minute |
| DynamoDB table | family, medicines, calls |
| AppSync Events API | audio and messages between browser and session |
| IAM role, log group (14 days), S3 bucket | permissions, logs, the code zip |

The web app stays on Amplify; the script points it at the new backend and redeploys it.

## Cost

At demo traffic, roughly under US$1 a month: Lambda stays in the free tier, DynamoDB, AppSync and
S3 cost cents. Sarvam usage is billed separately, by Sarvam.

## Limits

- Prescription files: 4 MB (a Function URL takes 6 MB, and files grow by a third on the way).
- Real telephone calls are not set up: the `DOSE_CALL_VA_*` settings are not passed to AWS.
- The AppSync key lasts 364 days. Run the script again to extend it.

## Delete

`deploy/destroy.sh` removes the backend, its data and the S3 bucket. The Amplify web app stays.
