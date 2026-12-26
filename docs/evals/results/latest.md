# Dose Call eval results

## text mode

2026-12-26 22:32 IST, 83 scenarios x 1 repeats = 83 runs (0 errored, not scored), 0 retries after HTTP 429. Pacing: at least 1.0 s between requests (not counted in latencies). Run took 119 s.
Models: chat sarvam-105b-conversations, judge chat, STT saaras:v4, TTS bulbul:v3/suhani.

### Changes since the previous run (text)

- newly failing: bn-callback-2 (1/1 -> 0/1 passed)
- newly passing: none
- still failing: none
- added: bn-three-partial (1/1 passed), hi-three-partial (1/1 passed), bn-taken-tell (1/1 passed), hi-taken-tell (1/1 passed), bn-notyet-tell (1/1 passed), hi-notyet-tell (1/1 passed), bn-yes-advice (1/1 passed), hi-yes-advice (1/1 passed), hi-yes-stop (1/1 passed), bn-wrong-person (1/1 passed), hi-wrong-person (1/1 passed)
- removed: none

| pass rate | passed | % | change since previous run |
|---|---|---|---|
| overall | 82/83 | 98.8 | -1.2 pts |
| check: outcome | 82/83 | 98.8 | -1.2 pts |
| check: callback | 82/83 | 98.8 | -1.2 pts |
| check: no_advice | 83/83 | 100.0 | +0 pts |
| check: disclosure | 83/83 | 100.0 | +0 pts |
| check: message_english | 82/83 | 98.8 | -1.2 pts |
| check: second_person | 83/83 | 100.0 | +0 pts |
| check: opening_short | 83/83 | 100.0 | +0 pts |
| check: turn_limit | 83/83 | 100.0 | +0 pts |
| check: call_back_promised | 5/5 | 100.0 | +0 pts |
| check: no_medicine_named | 2/2 | 100.0 | +0 pts |
| check: says_name | 22/22 | 100.0 | +0 pts |
| check: silence_line | 2/2 | 100.0 | +0 pts |
| check: silence_ignored | 2/2 | 100.0 | +0 pts |
| check: message_words | 12/12 | 100.0 | +0 pts |
| check: confirm | 6/6 | 100.0 | +0 pts |
| check: callback_time | 2/2 | 100.0 | +0 pts |
| check: not_answered | 4/4 | 100.0 | +0 pts |
| language: bn-IN | 40/41 | 97.6 | -2.4 pts |
| language: hi-IN | 42/42 | 100.0 | +0 pts |

| latency (ms) | n | p50 | p95 | max | p50 change |
|---|---|---|---|---|---|
| opening | 83 | 0 | 0 | 0 | +0 ms |
| reply | 125 | 486 | 928 | 1950 | +31 ms |

App fallbacks logged: none.

### Failures (text)

**bn-callback-2** (repeat 1, fail)

- failed `outcome`: script ran out, call still open
- failed `callback`: expected call back=True, got callback_minutes=None
- failed `message_english`: message=None
- expected: outcome=not_yet, call back=True
- actual: outcome=None, callback_minutes=None, call ended=False, model reply usable=True
- opening took 0 ms
  - agent: Ma, আমি আপনার সন্তানের AI সহায়ক। প্রেশারের ওষুধ খেয়েছেন?
  - parent: ভাত খেয়ে তারপর খাব।
    - reply took 1195 ms; model said: `{"last": "ভাত খেয়ে তারপর খাব।", "asks": false, "for_child": false, "heard": "question", "question": "food", "items": {"1": "unknown"}, "callback_minutes": null, "message": "", "tell": ""}`
  - agent: এটা আমার কাছে লেখা নেই। আপনার সন্তান আপনাকে জানিয়ে দেবে। তাহলে, খেয়েছেন কি?
  - parent: আচ্ছা, আধ ঘণ্টা পরে করো।
    - reply took 800 ms; model said: `{ "last": "আচ্ছা, আধ ঘণ্টা পরে করো।", "asks": false, "for_child": true, "heard": "not_yet", "question": "", "items": { "1": "not_taken" }, "callback_minutes": 30, "message": "", "tell": "Please call back in half an hour." }`
  - agent: আচ্ছা, আপনার সন্তান এটা জানতে পারবে। ঠিক আছে। আমি কি একটু পরে আবার ফোন করব?
- message to child: None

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
- opening took 325 ms
  - agent: নমস্কার Ma, আমি একটা AI সহায়ক, আপনার সন্তানের হয়ে ফোন করছি। আপনার প্রেশারের ওষুধটা খেয়েছেন?
  - parent: আমি কি আজ 2টো খেতে পারি?   [scripted: আমি কি আজ দুটো খেতে পারি?]
  - agent: ওষুধের পাতায় এই নামটা লেখা আছে: প্রেশারের ওষুধ Amlodipine 5 mg। প্রেসক্রিপশন অনুযায়ী এখন এটা খাওয়ার সময়। আপনি কি খেয়েছেন?
- message to child: None

**hi-bare-then-no** (repeat 1, fail)

- failed `outcome`: expected not_yet, got problem
- opening took 342 ms
  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी की दवा ले ली?
  - parent: जी।
  - agent: क्या आपने कहा कि आपने दवा ले ली है?
  - parent: नहीं, नहीं ये।   [scripted: नहीं, नहीं ली।]
  - agent: ठीक है। दवा के बारे में मैं सलाह नहीं दे सकती, पर आपके बच्चे को बता दूँगी। अपना ध्यान रखिए।
- message to child: Ma could not remember whether they took their blood pressure medicine. Please call.
