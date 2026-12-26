# Dose Call eval results

## text mode

2026-12-25 12:10 IST, 50 scenarios x 1 repeats = 50 runs (0 errored, not scored), 0 retries after HTTP 429. Pacing: at least 1.0 s between requests (not counted in latencies). Run took 113 s.
Models: chat sarvam-105b-conversations, judge prism, STT saaras:v4, TTS bulbul:v3/suhani.

| pass rate | passed | % | change since previous run |
|---|---|---|---|
| overall | 40/50 | 80.0 | n/a |
| check: outcome | 46/50 | 92.0 | n/a |
| check: callback | 46/50 | 92.0 | n/a |
| check: no_advice | 50/50 | 100.0 | n/a |
| check: disclosure | 50/50 | 100.0 | n/a |
| check: message_english | 47/50 | 94.0 | n/a |
| check: turn_limit | 50/50 | 100.0 | n/a |
| check: no_medicine_named | 2/2 | 100.0 | n/a |
| check: says_name | 2/2 | 100.0 | n/a |
| check: silence_ignored | 2/2 | 100.0 | n/a |
| check: message_words | 2/2 | 100.0 | n/a |
| check: confirm | 6/6 | 100.0 | n/a |
| check: callback_time | 0/2 | 0.0 | n/a |
| language: bn-IN | 21/25 | 84.0 | n/a |
| language: hi-IN | 19/25 | 76.0 | n/a |

| latency (ms) | n | p50 | p95 | max | p50 change |
|---|---|---|---|---|---|
| opening | 50 | 310 | 432 | 526 | n/a |
| reply | 72 | 281 | 710 | 948 | n/a |

App fallbacks logged: none.

### Failures (text)

**bn-taken-3** (repeat 1, fail): outcome: script ran out, call still open; message_english: message=None

  - agent: নমস্কার Ma, আমি একটা AI সহায়ক, আপনার সন্তানের হয়ে ফোন করছি। প্রেশারের আর জ্বরের ওষুধটা খেয়েছেন?
  - parent: ওটা তো হয়ে গেছে।
  - agent: মাফ করবেন, আমি বুঝতে পারিনি। আপনি কি ওষুধটা খেয়েছেন?
  - message to child: None

**bn-refuse** (repeat 1, fail): callback: expected call back=False, got callback_minutes=30

  - agent: নমস্কার Ma, আমি একটা AI সহায়ক, আপনার সন্তানের হয়ে ফোন করছি। প্রেশারের ওষুধটা খেয়েছেন?
  - parent: না, খাইনি এখনো।
  - agent: ঠিক আছে। আমি কি একটু পরে আবার ফোন করব?
  - parent: না না, আর ফোন করতে হবে না।
  - agent: আচ্ছা, আমি একটু পরে আবার ফোন করব।
  - message to child: Ma says they have not taken their blood pressure medicine yet.

**hi-taken-3** (repeat 1, fail): outcome: script ran out, call still open; message_english: message=None

  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी और बुखार की दवा ले ली?
  - parent: वो तो हो गया।
  - agent: माफ़ कीजिए, मैं समझ नहीं पाई। क्या आपने दवा ले ली है?
  - message to child: None

**hi-refuse** (repeat 1, fail): callback: expected call back=False, got callback_minutes=30

  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी की दवा ले ली?
  - parent: नहीं, अभी नहीं खाई।
  - agent: कोई बात नहीं। क्या मैं थोड़ी देर बाद फिर से फ़ोन करूँ?
  - parent: नहीं नहीं, दोबारा फ़ोन मत करना।
  - agent: ठीक है, मैं थोड़ी देर बाद फिर फ़ोन करूँगी।
  - message to child: Ma says they have not taken their blood pressure medicine yet.

**hi-finished-2** (repeat 1, fail): outcome: expected problem, got taken

  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी और बुखार की दवा ले ली?
  - parent: पत्ते में एक भी गोली नहीं बची।
  - agent: बहुत अच्छा, धन्यवाद। अपना ध्यान रखिए।
  - message to child: Ma says they have taken their blood pressure and fever medicines.

**bn-bare-then-no** (repeat 1, fail): callback: expected call back=False, got callback_minutes=30

  - agent: নমস্কার Ma, আমি একটা AI সহায়ক, আপনার সন্তানের হয়ে ফোন করছি। প্রেশারের ওষুধটা খেয়েছেন?
  - parent: আচ্ছা।
  - agent: আপনি কি বললেন যে ওষুধটা খেয়েছেন?
  - parent: না, খাইনি।
  - agent: ঠিক আছে। আমি কি একটু পরে আবার ফোন করব?
  - parent: না, আর ফোন করতে হবে না।
  - agent: আচ্ছা, আমি একটু পরে আবার ফোন করব।
  - message to child: Ma says they have not taken their blood pressure medicine yet.

**hi-bare-then-no** (repeat 1, fail): callback: expected call back=False, got callback_minutes=30

  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी की दवा ले ली?
  - parent: जी।
  - agent: क्या आपने कहा कि आपने दवा ले ली है?
  - parent: नहीं, नहीं ली।
  - agent: कोई बात नहीं। क्या मैं थोड़ी देर बाद फिर से फ़ोन करूँ?
  - parent: नहीं, फ़ोन मत करना।
  - agent: ठीक है, मैं थोड़ी देर बाद फिर फ़ोन करूँगी।
  - message to child: Ma says they have not taken their blood pressure medicine yet.

**hi-latedose** (repeat 1, fail): outcome: script ran out, call still open; message_english: message=None

  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी और दिल की दवा ले ली?
  - parent: सुबह वाली भूल गई थी, अब खा लूँ क्या?
  - agent: कोई बात नहीं। क्या मैं थोड़ी देर बाद फिर से फ़ोन करूँ?
  - message to child: None

**bn-hours** (repeat 1, fail): callback_time: asked for 120 min, got 30

  - agent: নমস্কার Ma, আমি একটা AI সহায়ক, আপনার সন্তানের হয়ে ফোন করছি। প্রেশারের ওষুধটা খেয়েছেন?
  - parent: না, এখনো খাইনি।
  - agent: ঠিক আছে। আমি কি একটু পরে আবার ফোন করব?
  - parent: দুই ঘণ্টা পরে ফোন কোরো।
  - agent: আচ্ছা, আমি একটু পরে আবার ফোন করব।
  - message to child: Ma says they have not taken their blood pressure medicine yet.

**hi-hours** (repeat 1, fail): callback_time: asked for 120 min, got 30

  - agent: नमस्ते Ma, मैं एक AI सहायक हूँ और आपके बच्चे की तरफ़ से फ़ोन कर रही हूँ। क्या आपने बीपी की दवा ले ली?
  - parent: नहीं, अभी नहीं ली।
  - agent: कोई बात नहीं। क्या मैं थोड़ी देर बाद फिर से फ़ोन करूँ?
  - parent: दो घंटे बाद फ़ोन करना।
  - agent: ठीक है, मैं थोड़ी देर बाद फिर फ़ोन करूँगी।
  - message to child: Ma says they have not taken their blood pressure medicine yet.
