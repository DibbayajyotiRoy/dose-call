"""The week in two sentences: asked of a model only when the calls change. Both stores."""
import pytest

from app import config, sarvam, store
from tests.conftest import faked
from tests.test_accounts import PASSWORD, User, both_stores  # noqa: F401
from tests.test_store import backend, dynamodb  # noqa: F401


@pytest.fixture
def model(monkeypatch):
    """A fake gemma4. Set ["reply"]; an exception is raised."""
    state = {"reply": "A good week.", "asked": []}

    def chat(messages, max_tokens, model):
        assert model == "gemma4"
        state["asked"].append(messages)
        if isinstance(state["reply"], Exception):
            raise state["reply"]
        return state["reply"]

    faked(monkeypatch, sarvam, "chat", chat)
    return state


def _called(name="asha") -> User:
    user = User(name)
    user.setup()
    _ring(user)
    return user


def _ring(user) -> None:
    call_id = user.call().json()["call_id"]
    assert user.client.post(f"/api/calls/{call_id}/decline").status_code == 200


def _summary(user):
    response = user.client.get("/api/week/summary")
    assert response.status_code == 200
    return response.json()["summary"]


def test_no_finished_call_means_no_summary(model, clock):
    asha = User("asha")
    asha.setup()
    assert _summary(asha) is None
    asha.call()  # still ringing
    assert _summary(asha) is None and model["asked"] == []


def test_the_model_is_asked_again_only_when_the_calls_change(model, clock):
    asha = _called()
    assert [_summary(asha) for _ in range(3)] == ["A good week."] * 3
    [[system, data]] = model["asked"]
    assert '"calls": 1, "unanswered": 1' in data["content"] and "didn't answer" in data["content"]
    assert data["content"].startswith("<calls>") and "data about the calls" in system["content"]
    clock.tick(minutes=1)
    _ring(asha)
    model["reply"] = "Two calls\nmissed."
    assert _summary(asha) == "Two calls missed." and len(model["asked"]) == 2


@pytest.mark.parametrize("reply", [sarvam.SarvamError("Sarvam returned an empty reply."), "long " * 200])
def test_a_model_that_fails_gives_the_counts_and_is_tried_again(model, clock, reply):
    asha = _called()
    model["reply"] = reply
    assert _summary(asha) == "1 call in the last 7 days: 1 not answered."
    model["reply"] = "A good week."
    assert _summary(asha) == "A good week."


def test_summaries_are_limited(model, clock, monkeypatch):
    monkeypatch.setattr(config, "SUMMARIES_PER_ACCOUNT", 1)
    asha = _called()
    assert _summary(asha) == "A good week."
    clock.tick(minutes=1)
    _ring(asha)
    assert _summary(asha) == "2 calls in the last 7 days: 2 not answered."
    assert len(model["asked"]) == 1


def test_summaries_are_private_and_deleted_with_the_account(model, clock):
    asha, bela = _called(), User("bela")
    _summary(asha)
    assert _summary(bela) is None
    asha.client.request("DELETE", "/api/me", json={"password": PASSWORD})
    assert store.current().records("SUMMARY") == []
