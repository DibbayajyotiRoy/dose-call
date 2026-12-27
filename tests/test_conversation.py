"""Conversation rules, with the model faked (no network)."""
import json

import pytest

from app import config, conversation, sarvam

ITEMS = [
    {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"},
    {"name": "Paracetamol", "dose": "650 mg", "purpose": "fever"},
]
_BN, _CHILD = conversation.PHRASES["bn-IN"], conversation.TALK["bn-IN"].child  # no name given
BN = _BN._replace(closing=_BN.closing.format(child=_CHILD), noted=_BN.noted.format(child=_CHILD))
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
    assert result["say"] == "প্রেশারের ওষুধ Amlodipine, জ্বরের ওষুধ Paracetamol। তাহলে, খেয়েছেন কি?"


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
    assert result["say"].endswith(BN.closing)  # after the answer, if they asked something
    assert (result["done"], result["outcome"]) == (True, "problem")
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


# --- the parent talks back ---------------------------------------------------

TALK = conversation.TALK["bn-IN"]
TIMED = [
    {**ITEMS[0], "times": ["08:00", "21:00"], "notes": "after food"},
    {**ITEMS[1], "times": ["14:30"], "notes": ""},
]
UNKNOWN = TALK.unknown.format(child=TALK.child)
INVENTED = "দুটো খেয়ে নিন"  # what a model might write; it must never be spoken


def asked(question: str, heard: str = "question", **extra) -> dict:
    """A judgement of a parent who asked something, with stray model text that must be ignored."""
    return {"heard": heard, "question": question, "say": INVENTED, "answer": INVENTED} | extra


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("which", "প্রেশারের ওষুধ Amlodipine, জ্বরের ওষুধ Paracetamol।"),
        ("purpose", "Amlodipine হলো প্রেশারের ওষুধ। Paracetamol হলো জ্বরের ওষুধ।"),
        ("when", "প্রেশারের ওষুধ: সকাল আটটা আর রাত নটা। জ্বরের ওষুধ: দুপুর আড়াইটে।"),
        ("food", f"প্রেশারের ওষুধ: খাবার পরে। {UNKNOWN}"),
        ("who", TALK.who.format(child=TALK.child)),
        ("tell", TALK.tell_ack.format(child=TALK.child)),  # given as the kind of question
        ("chat", TALK.chat),
    ],
)
def test_a_question_is_answered_from_fixed_lines_then_asked_again(model, question, answer):
    model(asked(question))
    result = call(items=TIMED, said="প্রশ্ন")
    assert result["say"] == f"{answer} {TALK.reask}"
    assert (result["done"], result["outcome"], result["message"]) == (False, None, None)


def test_the_next_time_is_said_first(model):
    model(asked("when"))
    say = call(items=TIMED[:1], now="09:15")["say"]
    assert say.startswith("প্রেশারের ওষুধ: রাত নটা আর সকাল আটটা।")


@pytest.mark.parametrize("question", ["when", "food", "purpose"])
def test_a_fact_nobody_entered_is_left_to_the_child(model, question):
    items = [{"name": "Zincovit", "dose": "", "purpose": ""}]
    model(asked(question))
    assert call(items=items)["say"] == f"{UNKNOWN} {TALK.reask}"
    model({"heard": "taken", "items": {"1": "taken"}})
    message = call("opening", f"{UNKNOWN} {TALK.reask}", items=items)["message"]
    assert "not written here" in message


@pytest.mark.parametrize("notes", ["", "for 30 days", "before food at night, after food in the morning"])
def test_meal_instruction_is_only_what_the_notes_clearly_say(notes):
    assert conversation._meal("bn-IN", {"notes": notes}) == ""


@pytest.mark.parametrize(
    ("lang", "at", "spoken"),
    [
        ("bn-IN", "08:00", "সকাল আটটা"), ("bn-IN", "21:00", "রাত নটা"), ("bn-IN", "08:15", "সকাল সোয়া আটটা"),
        ("bn-IN", "08:30", "সকাল সাড়ে আটটা"), ("bn-IN", "12:45", "দুপুর পৌনে একটা"),
        ("bn-IN", "13:30", "দুপুর দেড়টা"), ("bn-IN", "18:05", "সন্ধে ছটা বেজে পাঁচ মিনিট"),
        ("bn-IN", "00:00", "রাত বারোটা"),
        ("hi-IN", "08:00", "सुबह आठ बजे"), ("hi-IN", "14:30", "दोपहर ढाई बजे"), ("hi-IN", "20:45", "रात पौने नौ बजे"),
        ("hi-IN", "13:15", "दोपहर सवा एक बजे"), ("hi-IN", "07:30", "सुबह साढ़े सात बजे"),
        ("hi-IN", "22:10", "रात दस बजकर दस मिनट"),
        ("en-IN", "08:00", "eight in the morning"), ("en-IN", "21:30", "nine thirty at night"),
        ("en-IN", "13:05", "one oh five in the afternoon"), ("en-IN", "18:59", "six fifty nine in the evening"),
        ("ta-IN", "08:30", "08:30 மணிக்கு"),
    ],
)
def test_times_are_said_in_words(lang, at, spoken):
    assert conversation._spoken_time(lang, at) == spoken


@pytest.mark.parametrize("lang", config.LANGUAGES)
def test_every_time_and_talk_line_formats(lang):
    for hour in range(24):
        for minute in range(60):
            assert "{" not in conversation._spoken_time(lang, f"{hour:02}:{minute:02}")
    for question in conversation.QUESTIONS:
        if question not in ("which", "purpose", "when", "food", "tell"):
            assert "{" not in conversation._answer(question, lang, ITEMS, "Riya", "")


@pytest.mark.parametrize("lang", config.LANGUAGES)
def test_only_answers_end_like_the_re_ask(lang):
    """Answered questions are counted from the transcript by this ending."""
    reask = conversation.TALK[lang].reask
    for line in conversation.PHRASES[lang]:
        for text in line if isinstance(line, tuple) else (line,):
            assert not text.format(name="x", medicines="x", when="x", child="x").endswith(reask)


def test_answered_and_taken_records_the_outcome_and_ends(model):
    model(asked("when", "taken", items=BOTH_TAKEN))
    result = call(items=TIMED, said="হ্যাঁ খেয়েছি, কিন্তু রাতেরটা কখন?")
    assert (result["done"], result["outcome"]) == (True, "taken")
    assert "রাত নটা" in result["say"] and result["say"].endswith(BN.thanks)


def test_answered_and_not_yet_offers_the_call_back_then_keeps_it(model):
    model(asked("purpose", "not_yet"))
    first = call()
    assert first["say"].endswith(BN.offer) and first["say"].startswith("Amlodipine হলো")
    model(asked("who"))
    again = call("opening", first["say"])
    assert again["say"] == f"{TALK.who.format(child=TALK.child)} {BN.offer}"
    model(asked("chat", "not_yet", callback_minutes=60))
    end = call("opening", first["say"])
    assert (end["outcome"], end["callback_minutes"]) == ("not_yet", 60)
    assert end["say"].startswith(TALK.chat)


def test_silence_after_an_answered_offer_repeats_the_offer(model):
    model(AssertionError("the model must not be asked"))
    assert call("opening", f"{TALK.chat} {BN.offer}", said="")["say"] == BN.offer


ACK = TALK.tell_ack.format(child="রিয়া")


def test_a_message_for_the_child_is_carried_into_the_final_message(model):
    model(asked("tell", "taken", items=BOTH_TAKEN, tell="please call me tonight."))
    result = call(child_name="রিয়া")
    assert result["say"].startswith(ACK)
    assert result["message"] == (
        "Ma says they have taken their blood pressure and fever medicines. "
        "Ma also asked: please call me tonight."
    )


def test_an_earlier_message_survives_a_turn_settled_without_the_model(model):
    model({"heard": "unclear", "tell": "please call me tonight"})
    result = call("opening", f"{ACK} {TALK.reask}", BN.confirm, child_name="রিয়া", said="হ্যাঁ")
    assert result["outcome"] == "taken"
    assert result["message"].endswith("Ma also asked: please call me tonight.")


@pytest.mark.parametrize("tell", ["", None, "আমাকে ফোন করো", "x" * 300, "bring Amlodipine"])
def test_a_message_that_cannot_be_trusted_is_still_flagged(model, tell):
    model({"heard": "taken", "items": BOTH_TAKEN, "tell": tell})
    message = call("opening", f"{ACK} {TALK.reask}", child_name="রিয়া")["message"]
    assert message.endswith("Ma also asked me to pass something on. Please call.")


def test_nothing_is_relayed_unless_the_agent_said_it_would(model):
    model({"heard": "taken", "items": BOTH_TAKEN, "tell": "which medicine?"})
    assert "also asked" not in call()["message"]


@pytest.mark.parametrize("question", ["", "which", "when", "food", "purpose", "tell"])
def test_medical_questions_get_the_fixed_problem_line_and_nothing_else(model, question):
    model(asked(question, "problem", message="Ma asked about taking two tablets."))
    result = call(items=TIMED, said="ডাক্তার বলেছিল দুটো খেতে, খাব?")
    assert (result["say"], result["done"], result["outcome"]) == (BN.closing, True, "problem")
    assert result["message"] == "Ma asked about taking two tablets."


def test_only_so_many_questions_are_answered(model):
    # after the call-back offer, which does not use up the times the medicine may be asked about
    answered = f"{TALK.chat} {BN.offer}"
    child_calls = f"{TALK.child_calls.format(child=TALK.child)} {BN.offer}"
    model(asked("who"))
    turns = ["opening", *[answered] * (config.MAX_QUESTIONS - 1)]
    assert call(*turns)["say"] != child_calls
    assert call(*turns, answered)["say"] == child_calls
    over = call(*turns, answered, child_calls, *[child_calls] * config.MAX_AGENT_TURNS)
    assert (over["done"], over["outcome"]) == (True, "problem")
    assert over["message"].endswith("Ma had more questions. Please call.")


def test_after_the_cap_a_clear_answer_is_still_recorded(model):
    child_calls = f"{TALK.child_calls.format(child=TALK.child)} {TALK.reask}"
    model({"heard": "taken", "items": BOTH_TAKEN})
    result = call("opening", child_calls)
    assert (result["outcome"], result["say"] in BN.thanks) == ("taken", True)


@pytest.mark.parametrize("lang", config.LANGUAGES)
def test_the_disclosure_names_the_child(model, lang):
    model(sarvam.SarvamError("down"))
    text = conversation.opening("Ma", lang, ITEMS, child_name="Riya")
    assert text.startswith(conversation.TALK[lang].disclosure.format(name="Ma", child="Riya"))
    assert "Riya" in text and "AI" in text and "{" not in text


def test_a_question_can_be_asked_without_the_new_arguments(model):
    model(asked("who"))
    result = conversation.reply("bn-IN", ITEMS, [{"role": "agent", "text": "x"}, {"role": "parent", "text": "কে?"}])
    assert TALK.child in result["say"]


@pytest.mark.parametrize("kind", ["which", "tell", "chat"])
def test_a_question_kind_given_as_what_was_heard_still_counts(model, kind):
    model({"heard": kind, "question": ""})
    result = call()
    assert result["model_ok"] is True and result["say"].endswith(TALK.reask)


def test_a_message_for_the_child_is_acknowledged_from_the_flag_alone(model):
    model({"heard": "question", "question": "", "for_child": True, "tell": "call me"})
    assert call()["say"] == f"{TALK.tell_ack.format(child=TALK.child)} {TALK.reask}"


def test_an_earlier_question_carried_over_by_the_model_is_not_answered_again(model):
    model(asked("who", "not_yet", asks=False, callback_minutes=60))
    earlier = f"{TALK.who.format(child=TALK.child)} {BN.offer}"
    result = call("opening", earlier)
    assert result["outcome"] == "not_yet" and TALK.who.format(child=TALK.child) not in result["say"]
    assert TALK.who.format(child=TALK.child) in call("opening", BN.offer)["say"]  # first time: answered


@pytest.mark.parametrize(("question", "answer"), [("who", TALK.who.format(child=TALK.child)), ("chat", "")])
def test_passing_on_a_message_does_not_swallow_a_question(model, question, answer):
    model(asked(question, for_child=True, tell="call me"))
    ack = TALK.tell_ack.format(child=TALK.child)
    assert call()["say"] == " ".join(filter(None, (ack, answer, TALK.reask)))


def test_the_message_is_read_from_the_turn_that_said_it(monkeypatch):
    seen = []

    def chat(messages, **kwargs):
        seen.append(messages[-1]["content"])
        latest = "please call me" if "শেষ কথা" in messages[-1]["content"].split("last words:")[1] else ""
        return json.dumps({"heard": "taken", "items": BOTH_TAKEN, "tell": latest})

    monkeypatch.setattr(sarvam, "chat", chat)
    transcript = [
        {"role": "agent", "text": "opening"}, {"role": "parent", "text": "শেষ কথা"},
        {"role": "agent", "text": f"{TALK.tell_ack.format(child=TALK.child)} {TALK.reask}"},
        {"role": "parent", "text": "খেয়েছি"},
    ]
    result = conversation.reply("bn-IN", ITEMS, transcript, parent_name="Ma")
    assert result["message"].endswith("Ma also asked: please call me.")
    assert len(seen) == 2


def test_a_request_carried_over_by_the_model_is_acknowledged_once(model):
    model({"heard": "taken", "items": BOTH_TAKEN, "for_child": True, "tell": "call me"})
    result = call("opening", f"{ACK} {TALK.reask}", child_name="রিয়া")
    assert ACK not in result["say"] and result["message"].endswith("Ma also asked: call me.")


def test_a_message_written_about_the_parent_is_not_named_twice(model):
    model({"heard": "taken", "items": BOTH_TAKEN, "tell": "Ma asked to be called tonight."})
    message = call("opening", f"{ACK} {TALK.reask}", child_name="রিয়া")["message"]
    assert message.endswith("Ma also asked to be called tonight.")


# --- the question is not repeated for ever, and urgent words end the call ----------------------

def _play(model, heard: list[str], value=None) -> list[dict]:
    """A whole call: every reply, until the agent hangs up or the parent runs out of lines."""
    model(value or {"heard": "unclear"})
    transcript, results = [{"role": "agent", "text": "opening"}], []
    for words in heard:
        transcript.append({"role": "parent", "text": words})
        results.append(conversation.reply("bn-IN", ITEMS, transcript, parent_name="Ma"))
        transcript.append({"role": "agent", "text": results[-1]["say"]})
        if results[-1]["done"]:
            break
    return results


@pytest.mark.parametrize(
    ("heard", "value"),
    [
        ([""] * 8, None),
        (["হ্যালো?"] * 8, None),
        (["কে?"] * 8, asked("who")),
        (["", "হ্যাঁ", "হ্যালো?", "হ্যাঁ", ""], None),
    ],
)
def test_the_medicine_question_is_asked_at_most_three_times(model, heard, value):
    results = _play(model, heard, value)
    asks = 1 + sum(not result["done"] for result in results)  # the opening asks too
    assert asks == config.MAX_MEDICINE_ASKS and results[-1]["done"]
    assert results[-1]["outcome"] == "problem"


def test_a_call_back_is_still_offered_after_the_third_time(model):
    model({"heard": "not_yet", "items": {"1": "not_taken", "2": "not_taken"}})
    result = call("opening", BN.ask_again, BN.ask_again, said="পরে খাব")
    assert (result["say"], result["done"]) == (BN.offer, False)


def test_something_urgent_ends_the_call_with_the_112_line(model):
    model({"heard": "problem", "urgent": True, "message": "Ma has chest pain."})
    result = call(said="বুকে খুব ব্যথা হচ্ছে")
    assert (result["say"], result["done"], result["outcome"], result["urgent"]) == (
        TALK.urgent.format(child=TALK.child), True, "problem", True,
    )
    assert result["message"] == f"{conversation.urgent_message('Ma')} Ma has chest pain."


def test_urgent_is_not_dropped_with_an_unusable_reading(model):
    model({"heard": "nonsense", "urgent": True})
    assert call()["urgent"] is True


def test_nothing_more_is_asked_after_something_urgent(model):
    model({"heard": "unclear"})
    line = TALK.urgent.format(child=TALK.child)
    result = call("opening", line, said="হ্যালো")  # the goodbye was talked over
    assert (result["say"], result["done"], result["urgent"]) == (line, True, True)


@pytest.mark.parametrize("lang", config.LANGUAGES)
def test_every_language_has_the_urgent_line(lang):
    line = conversation.TALK[lang].urgent
    assert "112" in line and "{child}" in line


@pytest.mark.parametrize("said", ["বললাম তো, ফোন রাখো।", "फ़ोन रखो!", "Just hang up."])
@pytest.mark.parametrize("heard", ["not_yet", "unclear"])
def test_told_to_hang_up_ends_the_call_with_no_call_back(model, said, heard):
    model({"heard": heard})
    result = call(said=said)
    assert (result["say"], result["done"], result["outcome"]) == (BN.noted, True, "problem")
    assert result["callback_minutes"] is None and "did not want to talk" in result["message"]


@pytest.mark.parametrize("said", ["Please don't hang up.", "फ़ोन मत रखो", "ফোন রাখবেন না"])
def test_asking_us_to_stay_is_not_hanging_up(model, said):
    model({"heard": "unclear"})
    assert call(said=said)["done"] is False


def test_taken_is_still_recorded_when_they_then_hang_up(model):
    model({"heard": "taken", "items": BOTH_TAKEN})
    assert call(said="হ্যাঁ খেয়েছি, ফোন রাখো")["outcome"] == "taken"
