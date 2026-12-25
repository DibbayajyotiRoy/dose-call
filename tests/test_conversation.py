"""Conversation rules, with the model faked (no network)."""
import json

import pytest

from app import config, conversation, sarvam

ITEMS = [
    {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"},
    {"name": "Paracetamol", "dose": "650 mg", "purpose": "fever"},
]
BN = conversation.PHRASES["bn-IN"]
BOTH_TAKEN = {"1": "taken", "2": "taken"}


@pytest.fixture(autouse=True)
def limits(monkeypatch):
    monkeypatch.setattr(config, "MAX_CALLBACK_MINUTES", 240, raising=False)


@pytest.fixture
def model(monkeypatch):
    """Set what the fake model answers: a dict becomes JSON, a string is sent as is, errors raise."""

    def answer(value):
        def chat(messages, **kwargs):
            if isinstance(value, Exception):
                raise value
            return value if isinstance(value, str) else json.dumps(value)

        monkeypatch.setattr(sarvam, "chat", chat)

    return answer


def call(*agent_turns: str, said: str = "খেয়েছি", **kwargs) -> dict:
    """reply() for a transcript of these agent turns, each followed by a parent line."""
    transcript = [
        turn
        for text in agent_turns or ("opening",)
        for turn in ({"role": "agent", "text": text}, {"role": "parent", "text": said})
    ]
    kwargs.setdefault("items", ITEMS)
    items = kwargs.pop("items")
    return conversation.reply("bn-IN", items, transcript, parent_name="Ma", **kwargs)


@pytest.mark.parametrize("lang", config.LANGUAGES)
def test_opening_always_has_the_fixed_disclosure(model, lang):
    model(sarvam.SarvamError("down"))
    text = conversation.opening("Ma", lang, ITEMS)
    assert text.startswith(conversation.PHRASES[lang].disclosure.format(name="Ma"))
    assert "AI" in text and "{" not in text


THREE = [*ITEMS, {"name": "Atorvastatin", "dose": "10 mg", "purpose": "cholesterol"}]


@pytest.mark.parametrize(
    ("lang", "items", "question"),
    [
        ("bn-IN", ITEMS[:1], "প্রেশারের ওষুধ খেয়েছেন?"),
        ("bn-IN", ITEMS, "প্রেশারের আর জ্বরের ওষুধ খেয়েছেন?"),
        ("bn-IN", THREE, "আপনার ওষুধগুলো খেয়েছেন?"),
        ("hi-IN", ITEMS, "क्या आपने बीपी की और बुखार की दवा ले ली?"),
        ("hi-IN", THREE, "क्या आपने अपनी दवाएँ ले लीं?"),
        ("en-IN", ITEMS, "Have you taken your blood pressure and fever medicine?"),
    ],
)
def test_opening_is_a_fixed_template_without_the_model(model, lang, items, question):
    model(AssertionError("common purposes need no model"))
    text = conversation.opening("Ma", lang, items)
    assert text == f"{conversation.PHRASES[lang].disclosure.format(name='Ma')} {question}"


def test_medicine_without_purpose_goes_by_its_name(model):
    model(AssertionError("nothing to word"))
    items = [ITEMS[0], {"name": "Zincovit", "dose": "", "purpose": ""}]
    assert conversation.opening("Ma", "bn-IN", items).endswith("প্রেশারের ওষুধ আর Zincovit খেয়েছেন?")


KIDNEY = [{"name": "Ketosteril", "dose": "", "purpose": "kidney"}]


def test_model_supplies_only_the_purpose_word(model):
    model({"kidney": "কিডনির ওষুধ"})  # a repeated noun is dropped
    assert conversation.opening("Ma", "bn-IN", KIDNEY).endswith("। কিডনির ওষুধ খেয়েছেন?")


@pytest.mark.parametrize(
    "answer",
    [
        sarvam.SarvamError("down"),
        "no JSON",
        {},
        {"kidney": "kidney"},  # wrong script
        {"kidney": "৫ মিলিগ্রাম"},  # amount
        {"kidney": "তিন বার"},  # dose word
        {"kidney": "এখনই খেয়ে নিন"},  # order
        {"kidney": "খেয়েছে তো?"},  # a sentence
        {"kidney": "কিডনি " * 10},
        {"kidney": 3},
    ],
)
def test_unusable_purpose_word_falls_back_to_the_name(model, answer):
    model(answer)
    assert conversation.opening("Ma", "bn-IN", KIDNEY).endswith("। Ketosteril খেয়েছেন?")


def test_taken_uses_a_code_message(model):
    model({"heard": "taken", "items": BOTH_TAKEN, "goodbye": "পরে কথা বলব।", "message": "invented"})
    result = call()
    assert result.pop("say") in BN.thanks  # fixed lines only, whatever the model writes
    assert result == {
        "done": True,
        "outcome": "taken",
        "callback_minutes": None,
        "message": "Ma says they have taken their blood pressure and fever medicines.",
        "model_ok": True,
    }


def test_message_names_a_medicine_without_purpose(model):
    model({"heard": "taken", "items": BOTH_TAKEN})
    items = [ITEMS[0], {"name": "Metformin", "dose": "500 mg", "purpose": ""}]
    assert call(items=items)["message"] == (
        "Ma says they have taken their blood pressure medicine and Metformin."
    )


def test_message_lists_three_purposes_with_commas(model):
    model({"heard": "taken", "items": {"1": "taken", "2": "taken", "3": "taken"}})
    assert call(items=THREE)["message"] == (
        "Ma says they have taken their blood pressure, fever and cholesterol medicines."
    )


def test_which_medicine_pairs_each_purpose_with_its_name_and_asks_again(model):
    model({"heard": "which"})
    result = call()
    assert (result["done"], result["outcome"]) == (False, None)
    assert result["say"] == "প্রেশারের ওষুধ Amlodipine, জ্বরের ওষুধ Paracetamol। আপনি কি খেয়েছেন?"


@pytest.mark.parametrize("said", ["", "  ", "..."])
def test_silence_says_we_cannot_hear(model, said):
    model(AssertionError("the model must not be asked"))
    result = call(said=said)
    assert (result["say"], result["done"], result["model_ok"]) == (BN.unheard, False, True)


def test_silence_after_the_offer_repeats_the_offer(model):
    model(AssertionError("the model must not be asked"))
    assert call("opening", BN.offer, said="")["say"] == BN.offer


def test_problem_never_speaks_model_text(model):
    model({"heard": "problem", "goodbye": "ভালো থাকবেন।", "message": "Ma's tablets\nhave run out."})
    result = call()
    assert (result["say"], result["outcome"]) == (BN.closing, "problem")
    assert result["message"] == "Ma's tablets have run out."


@pytest.mark.parametrize("message", ["Ma says Amlodipine has run out.", "x" * 300, "", None])
def test_problem_message_that_cannot_be_trusted(model, message):
    model({"heard": "problem", "message": message})
    assert call(said="ওষুধ শেষ")["message"] == "Ma reported a problem. Please call."


def test_problem_message_may_name_what_the_parent_named(model):
    model({"heard": "problem", "message": "Ma says Amlodipine has run out."})
    assert call(said="amlodipine শেষ")["message"] == "Ma says Amlodipine has run out."
    assert call(said="শেষ", items=ITEMS[:1])["message"] == "Ma says Amlodipine has run out."


def test_not_yet_offers_callback_first(model):
    model({"heard": "not_yet", "goodbye": "আচ্ছা।"})
    result = call()
    assert (result["say"], result["done"], result["outcome"]) == (BN.offer, False, None)


@pytest.mark.parametrize(
    ("given", "expected"),
    [(None, 30), ("soon", 30), (True, 30), (False, 30), (-5, 30), (10**9, 30), (60, 60), (240, 240)],
)
def test_callback_minutes_after_offer(model, given, expected):
    model({"heard": "not_yet", "callback_minutes": given})
    result = call("opening", BN.offer)
    assert result["callback_minutes"] == expected
    assert result["message"] == "Ma says they have not taken their blood pressure and fever medicines yet."


@pytest.mark.parametrize(
    ("minutes", "when"),
    [(30, "আধ ঘণ্টা পরে"), (60, "এক ঘণ্টা পরে"), (15, "পনেরো মিনিট পরে"), (37, "একটু পরে")],
)
def test_call_back_goodbye_promises_our_call_and_the_time(model, minutes, when):
    model({"heard": "not_yet", "goodbye": "পরে কথা বলব।", "callback_minutes": minutes})
    assert f"{when} আবার ফোন করব।" in call("opening", BN.offer)["say"]


@pytest.mark.parametrize("lang", config.LANGUAGES)
def test_every_call_back_line_formats(lang):
    for minutes in (30, 37):
        assert "{" not in conversation._will_call(lang, minutes)


def test_refused_callback(model):
    model({"heard": "not_yet", "goodbye": "আমি আবার ফোন করব।", "callback_minutes": 0})
    result = call("opening", BN.offer)
    assert (result["say"], result["callback_minutes"]) == (BN.noted, None)


@pytest.mark.parametrize("agent_turns", [("opening",), ("opening", BN.offer)])
def test_callback_not_allowed_is_never_offered(model, agent_turns):
    model({"heard": "not_yet", "goodbye": "আমি আবার ফোন করব।", "callback_minutes": 60})
    result = call(*agent_turns, callback_allowed=False)
    assert (result["done"], result["say"], result["callback_minutes"]) == (True, BN.noted, None)


def test_unclear_after_offer_repeats_the_offer(model):
    model({"heard": "unclear"})
    assert call("opening", BN.offer)["say"] == BN.offer


@pytest.mark.parametrize(
    "raw",
    ["no JSON", "{broken", "[1]", {"heard": "maybe"}, {"heard": "unclear"}, sarvam.SarvamError("429")],
)
def test_unusable_unclear_or_failed_reply_asks_again(model, raw):
    model(raw)
    result = call()
    assert (result["say"], result["done"], result["outcome"]) == (BN.ask_again, False, None)


@pytest.mark.parametrize("raw", ["not json", {"heard": "which"}, sarvam.SarvamError("down")])
def test_forced_end_when_turns_are_used_up(model, raw):
    model(raw)
    result = call(*["again"] * (config.MAX_AGENT_TURNS - 1))
    assert (result["say"], result["done"], result["outcome"]) == (BN.closing, True, "problem")
    assert result["message"].startswith("Could not confirm that Ma took")


def test_forced_end_without_callback_consent(model):
    model({"heard": "not_yet"})
    result = call(*["again"] * (config.MAX_AGENT_TURNS - 1))
    assert (result["say"], result["outcome"], result["callback_minutes"]) == (BN.noted, "not_yet", None)


@pytest.mark.parametrize("said", ["মনে পড়ছে না", "খেয়েছি কি না জানি না"])
def test_not_remembering_ends_the_call_as_a_problem(model, said):
    model({"heard": "unsure", "items": {"1": "unknown", "2": "unknown"}})
    result = call(said=said)
    assert (result["say"], result["done"], result["outcome"]) == (BN.closing, True, "problem")
    assert result["message"] == (
        "Ma could not remember whether they took their blood pressure and fever medicines. Please call."
    )


def test_unsure_about_one_medicine_names_only_that_one(model):
    model({"heard": "unsure", "items": {"1": "taken", "2": "unknown"}})
    assert call()["message"] == "Ma could not remember whether they took their fever medicine. Please call."


@pytest.mark.parametrize("heard", ["taken", "not_yet"])
def test_one_taken_and_one_not_is_a_problem_naming_both(model, heard):
    model({"heard": heard, "items": {"1": "taken", "2": "not_taken"}, "goodbye": "ধন্যবাদ।"})
    result = call()
    assert (result["say"], result["outcome"]) == (BN.closing, "problem")
    assert result["message"] == (
        "Ma says they took their blood pressure medicine but not their fever medicine. Please call."
    )


@pytest.mark.parametrize("items", [{"1": "taken", "2": "unknown"}, {"1": "taken"}, None, "junk"])
def test_taken_needs_every_medicine(model, items):
    model({"heard": "taken", "items": items})
    result = call()
    assert (result["say"], result["done"], result["model_ok"]) == (BN.ask_again, False, True)


def test_all_not_taken_is_not_yet_whatever_the_one_word_reading_says(model):
    model({"heard": "taken", "items": {"1": "not_taken", "2": "not_taken"}})
    assert call()["say"] == BN.offer


def test_yes_to_the_call_back_offer_is_not_about_the_medicine(model):
    model({"heard": "not_yet", "items": BOTH_TAKEN, "callback_minutes": 30})
    assert call("opening", BN.offer, said="হ্যাঁ")["outcome"] == "not_yet"


@pytest.mark.parametrize(
    "said", ["हाँ", "हां।", "जी", "आच्छा", "হ্যাঁ।", "ও।", "আচ্ছা।", "হুঁ", "Hmm...", "OK", "हाँ जी", "ठीक है।"]
)
def test_a_bare_yes_or_filler_is_confirmed_first(model, said):
    model(AssertionError("the model must not be asked"))
    result = call(said=said)
    assert (result["say"], result["done"], result["outcome"]) == (BN.confirm, False, None)


@pytest.mark.parametrize("said", ["হ্যাঁ খেয়েছি", "हाँ ले ली", "না", "नहीं"])
def test_yes_with_a_verb_needs_no_confirmation(model, said):
    model({"heard": "taken", "items": BOTH_TAKEN})
    assert call(said=said)["outcome"] == "taken"


def test_a_second_clear_yes_is_believed(model):
    model(AssertionError("the model must not be asked"))
    result = call("opening", BN.confirm, said="হ্যাঁ।")
    assert (result["done"], result["outcome"]) == (True, "taken")


def test_a_second_mumble_is_not(model):
    model(AssertionError("the model must not be asked"))
    assert call("opening", BN.confirm, said="ও।")["say"] == BN.ask_again


def test_a_bare_yes_on_the_last_turn_is_not_taken(model):
    model(AssertionError("the model must not be asked"))
    result = call(*["again"] * (config.MAX_AGENT_TURNS - 1), said="হ্যাঁ")
    assert (result["outcome"], result["say"]) == ("problem", BN.closing)


@pytest.mark.parametrize("raw", [sarvam.SarvamError("429"), "no JSON", {"heard": "maybe"}])
def test_a_failed_judgement_is_told_apart_from_unclear(model, raw):
    model(raw)
    assert call()["model_ok"] is False
    model({"heard": "unclear"})
    assert call()["model_ok"] is True
