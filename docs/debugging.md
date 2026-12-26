# Debugging a call

Open `/debug`, unfold the call. The box at the top says what happened, where it stopped and what to check.
Same answer as JSON: `GET /api/calls/<id>/trace`, field `diagnosis`.

Logs: search for `[call 12]`. Hosted: CloudWatch log group `/aws/lambda/dose-call` (all three functions).

| Symptom | Where to look | Likely cause |
|---|---|---|
| Phone does not ring, browser does | `/debug` "Phone calls" box, or `GET /api/config/phone` | a setting or the parent's number is missing |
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
