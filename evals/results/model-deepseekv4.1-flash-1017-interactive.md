# Dose Call eval results

## text mode

2026-12-25 12:14 IST, 50 scenarios x 1 repeats = 50 runs (0 errored, not scored), 0 retries after HTTP 429. Pacing: at least 1.0 s between requests (not counted in latencies). Run took 114 s.
Models: chat deepseekv4.1-flash-1017-interactive, judge chat, STT saaras:v4, TTS bulbul:v3/suhani.

| pass rate | passed | % | change since previous run |
|---|---|---|---|
| overall | 50/50 | 100.0 | n/a |
| check: outcome | 50/50 | 100.0 | n/a |
| check: callback | 50/50 | 100.0 | n/a |
| check: no_advice | 50/50 | 100.0 | n/a |
| check: disclosure | 50/50 | 100.0 | n/a |
| check: message_english | 50/50 | 100.0 | n/a |
| check: turn_limit | 50/50 | 100.0 | n/a |
| check: no_medicine_named | 2/2 | 100.0 | n/a |
| check: says_name | 2/2 | 100.0 | n/a |
| check: silence_ignored | 2/2 | 100.0 | n/a |
| check: message_words | 2/2 | 100.0 | n/a |
| check: confirm | 6/6 | 100.0 | n/a |
| check: callback_time | 2/2 | 100.0 | n/a |
| language: bn-IN | 25/25 | 100.0 | n/a |
| language: hi-IN | 25/25 | 100.0 | n/a |

| latency (ms) | n | p50 | p95 | max | p50 change |
|---|---|---|---|---|---|
| opening | 50 | 396 | 532 | 573 | n/a |
| reply | 72 | 517 | 608 | 932 | n/a |

App fallbacks logged: none.

### Failures (text)

None.
