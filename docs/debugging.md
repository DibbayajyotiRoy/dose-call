# Debugging a call

Open `/debug`, unfold the call. The box at the top says what happened, where it stopped and what to check.
Same answer as JSON: `GET /api/calls/<id>/trace`, field `diagnosis`.

Logs: search for `[call 12]`. Hosted: CloudWatch log group `/aws/lambda/dose-call` (all three functions).

| Symptom | Where to look | Likely cause |
|---|---|---|
| "We did not call…" or "We could not place the call" | the call's page in `/debug`, or `GET /api/config/phone` | no phone number, a daily limit, outside 7 AM to 10:30 PM, or Sarvam refused |
| "Sarvam refused the outbound call" | the HTTP code and reason in the verdict | wrong app id, version, connection or key; no credits |
| "Waiting for the phone result" | Sarvam call logs, search the attempt id | call still going, or webhook cannot reach `DOSE_CALL_PUBLIC_URL` |
| "Result was refused: token did not match" | `DOSE_CALL_PUBLIC_URL` | it points at another server or database |
| "The session never started" | session Lambda errors and logs | crash on start, or no permission |
| "The browser never connected" | parent page console and network | AppSync key or host, or the page was closed |
| "Broke while ..." | logs for `[call 12]`, lines starting `sarvam` | Sarvam error, rate limit or network |
| "Browser rang but nobody picked up" | was `/parent` open? | page closed or phone asleep |
| No call at all at dose time | logs for `scheduler tick failed` or `not ringing` | tick not running, or another call held the line |

Not recorded: what the parent's browser saw before it connected (mic permission, blocked audio), a
webhook with no matching call (log line only), and a Lambda killed outright (shows as timed out).

Parent speech, phone numbers and secrets are never put in logs or events. The transcript is on the call.
