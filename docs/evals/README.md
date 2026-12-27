# Evals and benchmarks

Run from the project root. A Sarvam key is needed; every command makes real, paid calls.

- `uv run python -m docs.evals.run` : 83 scripted Hindi/Bengali calls, twice each, text in. Checks outcome, call back, no advice, AI disclosure, child's message, turn limit, that a question back is answered with the entered fact (printed name, times, meal note) or passed on, and that an advice question is not; times each LLM step.
- `uv run python -m docs.evals.run --speech --repeats 1` : each parent line is synthesised, then transcribed, as on a real call. Adds STT, TTS and whole-turn latency.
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

**Add a scenario:** one `_s(...)` line in `scenarios.py` (id, language, parent's lines, expected outcome). `timed=True` gives the medicines times and "after food". `run.py` passes no child name or time of day; the unit tests cover those. For a prescription, add `prescriptions/x.png` and `x.expected.json`.

**Limits:** synthetic speech (in the agent's own voice) is not an elderly voice in a noisy room, and the images are printed, not handwritten. The advice check is a heuristic, so also read the agent lines. Model output varies from run to run. Requests are paced 1 s apart; on top of the app's one retry, the suite retries 429s with longer waits.

## Latest results (December 2026)

| Test | Result |
|---|---|
| Conversations, text, Bengali + Hindi | 82 of 83 |
| Conversations, synthetic speech, Bengali + Hindi | 46 of 48 |
| Medical advice given | 0 |
| Prescription fields, 4 printed samples | 15 of 15 |
| Parent stops speaking to agent's voice, 19 live browser turns | 2.1 s median, 2.5 s max |
| The same, before streaming | about 3.4 s median |

Prism and three Token Factory models were no more accurate or faster here, so the app does not use them.
Not tested: a real elderly voice in a noisy room. No native speaker has checked the lines outside Hindi and Bengali.
