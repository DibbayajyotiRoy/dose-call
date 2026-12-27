"""'Try a sample family': an account with no sign-up and a week of calls already in it.

Everything here is made up and written straight to the store: no model and no network is used.
"""
import logging
from datetime import date, datetime, time, timedelta

from app import accounts, calls, config, store, summary, usage

log = logging.getLogger(__name__)

CHILD = "Riya"
DAYS = 5  # past days of calls, besides today's: all stay in the week's view until the family is gone


def _medicine(name: str, dose: str, purpose: str, at: str) -> dict:
    return {"name": name, "dose": dose, "purpose": purpose, "times": [at], "notes": ""}


# A call: (outcome, message, mood, intent, what was said). Agent lines are text, the parent's
# are (words, English or None).
MA_ASKS = "नमस्ते माँ, मैं रिया की AI सहायक हूँ। क्या आपने {} की दवा ले ली?"
BABA_ASKS = "Hello Baba, I am Riya's AI assistant. Have you taken your {} medicine?"
PEOPLE = (
    {
        "relation": "mother", "parent_name": "Ma", "lang": "hi-IN",
        "medicines": [
            _medicine("Amlodipine", "5 mg", "blood pressure", "09:00"),
            _medicine("Metformin", "500 mg", "sugar", "14:00"),
            _medicine("Atorvastatin", "10 mg", "cholesterol", "21:00"),
        ],
        "asks": MA_ASKS,
        "words": {"09:00": "ब्लड प्रेशर", "14:00": "शुगर", "21:00": "कोलेस्ट्रॉल"},
        "taken": [
            ("calm", [("हाँ, ले ली।", "Yes, I took it."), "बहुत अच्छा, धन्यवाद। अपना ध्यान रखिए।"]),
            ("happy", [("हाँ बेटा, खाने के बाद ले ली।", "Yes dear, I took it after food."),
                       "अच्छी बात है, धन्यवाद। अपना ख़याल रखिए।"]),
        ],
        "others": {  # (days ago, dose time)
            (4, "21:00"): None,  # nobody picked up
            (2, "14:00"): ("not_yet", "Ma has not taken the sugar medicine yet: lunch is not done.", "calm", "not_yet", [
                ("अभी नहीं, खाना खाकर लूँगी।", "Not yet, I will take it after eating."),
                "ठीक है, खाने के बाद ले लीजिए। अपना ध्यान रखिए।",
            ]),
            (1, "09:00"): ("problem", "Ma took it, but says the blood pressure tablets are almost finished.", "worried", "needs_help", [
                ("ले ली, पर अब दो ही गोलियाँ बची हैं।", "I took it, but only two tablets are left."),
                "ठीक है, मैं रिया को बता दूँगी। अपना ध्यान रखिए।",
            ]),
        },
        "summary": "Ma took most doses this week. On {day1} morning Ma said the blood pressure tablets are almost finished.",
    },
    {
        "relation": "father", "parent_name": "Baba", "lang": "en-IN",
        "medicines": [
            _medicine("Telmisartan", "40 mg", "blood pressure", "08:00"),
            _medicine("Calcium with vitamin D3", "500 mg", "bones", "20:00"),
        ],
        "asks": BABA_ASKS,
        "words": {"08:00": "blood pressure", "20:00": "bone"},
        "taken": [
            ("calm", [("Yes, I have taken it.", None), "Very good, thank you. Take care."]),
            ("happy", [("Yes, just now, with my tea.", None), "That is good, thank you. Take care."]),
        ],
        "others": {
            (3, "20:00"): ("not_yet", "Baba had not taken the bone medicine yet.", "calm", "not_yet", [
                ("Not yet. I will take it after dinner.", None),
                "All right, please take it after dinner. Take care.",
            ]),
        },
        "summary": "Baba took every dose but one this week. On {day3} evening Baba had not taken the bone medicine yet.",
    },
)


def create(address: str, tz: str, agent: str, source: str) -> tuple[str, str]:
    """A new sample family: (session token, username)."""
    token, username, account = accounts.new_guest(address, tz, agent, source)
    try:
        now = config.now()
        for slot, person in enumerate(PEOPLE, 1):
            with store.as_account(accounts.space_of(account, str(slot))):
                _seed(person, now)
        with store.as_account(account):
            usage.record("tried_sample")
    except Exception:
        accounts.remove_guest(account)  # half a family is no sample
        raise
    return token, username


def _seed(person: dict, now: datetime) -> None:
    today = now.date()
    family = {key: person[key] for key in ("relation", "parent_name", "lang")}
    store.current().save_setup(
        family | {"child_name": CHILD, "phone": "", "child_phone": ""}, person["medicines"],
        _stamp(datetime.combine(today - timedelta(days=DAYS), time())),
    )
    for ago in range(DAYS, -1, -1):
        day = today - timedelta(days=ago)
        for number, medicine in enumerate(person["medicines"]):
            _call(person, medicine, day, ago, now, person["taken"][(ago + number) % 2])
    summary.seed(person["summary"].format(
        day1=f"{today - timedelta(days=1):%A}", day3=f"{today - timedelta(days=3):%A}",
    ))


def _call(person: dict, medicine: dict, day: date, ago: int, now: datetime, taken: tuple) -> None:
    at = medicine["times"][0]
    rang = datetime.combine(day, time.fromisoformat(at))
    ended = rang + timedelta(minutes=1)
    if ended > now:  # nothing in the future
        return
    name, mood = person["parent_name"], taken[0]
    other = person["others"].get((ago, at), (
        "taken", f"{name} took the {medicine['purpose']} medicine.", mood, "taken", taken[1],
    ))
    if other is None:
        status, outcome, mood, intent, said = "unanswered", "unanswered", None, None, []
        message = f"{name} didn't answer the {at} call."
    else:
        outcome, message, mood, intent, said = other
        status = "done"
        said = [person["asks"].format(person["words"][at]), *said]
    calls.seed({
        "date": day.isoformat(), "dose_time": at, "items": [calls.to_item(medicine)],
        "status": status, "outcome": outcome, "message": message, "mood": mood, "intent": intent,
        "urgent": False if said else None, "transcript": [_line(line) for line in said],
        "created_at": _stamp(rang), "updated_at": _stamp(ended),
    }, ended="" if said else "no_answer")


def _line(said: str | tuple) -> dict:
    if isinstance(said, str):
        return {"role": "agent", "text": said}
    words, english = said
    return {"role": "parent", "text": words, **({"en": english} if english else {})}


def _stamp(at: datetime) -> str:
    return at.strftime(config.TIMESTAMP)
