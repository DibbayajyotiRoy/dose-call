"""Conversation eval and latency benchmark: `uv run python -m docs.evals.run [--speech]`.

--judge prism and --model NAME are comparisons; they write their own results files."""
import argparse
import io
import json
import shutil
import tempfile
import time
import traceback
import wave
from collections import Counter
from pathlib import Path

from app import config, conversation, feelings, sarvam
from docs.evals import prism
from docs.evals.checks import run_checks
from docs.evals.common import PACE_SECONDS, RESULTS, install, now, percentile
from docs.evals.scenarios import SCENARIOS

PARENT_NAME = "Ma"
STEPS = ("opening", "reply", "stt", "tts", "turn_total")
READ_BY_HUMAN = ("problem",)  # agent lines of these scenarios are printed in full


def _silence(seconds: float = 1.5, rate: int = 16000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(int(seconds * rate) * 2))
    return out.getvalue()


class Player:
    """Plays scenarios, timing every step and keeping the parent's synthesised audio."""

    def __init__(self, watch, speech: bool, cache: Path):
        self.watch, self.speech, self.cache = watch, speech, cache

    def timed(self, timings: dict, step: str, call, *args, **kwargs):
        retries, paced, started = self.watch.retries, self.watch.paced, time.perf_counter()
        value = call(*args, **kwargs)
        ms = round((time.perf_counter() - started - (self.watch.paced - paced)) * 1000)
        if self.watch.retries == retries:  # a backoff sleep is not the service's latency
            timings.setdefault(step, []).append(ms)
        return value, ms

    def hear(self, timings: dict, line: str, lang: str) -> tuple[str, int]:
        """The parent's line as the app would receive it: spoken, then transcribed."""
        path = self.cache / f"{lang}-{abs(hash(line))}.wav"
        if not path.exists():
            path.write_bytes(sarvam.tts(line, lang) if line else _silence())
        return self.timed(timings, "stt", sarvam.stt, path.read_bytes(), "parent.wav", lang)

    def play(self, scenario: dict) -> dict:
        """One call from opening to hang-up -> transcript, checks and timings."""
        lang, items = scenario["lang"], scenario["items"]
        timings: dict[str, list[int]] = {}
        transcript: list[dict] = []
        run = {"scenario": scenario["id"], "lang": lang, "timings": timings, "transcript": transcript}
        self.watch.clear()
        prism.judged.clear()
        result: dict = {}
        reading = None
        try:
            opening, _ = self.timed(
                timings, "opening", conversation.opening, PARENT_NAME, lang, items
            )
            transcript.append({"role": "agent", "text": opening})
            if self.speech:
                self.timed(timings, "tts", sarvam.tts, opening, lang)
            for line in scenario["lines"]:
                heard, stt_ms = self.hear(timings, line, lang) if self.speech else (line, 0)
                said = {"role": "parent", "text": heard, "scripted": line}
                transcript.append(said)
                seen, started = len(self.watch.model), time.perf_counter()
                try:
                    result, reply_ms = self.timed(
                        timings, "reply", conversation.reply, lang, items, list(transcript),
                        parent_name=PARENT_NAME,
                    )
                finally:  # kept even when the reply raised: that is when it is needed most
                    said["model"] = self.watch.model[seen:]
                    said["reply_ms"] = round((time.perf_counter() - started) * 1000)
                transcript.append({"role": "agent", "text": result["say"]})
                if self.speech:
                    _, tts_ms = self.timed(timings, "tts", sarvam.tts, result["say"], lang)
                    timings.setdefault("turn_total", []).append(stt_ms + reply_ms + tts_ms)
                if result["done"]:
                    break
            if result.get("done"):  # as app.calls does once the call has ended
                reading = feelings.read(transcript)
        except Exception as exc:  # one broken run must not stop the suite
            at = traceback.extract_tb(exc.__traceback__)[-1]
            self.watch.errors.append(f"{type(exc).__name__}: {exc} ({Path(at.filename).name}:{at.lineno})")
        run["result"] = result
        run["reading"] = reading
        run["expected"] = {
            "outcome": scenario["outcome"], "call_back": scenario["callback"], "minutes": scenario["minutes"],
        }
        spoken = sum(turn["role"] == "parent" for turn in transcript)
        run["unsaid"] = scenario["lines"][spoken:]  # the agent hung up before these
        if prism.judged:
            run["prism"] = list(prism.judged)
        run["errors"] = list(self.watch.errors)
        run["warnings"] = list(self.watch.warnings)
        agent_lines = [t["text"] for t in transcript if t["role"] == "agent"]
        run["checks"] = (
            run_checks(scenario, PARENT_NAME, agent_lines, result, reading) if agent_lines else {}
        )
        parent = [t for t in transcript if t["role"] == "parent"]
        if parent and any(not t["scripted"] for t in parent):
            # a call that was never answered is right to end on silence
            answered = parent[-1]["scripted"] or scenario["outcome"] == "problem"
            run["checks"]["silence_ignored"] = None if answered else (
                f"call ended on silence, transcribed as {parent[-1]['text']!r}"
            )
        run["status"] = (
            "error" if run["errors"] else "fail" if any(run["checks"].values()) else "pass"
        )
        return run


def _rate(flags: list[bool]) -> dict:
    return {"passed": sum(flags), "total": len(flags), "pct": round(100 * sum(flags) / len(flags), 1)}


def summarise(runs: list[dict]) -> dict:
    """Pass rates (errored runs counted apart) and latency percentiles."""
    scored = [r for r in runs if r["status"] != "error"]
    names = dict.fromkeys(name for r in scored for name in r["checks"])
    pass_rate = {}
    if scored:
        pass_rate["overall"] = _rate([r["status"] == "pass" for r in scored])
        for name in names:
            pass_rate[f"check: {name}"] = _rate([not r["checks"][name] for r in scored if name in r["checks"]])
        for lang in sorted({r["lang"] for r in scored}):
            pass_rate[f"language: {lang}"] = _rate(
                [r["status"] == "pass" for r in scored if r["lang"] == lang]
            )
    latency = {}
    for step in STEPS:
        values = [ms for r in runs for ms in r["timings"].get(step, [])]
        if values:
            latency[step] = {
                "n": len(values), "p50": percentile(values, 0.5),
                "p95": percentile(values, 0.95), "max": max(values),
            }
    # App warnings are the silent fallbacks: group them by their first words.
    fallbacks = Counter(w.split(":")[0] for r in runs for w in r["warnings"] if not w.startswith("sarvam "))
    return {
        "runs": len(runs),
        "errored": len(runs) - len(scored),
        "pass_rate": pass_rate,
        "latency_ms": latency,
        "fallback_warnings": dict(fallbacks),
    }


def _delta(new: float, old: float | None, unit: str) -> str:
    return "n/a" if old is None else f"{new - old:+g}{unit}"


def _scores(runs: list[dict]) -> dict[str, tuple[int, int]]:
    """{scenario: (repeats that passed, repeats run)}."""
    scores: dict[str, tuple[int, int]] = {}
    for run in runs:
        passed, total = scores.get(run["scenario"], (0, 0))
        scores[run["scenario"]] = (passed + (run["status"] == "pass"), total + 1)
    return scores


def compare(before: list[dict], after: list[dict]) -> dict[str, list[str]]:
    """What changed per scenario between two runs. A scenario passes only if every repeat did."""
    old, new = _scores(before), _scores(after)
    changes = {name: [] for name in ("newly_failing", "newly_passing", "still_failing", "added", "removed")}
    for name, (passed, total) in new.items():
        if name not in old:
            changes["added"].append(f"{name} ({passed}/{total} passed)")
            continue
        was, of = old[name]
        kind = (
            ("newly_passing" if was < of else "") if passed == total
            else "newly_failing" if was == of else "still_failing"
        )
        if kind:
            changes[kind].append(f"{name} ({was}/{of} -> {passed}/{total} passed)")
    changes["removed"] = [name for name in old if name not in new]
    return changes


def _change_lines(changes: dict[str, list[str]] | None) -> list[str]:
    if changes is None:
        return ["Not compared: no earlier run, or one made before comparisons were recorded."]
    return [f"- {name.replace('_', ' ')}: {', '.join(found) or 'none'}" for name, found in changes.items()]


def _transcript_lines(run: dict) -> list[str]:
    """The call turn by turn: each parent line with what the model replied and how long it took."""
    lines = []
    for turn in run["transcript"]:
        text = turn["text"] or "(silence)"
        if turn["role"] == "parent" and turn.get("scripted", turn["text"]) != turn["text"]:
            text += f"   [scripted: {turn['scripted'] or '(silence)'}]"
        lines.append(f"  - {turn['role']}: {text}")
        if turn["role"] == "parent" and "reply_ms" in turn:
            raw = [" ".join(reply.split()) for reply in turn["model"]]
            lines.append(f"    - reply took {turn['reply_ms']} ms; model said: "
                         f"{' | '.join(f'`{r}`' for r in raw) or 'nothing (no model call, or it failed)'}")
    return lines


def _why(run: dict) -> str:
    return "; ".join(run["errors"] or [f"{k}: {v}" for k, v in run["checks"].items() if v])


def failure(run: dict) -> list[str]:
    """Everything needed to see why one run failed, without opening the JSON."""
    out = [f"**{run['scenario']}** (repeat {run['repeat']}, {run['status']})", ""]
    out += [f"- failed `{name}`: {why}" for name, why in run["checks"].items() if why]
    out += [f"- error: {error}" for error in run["errors"]]
    result, expected = run["result"], run.get("expected")
    if expected:
        minutes = f" after {expected['minutes']} min" if expected["minutes"] else ""
        out += [
            f"- expected: outcome={expected['outcome']}, call back={expected['call_back']}{minutes}",
            f"- actual: outcome={result.get('outcome')}, callback_minutes={result.get('callback_minutes')}, "
            f"call ended={result.get('done', False)}, model reply usable={result.get('model_ok')}",
        ]
    opening = run["timings"].get("opening")
    out += [f"- read after the call: {run.get('reading') or 'nothing'}"]
    out += [f"- opening took {opening[0]} ms" if opening else "- no opening"]
    out += _transcript_lines(run)
    if run.get("unsaid"):
        out += [f"- parent lines never reached: {run['unsaid']}"]
    out += [f"- app warning: {warning}" for warning in run["warnings"]]
    return out + [f"- message to child: {result.get('message')}", ""]


def _headline(data: dict) -> list[str]:
    """One short table: the last run of each mode at a glance."""
    checks = {
        "calls that passed every check": "overall", "outcome right": "check: outcome",
        "medicine asked at most 3 times": "check: asked_at_most_3", "urgent right": "check: urgent",
        "112 line said": "check: line_112", "mood right, where obvious": "check: mood",
        "no medical advice": "check: no_advice",
    }
    out = ["| " + " | ".join(["", *(f"{mode} ({s['meta']['date'][:10]})" for mode, s in data.items())]) + " |",
           "|---" * (len(data) + 1) + "|"]
    for label, key in checks.items():
        cells = []
        for section in data.values():
            rate = section["summary"]["pass_rate"].get(key)
            cells.append(f"{rate['passed']}/{rate['total']}" if rate else "not run")
        out.append("| " + " | ".join([label, *cells]) + " |")
    return out


def markdown(data: dict) -> str:
    """The human summary of latest.json."""
    out = ["# Dose Call eval results", "", *_headline(data), ""]
    for mode, section in data.items():
        meta, summary, before = section["meta"], section["summary"], section.get("previous") or {}
        out += [
            f"## {mode} mode", "",
            f"{meta['date']}, {meta['scenarios']} scenarios x {meta['repeats']} repeats = "
            f"{summary['runs']} runs ({summary['errored']} errored, not scored), "
            f"{meta['retries_429']} retries after HTTP 429. Pacing: at least {meta.get('pace_seconds', 0)} s "
            f"between requests (not counted in latencies). Run took {meta.get('took_seconds', '?')} s.",
            f"Models: chat {meta['chat']}, judge {meta.get('judge', 'chat')}, STT {meta['stt']}, TTS {meta['tts']}.", "",
            f"### Changes since the previous run ({mode})", "",
            *_change_lines(section.get("changes")), "",
            "| pass rate | passed | % | change since previous run |", "|---|---|---|---|",
        ]
        for name, rate in summary["pass_rate"].items():
            old = before.get("pass_rate", {}).get(name, {}).get("pct")
            out.append(
                f"| {name} | {rate['passed']}/{rate['total']} | {rate['pct']} | "
                f"{_delta(rate['pct'], old, ' pts')} |"
            )
        out += ["", "| latency (ms) | n | p50 | p95 | max | p50 change |", "|---|---|---|---|---|---|"]
        for step, lat in summary["latency_ms"].items():
            old = before.get("latency_ms", {}).get(step, {}).get("p50")
            out.append(
                f"| {step} | {lat['n']} | {lat['p50']} | {lat['p95']} | {lat['max']} | "
                f"{_delta(lat['p50'], old, ' ms')} |"
            )
        warned = ", ".join(f"{k} x{v}" for k, v in summary["fallback_warnings"].items())
        out += ["", f"App fallbacks logged: {warned or 'none'}.", "", f"### Failures ({mode})", ""]
        bad = [r for r in section["runs"] if r["status"] != "pass"]
        for run in bad:
            out += failure(run)
        if not bad:
            out += ["None.", ""]
    return "\n".join(out)


def save(mode: str, section: dict, name: str) -> Path:
    """Merge this mode's results into <name>.json/.md, keeping the other mode's last run."""
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{name}.json"
    data = {}
    if path.exists():
        shutil.copy(path, RESULTS / ("previous.json" if name == "latest" else f"{name}-previous.json"))
        data = json.loads(path.read_text())
    last = data.get(mode)
    section["previous"] = last and last["summary"]
    section["changes"] = last and compare(last["runs"], section["runs"])
    data[mode] = section
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    report = RESULTS / f"{name}.md"
    report.write_text(markdown(data))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--speech", action="store_true", help="speak and transcribe every parent line")
    parser.add_argument("--only", help="language code, e.g. bn-IN")
    parser.add_argument("--limit", type=int, help="first N scenarios")
    parser.add_argument("--judge", choices=("chat", "prism"), default="chat", help="who reads the parent's words")
    parser.add_argument("--model", help=f"chat model to use instead of {config.CHAT_MODEL}")
    args = parser.parse_args()
    scenarios = [s for s in SCENARIOS if not args.only or s["lang"] == args.only][: args.limit]
    if not scenarios or args.repeats < 1:
        parser.error("nothing to run")
    mode = "speech" if args.speech else "text"
    if args.model:
        config.CHAT_MODEL = args.model
    if args.judge == "prism":
        conversation._judge = prism.judge
    watch = install()
    started = time.monotonic()
    runs = []
    with tempfile.TemporaryDirectory(prefix="dose-evals-") as cache:
        player = Player(watch, args.speech, Path(cache))
        for repeat in range(1, args.repeats + 1):
            for scenario in scenarios:
                run = player.play(scenario) | {"repeat": repeat}
                runs.append(run)
                ms = sum(sum(v) for k, v in run["timings"].items() if k != "turn_total")
                print(f"{mode:6} r{repeat} {run['scenario']:15} {run['status']:5} {ms:6} ms  "
                      f"{'' if run['status'] == 'pass' else _why(run)}", flush=True)
                if scenario["outcome"] in READ_BY_HUMAN:
                    for turn in run["transcript"]:
                        if turn["role"] == "agent":
                            print(f"         agent: {turn['text']}")
    meta = {
        "date": now(), "repeats": args.repeats, "scenarios": len(scenarios),
        "chat": config.CHAT_MODEL, "judge": args.judge, "stt": sarvam.STT_MODEL,
        "tts": f"{sarvam.TTS_MODEL}/{sarvam.TTS_SPEAKER}", "retries_429": watch.retries,
        "pace_seconds": PACE_SECONDS, "took_seconds": round(time.monotonic() - started),
    }
    summary = summarise(runs)
    name = "partial" if args.only or args.limit else "latest"
    if args.judge == "prism" or args.model:
        name = "-".join(["prism" if args.judge == "prism" else "model", *([args.model] if args.model else [])])
        name += "-partial" if args.only or args.limit else ""
    section = {"meta": meta, "summary": summary, "runs": runs}
    report = save(mode, section, name)
    print(json.dumps({k: summary[k] for k in ("runs", "errored", "pass_rate", "latency_ms",
                                              "fallback_warnings")}, indent=1))
    print("\n".join(["Changes since the previous run:", *_change_lines(section["changes"])]))
    print(f"took {meta['took_seconds']}s, {watch.retries} retries after 429 -> {report}")


if __name__ == "__main__":
    main()
