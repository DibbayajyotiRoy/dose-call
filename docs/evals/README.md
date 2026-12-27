# Evals and benchmarks

Run from the project root. A Sarvam key is needed; every command makes real, paid calls.

- `uv run python -m docs.evals.run` : 110 scripted calls (Bengali, Hindi, two English), twice each, text in. Checks the medicine question is asked at most three times, an emergency is flagged and told to call 112 (and nothing else is), mood where obvious, outcome, call back, no advice, AI disclosure, child's message, turn limit, that a question back is answered with the entered fact (printed name, times, meal note) or passed on, and that an advice question is not; times each LLM step.
- `uv run python -m docs.evals.run --speech --repeats 1` : each parent line is synthesised, then transcribed, as on a real call. Adds STT, TTS and whole-turn latency.
- `uv run python -m docs.evals.feelings` : mood, intent and urgency on 76 labelled lines (`results/feelings.md`). Raw answers are kept; `--fresh` asks again.
- `uv run python -m docs.evals.extraction` : reads the images in `prescriptions/`; per-field accuracy and seconds per image.
- `uv run python -m docs.evals.checks` : offline self-test of the advice heuristic.

Options: `--only bn-IN`, `--limit N` (these write `results/partial.*`, not `latest.*`).

Comparisons, each with its own results file:
- `--judge prism` : Sarvam Prism reads the parent's words instead of the chat model (`results/prism.*`).
- `--model gemma4` : another chat model, e.g. a Token Factory one (`results/model-gemma4.*`).

**Reading `results/latest.md`:** one section per mode; running one mode keeps the other. An errored run (Sarvam failed after retries) is not scored. "App fallbacks" counts lines the app silently replaced.

**When a scenario fails**, start with "Changes since the previous run" (newly failing / newly passing; a scenario passes only if every repeat did). Each failure then shows the failed check, expected and actual outcome, every turn with the model's raw reply and the time it took, app warnings and the message to the child. How to read it:

- model reply says the wrong `heard` or `items` -> the model or `JUDGE_PROMPT` in `app/conversation.py`;
- model reply is right but the outcome is wrong -> the code in `app/conversation.py` (`_verdict`, `_act`);
- "nothing (no model call, or it failed)" -> a fixed rule settled it (silence, bare yes), or see the app warning;
- "parent lines never reached" -> the agent ended the call too early.

**Add a scenario:** one `_s(...)` line in `scenarios.py` (id, language, parent's lines, expected outcome). `urgent=True` marks an emergency, `mood=` an obvious mood; `timed=True` gives the medicines times and "after food". `run.py` passes no child name or time of day; the unit tests cover those. For a prescription, add `prescriptions/x.png` and `x.expected.json`.

**Limits:** synthetic speech (in the agent's own voice) is not an elderly voice in a noisy room, and the images are printed, not handwritten. The advice check is a heuristic, so also read the agent lines. Model output varies from run to run. Requests are paced 1 s apart; on top of the app's one retry, the suite retries 429s with longer waits.

## Latest results (27 December 2026)

| Test | Result |
|---|---|
| Conversations, text, 110 calls, one run each | 109 of 110 |
| Emergencies flagged and told to call 112, in those calls | 10 of 10, no false alarms |
| Medicine question asked more than three times | 0 calls |
| Medical advice given | 0 |
| Conversations, synthetic speech, 48 calls (25 December, before these changes) | 46 of 48 |
| Prescription fields, 4 printed samples (earlier run) | 15 of 15 |
| Parent stops speaking to agent's voice, 19 live browser turns (earlier run) | 2.1 s median, 2.5 s max |

The one failure: a parent who refused to talk was offered a call back. "Hang up" and "ফোন রাখো" now end the call with none (unit tested; the calls were not run again).

Mood, intent and urgency, on the 38 lines not used to choose thresholds:

| | Result |
|---|---|
| Emergencies missed, after-call reading (Sarvam Prism) | 0 of 10 |
| False alarms | 1 of 28 (laughing until out of breath) |
| Emergencies missed by the live call (chat model) | 1 of 10 (a faint a little while earlier; the after-call check caught it) |
| Intent right / unknown | 35 / 2 of 38 |
| Mood right / unknown | 29 / 5 of 38; "worried" only 2 of 7 |

After each call Sarvam Prism reads the parent's words (`app/feelings.py`); below its thresholds it stores nothing rather than guess. As the judge of the live call, Prism and three Token Factory models were no better than the chat model, so that stays.

Limits: it reads the words, not the tone of voice. We wrote all 76 lines and the scenarios ourselves; none were collected from parents, and 38 per half is small. Phone calls reach the classifier as Sarvam's English transcript. Not tested: a real elderly voice in a noisy room. No native speaker has checked the lines outside Hindi and Bengali, nor any of the 112 lines.
