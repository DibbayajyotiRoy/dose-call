"""The eval harness itself, with the chat model faked: a failure has to explain itself."""
import json

import pytest

from app import sarvam
from docs.evals import checks, common, run
from docs.evals.scenarios import SCENARIOS


def test_the_advice_check_passes_its_own_self_test():
    checks._demo()


def test_every_scenario_is_well_formed():
    assert len({scenario["id"] for scenario in SCENARIOS}) == len(SCENARIOS)
    for scenario in SCENARIOS:
        wanted = scenario["outcome"]
        wanted = wanted if isinstance(wanted, tuple) else (wanted,)
        assert set(wanted) <= {"taken", "not_yet", "problem"} and scenario["lines"], scenario["id"]


@pytest.fixture
def played(monkeypatch, tmp_path):
    """One scripted call in which the model wrongly hears "taken" where a problem was expected."""
    raw = json.dumps({"heard": "taken", "items": {"1": "taken"}})
    monkeypatch.setattr(sarvam, "chat", lambda messages, **kwargs: raw)  # tap() wraps it
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    watch = common.Watch()
    common.tap(watch)
    scenario = next(s for s in SCENARIOS if s["id"] == "hi-yes-advice")
    scenario = scenario | {"lines": [*scenario["lines"], "never said"]}
    return run.Player(watch, False, tmp_path).play(scenario) | {"repeat": 1}


def test_a_failed_scenario_explains_itself(played):
    assert played["status"] == "fail"
    report = "\n".join(run.failure(played))
    for expected in (
        "failed `outcome`: expected problem, got taken",
        "expected: outcome=problem",
        "actual: outcome=taken",
        "model said: `{\"heard\": \"taken\"",
        "reply took ",
        "हाँ ले ली, एक और ले लूँ क्या?",
        "parent lines never reached: ['never said']",
    ):
        assert expected in report


def test_the_report_says_what_changed(played):
    section = {
        "meta": {"date": "d", "scenarios": 1, "repeats": 1, "retries_429": 0, "chat": "c", "stt": "s", "tts": "t"},
        "runs": [played | {"status": "pass"}],
    }
    section["summary"] = run.summarise(section["runs"])
    run.save("text", dict(section), "latest")
    broke = {**section, "runs": [played], "summary": run.summarise([played])}
    report = run.save("text", broke, "latest").read_text()
    assert "- newly failing: hi-yes-advice (1/1 -> 0/1 passed)" in report


def test_compare_counts_every_repeat():
    def runs(**scores):
        return [{"scenario": name, "status": status} for name, all_ in scores.items() for status in all_]

    changes = run.compare(
        runs(a=["pass", "pass"], b=["fail", "pass"], c=["fail"], d=["pass"]),
        runs(a=["pass", "fail"], b=["pass", "pass"], c=["error"], e=["pass"]),
    )
    assert changes == {
        "newly_failing": ["a (2/2 -> 1/2 passed)"],
        "newly_passing": ["b (1/2 -> 2/2 passed)"],
        "still_failing": ["c (0/1 -> 0/1 passed)"],
        "added": ["e (1/1 passed)"],
        "removed": ["d"],
    }
