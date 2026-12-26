"""Sarvam Prism as the outcome judge, for `docs.evals.run --judge prism`.

It replaces only the chat model's reading of the parent's words; conversation.py still decides.
Prism picks from fixed options, so it words no goodbye or problem summary and cannot read
"call me in two hours".
"""
from app import conversation, sarvam

HEARD = {
    "problem": "Tablets finished, lost or missing; feeling unwell; a side effect; confused about the "
               "dose; or any question about what to do or how much to take",
    "which": "Asks which medicine is meant or what it is called",
    "unsure": "Does not remember, or is not sure, whether they took it",
    "taken": "Says they took it, all of it or some of it",
    "not_yet": "Has not taken it or will take it later; or answers whether to call back",
    "unclear": "Hello, who is this, cannot hear, silence, noise or off topic",
}
ITEM = {
    "taken": "The parent said they took this medicine",
    "not_taken": "The parent said they have not taken this medicine",
    "unknown": "The parent has not said, or does not remember",
}

judged: list[dict] = []  # probabilities of each decision, for choosing a confidence gate


def judge(lang: str, items: list[dict], transcript: list[dict], name: str, offered: bool) -> dict:
    """Same signature and result shape as conversation._judge."""
    state = {
        "medicines": {str(n): f"{i['name']} ({i.get('purpose') or 'unknown'})" for n, i in enumerate(items, 1)},
        "call": [f"{'Assistant' if t['role'] == 'agent' else name}: {t['text'] or '(silence)'}" for t in transcript],
        "parents_last_words": transcript[-1]["text"] or "(silence)",
    }
    questions = {"heard": {
        "type": "choice",
        "instructions": "An assistant phoned an elderly parent to ask whether they took their medicine. "
                        "What do the parent's last words mean?"
                        + (conversation.OFFER_PENDING if offered else ""),
        "criteria": HEARD,
    }}
    for number in state["medicines"]:
        questions[number] = {
            "type": "choice",
            "instructions": f"From everything the parent said, was medicine {number} taken?",
            "criteria": ITEM,
        }
    try:
        answers = sarvam.decide(state, questions)
        heard = answers["heard"]["choice"]
        probability = answers["heard"]["probabilities"][heard]
        per_item = {number: answers[number]["choice"] for number in state["medicines"]}
    except (sarvam.SarvamError, KeyError, TypeError) as exc:
        conversation.log.warning("no usable judgement: %.300s", exc)
        return {}
    judged.append({"said": transcript[-1]["text"], "heard": heard, "p": round(probability, 3),
                   "items": per_item})
    return {"heard": heard, "items": per_item}
