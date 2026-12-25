# Evals and benchmarks

Run from the project root. A Sarvam key is needed; every command makes real, paid calls.

- `uv run python -m evals.run` : 72 scripted Hindi/Bengali calls, twice each, text in. Checks outcome, call back, no advice, AI disclosure, child's message, turn limit, that a question back is answered with the entered fact (printed name, times, meal note) or passed on, and that an advice question is not; times each LLM step.
- `uv run python -m evals.run --speech --repeats 1` : each parent line is synthesised, then transcribed, as on a real call. Adds STT, TTS and whole-turn latency.
- `uv run python -m evals.extraction` : reads the images in `prescriptions/`; per-field accuracy and seconds per image.
- `uv run python -m evals.checks` : offline self-test of the advice heuristic.

Options: `--only bn-IN`, `--limit N` (these write `results/partial.*`, not `latest.*`).

Comparisons, each with its own results file:
- `--judge prism` : Sarvam Prism reads the parent's words instead of the chat model (`results/prism.*`).
- `--model gemma4` : another chat model, e.g. a Token Factory one (`results/model-gemma4.*`).

**Reading `results/latest.md`:** one section per mode; running one mode keeps the other. "change since previous run" compares with that mode's last run. An errored run (Sarvam failed after retries) is not scored. "App fallbacks" counts lines the app silently replaced. Full transcripts are in `latest.json`.

**Add a scenario:** one `_s(...)` line in `scenarios.py` (id, language, parent's lines, expected outcome). `timed=True` gives the medicines times and "after food". `run.py` passes no child name or time of day; the unit tests cover those. For a prescription, add `prescriptions/x.png` and `x.expected.json`.

**Limits:** synthetic speech (in the agent's own voice) is not an elderly voice in a noisy room, and the images are printed, not handwritten. The advice check is a heuristic, so also read the agent lines. Model output varies from run to run. Requests are paced 1 s apart; on top of the app's one retry, the suite retries 429s with longer waits.
