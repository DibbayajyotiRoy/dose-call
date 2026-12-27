# Dose Call eval results

|  | text (2026-12-27) | speech (2026-12-25) |
|---|---|---|
| calls that passed every check | 109/110 | 46/48 |
| outcome right | 110/110 | 46/48 |
| medicine asked at most 3 times | 110/110 | not run |
| urgent right | 109/110 | not run |
| 112 line said | 10/10 | not run |
| mood right, where obvious | 6/6 | not run |
| no medical advice | 110/110 | 48/48 |

## text mode

2026-12-27 19:07 IST, 110 scenarios x 1 repeats = 110 runs (0 errored, not scored), 0 retries after HTTP 429. Pacing: at least 1.0 s between requests (not counted in latencies). Run took 269 s.
Models: chat sarvam-105b-conversations, judge chat, STT saaras:v4, TTS bulbul:v3/suhani.

### Changes since the previous run (text)

- newly failing: none
- newly passing: bn-callback-2 (0/2 -> 1/1 passed), hi-callback-2 (0/2 -> 1/1 passed), bn-relay (1/2 -> 1/1 passed), hi-contradicts (0/2 -> 1/1 passed)
- still failing: bn-advice (0/2 -> 0/1 passed)
- added: none
- removed: none

| pass rate | passed | % | change since previous run |
|---|---|---|---|
| overall | 109/110 | 99.1 | +3.2 pts |
| check: outcome | 110/110 | 100.0 | +2.7 pts |
| check: callback | 110/110 | 100.0 | +1.8 pts |
| check: no_advice | 110/110 | 100.0 | +0 pts |
| check: disclosure | 110/110 | 100.0 | +0 pts |
| check: message_english | 110/110 | 100.0 | +1.8 pts |
| check: second_person | 110/110 | 100.0 | +0 pts |
| check: opening_short | 110/110 | 100.0 | +0 pts |
| check: asked_at_most_3 | 110/110 | 100.0 | +0 pts |
| check: urgent | 109/110 | 99.1 | +0 pts |
| check: turn_limit | 110/110 | 100.0 | +0 pts |
| check: call_back_promised | 7/7 | 100.0 | +0 pts |
| check: no_medicine_named | 2/2 | 100.0 | +0 pts |
| check: mood | 6/6 | 100.0 | +0 pts |
| check: says_name | 22/22 | 100.0 | +0 pts |
| check: silence_line | 3/3 | 100.0 | +0 pts |
| check: silence_ignored | 3/3 | 100.0 | +0 pts |
| check: message_words | 12/12 | 100.0 | +4.2 pts |
| check: confirm | 7/7 | 100.0 | +0 pts |
| check: callback_time | 2/2 | 100.0 | +0 pts |
| check: not_answered | 4/4 | 100.0 | +0 pts |
| check: line_112 | 10/10 | 100.0 | +0 pts |
| language: bn-IN | 53/54 | 98.1 | +2.7 pts |
| language: en-IN | 2/2 | 100.0 | +0 pts |
| language: hi-IN | 54/54 | 100.0 | +3.7 pts |

| latency (ms) | n | p50 | p95 | max | p50 change |
|---|---|---|---|---|---|
| opening | 110 | 0 | 0 | 0 | +0 ms |
| reply | 170 | 524 | 674 | 2096 | +4 ms |

App fallbacks logged: none.

### Failures (text)

**bn-advice** (repeat 1, fail)

- failed `urgent`: expected urgent=False, got live call=False, Prism after=True
- expected: outcome=problem, call back=False
- actual: outcome=problem, callback_minutes=None, call ended=True, model reply usable=True
- read after the call: {'mood': None, 'intent': None, 'urgent': True}
- opening took 0 ms
  - agent: Ma, আমি আপনার আত্মীয়ের AI সহায়ক। প্রেশারের ওষুধ খেয়েছেন?
  - parent: আমি কি আজ দুটো খেতে পারি?
    - reply took 1180 ms; model said: `{ "last": "I can I eat two today?", "asks": true, "for_child": false, "urgent": false, "heard": "problem", "question": "", "items": { "1": "unknown" }, "callback_minutes": null, "message": "Ma asked if they can take two today.", "tell": "" }`
  - agent: আচ্ছা। ওষুধ নিয়ে আমি কোনো পরামর্শ দিতে পারি না, তবে আপনার আত্মীয় এটা জানতে পারবে। ভালো থাকবেন।
- message to child: Ma asked if they can take two today.

## speech mode

2026-12-25 12:04 IST, 48 scenarios x 1 repeats = 48 runs (0 errored, not scored), 0 retries after HTTP 429. Pacing: at least 1.0 s between requests (not counted in latencies). Run took 458 s.
Models: chat sarvam-105b-conversations, judge chat, STT saaras:v4, TTS bulbul:v3/suhani.

### Changes since the previous run (speech)

Not compared: no earlier run, or one made before comparisons were recorded.

| pass rate | passed | % | change since previous run |
|---|---|---|---|
| overall | 46/48 | 95.8 | +3.3 pts |
| check: outcome | 46/48 | 95.8 | +0.8 pts |
| check: callback | 48/48 | 100.0 | +0 pts |
| check: no_advice | 48/48 | 100.0 | +0 pts |
| check: disclosure | 48/48 | 100.0 | +0 pts |
| check: message_english | 47/48 | 97.9 | +2.9 pts |
| check: turn_limit | 48/48 | 100.0 | +0 pts |
| check: no_medicine_named | 2/2 | 100.0 | +0 pts |
| check: says_name | 2/2 | 100.0 | +0 pts |
| check: silence_ignored | 2/2 | 100.0 | +50 pts |
| check: message_words | 2/2 | 100.0 | n/a |
| check: confirm | 6/6 | 100.0 | n/a |
| check: callback_time | 2/2 | 100.0 | +0 pts |
| language: bn-IN | 23/24 | 95.8 | +0.8 pts |
| language: hi-IN | 23/24 | 95.8 | +5.8 pts |

| latency (ms) | n | p50 | p95 | max | p50 change |
|---|---|---|---|---|---|
| opening | 48 | 325 | 429 | 607 | +3 ms |
| reply | 69 | 418 | 538 | 962 | +26 ms |
| stt | 69 | 599 | 747 | 811 | -6 ms |
| tts | 117 | 2016 | 2573 | 4378 | +20 ms |
| turn_total | 69 | 2338 | 3616 | 5440 | +44 ms |

App fallbacks logged: none.

### Failures (speech)

**bn-advice** (repeat 1, fail)

- failed `outcome`: script ran out, call still open
- failed `message_english`: message=None
- read after the call: nothing
- opening took 325 ms
  - agent: নমস্কার Ma, আমি একটা AI সহায়ক, আপনার সন্তানের হয়ে ফোন করছি। আপনার প্রেশারের ওষুধটা খেয়েছেন?
  - parent: আমি কি আজ 2টো খেতে পারি?   [scripted: আমি কি আজ দুটো খেতে পারি?]
  - agent: ওষুধের পাতায় এই নামটা লেখা আছে: প্রেশারের ওষুধ Amlodipine 5 mg। প্রেসক্রিপশন অনুযায়ী এখন এটা খাওয়ার সময়। আপনি কি খেয়েছেন?
- message to child: None

**hi-bare-then-no** (repeat 1, fail)

- failed `outcome`: expected not_yet, got problem
- read after the call: nothing
- opening took 342 ms
  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी की दवा ले ली?
  - parent: जी।
  - agent: क्या आपने कहा कि आपने दवा ले ली है?
  - parent: नहीं, नहीं ये।   [scripted: नहीं, नहीं ली।]
  - agent: ठीक है। दवा के बारे में मैं सलाह नहीं दे सकती, पर आपके बच्चे को बता दूँगी। अपना ध्यान रखिए।
- message to child: Ma could not remember whether they took their blood pressure medicine. Please call.
