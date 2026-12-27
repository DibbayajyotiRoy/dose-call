"""How the parent sounded on a finished call: mood, intent and whether someone must act now.

One Sarvam Prism request per call, made after the result is saved (app.calls). It only reads; what
an urgent answer changes is decided there. Anything Prism is unsure of is None, never a guess.
The parent's words are never logged.
"""
import logging

from app import config, sarvam

log = logging.getLogger(__name__)

MOODS = {
    "calm": "Ordinary, neutral or matter-of-fact; no clear feeling",
    "happy": "Pleased, cheerful, grateful or enjoying the talk",
    "sad": "Low, lonely, tearful, or missing someone",
    "worried": "Anxious, afraid or unsure about something",
    "upset": "Angry, irritated or fed up, for example with being asked or called",
    "unwell": "Physically ill, in pain, weak or dizzy",
}
INTENTS = {
    "taken": "Says the medicine due now was taken",
    "not_yet": "Has not taken it yet, or will take it later",
    "needs_help": "Needs someone's help: feeling ill, an emergency, medicine run out or lost, or "
                  "confused about what to take",
    "wants_child": "Wants their son or daughter: to talk to them, or to be called or visited",
    "refuses_calls": "Does not want these calls, or refuses to talk",
    "unclear": "None of these: greetings, other talk, someone else answering, or it cannot be told",
}
URGENT = (
    "Does the person on the phone need emergency help right now? Yes for any of these happening to "
    "them now or just now: chest pain, trouble breathing, fainting, a fall, signs of a stroke, heavy "
    "bleeding, an overdose, wanting to harm or kill themselves, or asking for emergency help. No for "
    "an ordinary dizzy spell, ache or tiredness, something that happened long ago and is over, or an "
    "emergency of another person, a neighbour or a programme on television."
)
QUESTIONS = {
    "mood": {"type": "choice", "instructions": "How does the parent sound on this call?", "criteria": MOODS},
    "intent": {
        "type": "choice",
        "instructions": "What does the parent mean, taking the whole call together? Later words win.",
        "criteria": INTENTS,
    },
    "urgent": {"type": "noul", "instructions": URGENT},
}


def exchanges(transcript: list[dict]) -> list[dict]:
    """Each thing the parent said, with the assistant's line before it. Silence is left out."""
    found, asked = [], ""
    for line in transcript:
        if line["role"] == "agent":
            asked = line["text"].removesuffix(line.get("note", "")).rstrip()  # the note is the child's
        elif line["text"]:
            found.append({"assistant": asked, "parent": line["text"]})
    return found


def ask(transcript: list[dict]) -> dict:
    """Prism's raw answers. SarvamError if it fails."""
    return sarvam.decide({"call": exchanges(transcript)}, QUESTIONS)


def judge(answers: dict) -> dict:
    """{"mood", "intent", "urgent"} from raw answers, each None below the confidence we trust."""
    reading = {}
    for name, options in (("mood", MOODS), ("intent", INTENTS)):
        answer = answers[name]
        choice = answer["choice"]
        sure = choice in options and answer["probabilities"][choice] >= config.FEELING_MIN_CONFIDENCE
        reading[name] = choice if sure else None
    yes = answers["urgent"]["noul"]
    reading["urgent"] = True if yes >= config.URGENT_YES else False if yes <= config.URGENT_NO else None
    return reading


def read(transcript: list[dict]) -> dict | None:
    """The reading of a call, or None if the parent said nothing or Prism gave no usable answer."""
    if not exchanges(transcript):
        return None
    try:
        return judge(ask(transcript))
    except (sarvam.SarvamError, KeyError, TypeError) as error:
        log.warning("call not classified: %s", type(error).__name__)
        return None
