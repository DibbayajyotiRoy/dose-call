"""Thin Sarvam HTTP client: documents, speech, chat, translation and decisions."""
import base64
import json
import logging
import re
import time

import httpx

from app import config

log = logging.getLogger(__name__)

STT_MODEL = "saaras:v4"
TTS_MODEL = "bulbul:v3"
TTS_SPEAKER = "suhani"  # warm female voice, Sarvam's documented pick for both Hindi and Bengali
TTS_PACE = 0.9          # slightly slow for elderly listeners
TRANSLATE_MODEL = "sarvam-translate:v1"
DETECT_MODEL = "mayura:v1"  # the translation model that accepts source "auto"
DICTATE_MODEL = "dictate-v1"
DICTATE_RULES = """The speaker is leaving a message for someone in their family. Write only that message, spoken straight to the parent in the speaker's own voice and in the language they spoke. Drop any request to pass it on, such as "tell Ma that" or "মাকে বলো". Example: "Tell Ma I'll visit on Sunday" becomes "I'll visit on Sunday." Add nothing and change no fact."""
DECISION_MODEL = "sarvam-prism"
CHAT_TEMPERATURE = 0.2  # steady judgements and plain wording on a live call

HTTP_TIMEOUT = httpx.Timeout(60.0, connect=10.0)
EXTRACT_POLL_SECONDS = 2
EXTRACT_DEADLINE_SECONDS = 120
DONE_STATUSES = ("completed", "partially_completed")
FAILED_STATUSES = ("failed", "rejected")

MAX_PURPOSE_CHARS = 40
MORNING, AFTERNOON, EVENING, NIGHT = "08:00", "14:00", "18:00", "21:00"

UNREADABLE = "Could not read the prescription. Try a sharper photo."
NO_MEDICINES = "No medicines found in this photo. Is it the page that lists the medicines and when to take them?"
BAD_KEY = "Sarvam rejected the API key. Check SARVAM_API_KEY or ~/.sarvam/credentials."


class SarvamError(RuntimeError):
    """Any failed Sarvam call, with a short message that is safe to show the user."""


# --- transport ---------------------------------------------------------------

def _retry_wait(response: httpx.Response, attempt: int) -> float:
    """Seconds to wait after a 429: Retry-After if it is a number, else backoff; always bounded."""
    try:
        wait = float(response.headers["retry-after"])
    except (KeyError, ValueError):  # ponytail: the HTTP-date form is treated as absent
        wait = config.SARVAM_429_BACKOFF_SECONDS * 2**attempt
    return min(max(wait, 0.0), config.SARVAM_429_MAX_WAIT_SECONDS)


def _request(method: str, path: str, what: str, **kwargs) -> dict:
    """Send one authenticated request and return the JSON body, or raise SarvamError."""
    started = time.monotonic()
    try:
        for attempt in range(config.SARVAM_429_RETRIES + 1):
            response = httpx.request(
                method,
                config.SARVAM_BASE_URL + path,
                headers={"api-subscription-key": config.sarvam_api_key()},
                timeout=HTTP_TIMEOUT,
                **kwargs,
            )
            if response.status_code != 429 or attempt == config.SARVAM_429_RETRIES:
                break
            wait = _retry_wait(response, attempt)
            log.warning("sarvam %s rate limited, retrying in %.1fs", what, wait)
            time.sleep(wait)
    except httpx.HTTPError as exc:
        log.error("sarvam %s network error: %r", what, exc)
        raise SarvamError(f"Could not reach Sarvam ({what}). Check the internet connection.") from exc
    except RuntimeError as exc:  # no API key configured
        log.error("sarvam %s: %s", what, exc)
        raise SarvamError(str(exc)) from exc

    elapsed = time.monotonic() - started
    if not response.is_success:
        log.error("sarvam %s %.1fs %d %s", what, elapsed, response.status_code, response.text[:300])
        if response.status_code in (401, 403):
            raise SarvamError(BAD_KEY)
        raise SarvamError(f"Sarvam {what} failed (HTTP {response.status_code}). Please try again.")
    log.info("sarvam %s %.1fs %d", what, elapsed, response.status_code)
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        log.error("sarvam %s returned an unexpected body (%d bytes)", what, len(response.content))
        raise SarvamError(f"Sarvam {what} returned an unreadable reply.")
    return body


# --- prescription ------------------------------------------------------------

def _text_field(description: str) -> dict:
    return {"type": "string", "description": description}


PRESCRIPTION_SCHEMA = {
    "type": "object",
    "properties": {
        "medicines": {
            "type": "array",
            "description": "Every medicine prescribed, in the order written",
            "items": {
                "type": "object",
                "description": "One prescribed medicine",
                "properties": {
                    "name": _text_field("Medicine name only, without strength or Tab/Cap prefix"),
                    "dose": _text_field("Strength or quantity per dose, e.g. '5 mg' or '10 ml'"),
                    "timing": _text_field(
                        "When to take it, copied exactly as written, e.g. '1-0-1', 'BD', "
                        "'twice daily', 'at night', 'after breakfast'"
                    ),
                    "notes": _text_field("Instructions such as 'after food' or 'for 30 days'"),
                    "purpose": _text_field(
                        "What the medicine is for, only if written on the prescription, else empty"
                    ),
                },
            },
        }
    },
}

_UNIT = r"(\d|½|¼|1/2|1/4)"
_SLOTS = re.compile(rf"(?<![\d/]){_UNIT}\s*-\s*{_UNIT}\s*-\s*{_UNIT}(?:\s*-\s*{_UNIT})?(?![\d/])")

_FREQUENCIES = (  # checked in order; the first match wins
    (r"\b(qid|qds)\b|four times", [MORNING, AFTERNOON, EVENING, NIGHT]),
    (r"\b(tds|tid)\b|thrice|three times", [MORNING, AFTERNOON, NIGHT]),
    (r"\b(bd|bid|bds)\b|twice|two times", [MORNING, NIGHT]),
)
_DAY_PARTS = (
    (r"morning|breakfast", MORNING),
    (r"afternoon|lunch|\bnoon\b", AFTERNOON),
    (r"evening", EVENING),
    (r"night|dinner|supper|bed ?time|\bhs\b", NIGHT),
)
_ONCE_DAILY = r"\bod\b|once|daily|every day"
_AS_NEEDED = r"\b(sos|prn)\b|as needed|when required|if required"
_DAY_NAME = r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?"
# Anything taken less often than daily. "for 1 week" is a duration and must not match.
_NOT_DAILY = "|".join((
    r"\b(?:bi-?)?(?:weekly|monthly)\b|\bfortnightly\b|\b(?:ow|qw|qod|eod)\b",
    r"(?:once|twice|thrice|times?|days?|tab(?:let)?s?|cap(?:sule)?s?|sachets?)\s*"
    r"(?:a|an|per|every|each|in an?|/)\s*(?:week|month|fortnight)\b",
    r"/\s*(?:week|wk|month)\b",
    r"\b(?:every|each)\s+(?:week|month|fortnight|other|alternate|second|\d+\s*(?:days|weeks|months))",
    r"\balt(?:ernate|\.)?\s*(?:day|night)s?\b",
    r"\bonce (?:in|every)\s+(?:\d+|two|three|a)\s*(?:days|weeks?|months?|fortnight)",
    rf"\b{_DAY_NAME}\b",
))
_MEAL = re.compile(
    r"\b(?:before|after|with) (?:food|meals?|breakfast|lunch|dinner)\b|\bempty stomach\b", re.I
)


def _plain(timing: str) -> str:
    """Lower-case timing text with dashes unified and "b.d." written as "bd"."""
    text = re.sub(r"[–—−+]", "-", timing.lower())
    return re.sub(r"(?<=\b[a-z])\.", "", text)


def _is_irregular(text: str) -> bool:
    """True for as-needed or less-than-daily timings, which are never rung daily."""
    plain = _plain(text)
    return bool(re.search(_AS_NEEDED, plain) or re.search(_NOT_DAILY, plain))


def normalise_times(timing: str) -> list[str]:
    """Daily prescription timing ("1-0-1", "BD") -> sorted "HH:MM" list; [] if unknown or not daily."""
    if _is_irregular(timing):
        return []
    text = _plain(timing)

    if slots := _SLOTS.search(text):
        amounts = [amount for amount in slots.groups() if amount is not None]
        clock = [MORNING, AFTERNOON, NIGHT] if len(amounts) == 3 else [MORNING, AFTERNOON, EVENING, NIGHT]
        return [at for at, amount in zip(clock, amounts) if amount != "0"]

    named = [at for pattern, at in _DAY_PARTS if re.search(pattern, text)]
    for pattern, times in _FREQUENCIES:
        if re.search(pattern, text):
            # "BD, morning and evening" keeps the written parts of the day.
            return named if len(named) == len(times) else list(times)
    if named:
        return named
    return [MORNING] if re.search(_ONCE_DAILY, text) else []


def _to_medicine(item: dict) -> dict:
    """One extracted row -> the medicine dict used by the rest of the app."""
    name, dose, timing, notes, purpose = (
        str(item.get(key) or "").strip() for key in ("name", "dose", "timing", "notes", "purpose")
    )
    # "weekly" may land in any column; then the meal words in another must not make it daily.
    irregular = any(_is_irregular(part) for part in (dose, timing, notes))
    times = [] if irregular else normalise_times(timing) or normalise_times(notes)
    if not times and timing:  # keep what we could not parse, so the child can set the time
        notes = ", ".join(part for part in (notes, timing) if part)
    elif (meal := _MEAL.search(timing)) and meal[0].lower() not in notes.lower():
        notes = ", ".join(part for part in (meal[0], notes) if part)
    purpose = purpose[:MAX_PURPOSE_CHARS]
    return {"name": name, "dose": dose, "purpose": purpose, "times": times, "notes": notes}


PURPOSE_PROMPT = """For each medicine name, give the everyday reason a person takes it, in at most three simple English words, such as "blood pressure", "diabetes", "fever", "cholesterol", "acidity" or "pain". Use "" if you are not sure. Reply with one JSON object only, mapping each name exactly as given to its label."""


def _suggest_purposes(medicines: list[dict]) -> None:
    """Fill empty purposes in place with one chat call; leave them empty if that fails."""
    unknown = [medicine for medicine in medicines if not medicine["purpose"]]
    if not unknown:
        return
    names = json.dumps([medicine["name"] for medicine in unknown])
    try:
        raw = chat(
            [{"role": "system", "content": PURPOSE_PROMPT}, {"role": "user", "content": names}],
            json_mode=True,
        )
        labels = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
    except (SarvamError, ValueError) as exc:
        log.warning("no purpose suggestions: %s", exc)
        return
    for medicine in unknown:
        label = labels.get(medicine["name"])
        if isinstance(label, str) and len(label) <= MAX_PURPOSE_CHARS:
            label = label.strip().lower()
            if re.fullmatch(r"[a-z][a-z '&/-]*", label) and label not in ("unsure", "unknown"):
                medicine["purpose"] = label


def _wait_for_extract(job_id: str) -> None:
    """Poll until the extract job finishes; raise SarvamError if it fails or takes too long."""
    deadline = time.monotonic() + EXTRACT_DEADLINE_SECONDS
    while time.monotonic() < deadline:
        job = _request("GET", f"/doc-ai/v1/job/{job_id}/status", "extract status")
        status = str(job.get("status", "")).lower()
        if status in DONE_STATUSES:
            return
        if status in FAILED_STATUSES:
            log.error("sarvam extract job=%s %s %s", job_id, status, str(job)[:300])
            raise SarvamError(UNREADABLE)
        time.sleep(EXTRACT_POLL_SECONDS)
    log.error("sarvam extract job=%s timed out after %ds", job_id, EXTRACT_DEADLINE_SECONDS)
    raise SarvamError("Reading the prescription took too long. Please try again.")


def extract_prescription(data: bytes, filename: str) -> list[dict]:
    """Photo/PDF of a prescription -> [{"name", "dose", "purpose", "times": ["HH:MM"], "notes"}]."""
    started = time.monotonic()
    job = _request(
        "POST",
        "/doc-ai/v1/job/extract",
        "extract submit",
        files={"file": (filename, data)},
        data={"schema": json.dumps(PRESCRIPTION_SCHEMA)},
    )
    job_id = job.get("job_id")
    if not job_id:
        raise SarvamError(UNREADABLE)
    _wait_for_extract(job_id)

    results = _request("GET", f"/doc-ai/v1/job/{job_id}/results", "extract results")
    result = results.get("result")
    rows = result.get("medicines") if isinstance(result, dict) else None
    if not isinstance(rows, list):
        log.error("sarvam extract job=%s unexpected results: %s", job_id, str(results)[:300])
        raise SarvamError(UNREADABLE)
    medicines = [_to_medicine(row) for row in rows if isinstance(row, dict)]
    medicines = [medicine for medicine in medicines if medicine["name"]]
    log.info(
        "sarvam extract job=%s done %.1fs medicines=%d",
        job_id, time.monotonic() - started, len(medicines),
    )
    if not medicines:
        raise SarvamError(NO_MEDICINES)
    _suggest_purposes(medicines)
    return medicines


# --- speech and chat ---------------------------------------------------------

def stt(audio: bytes, filename: str, lang: str) -> str:
    """Speech -> text in the spoken language ("" if nothing was said)."""
    body = _request(
        "POST",
        "/speech-to-text",
        "stt",
        files={"file": (filename, audio)},
        data={"model": STT_MODEL, "language_code": lang},
    )
    return str(body.get("transcript") or "").strip()


def dictate(wav: bytes) -> str:
    """A clip of up to 30 s in any language -> a message to the person called ("" if nothing was said)."""
    body = _request(
        "POST",
        "/v2/dictate",
        "dictate",
        files={"file": ("note.wav", wav, "audio/wav")},
        data={"model": DICTATE_MODEL, "language_code": "auto", "output_rules": DICTATE_RULES},
    )
    # "degraded": the tidying step failed, so only the raw transcript is to be trusted
    text = None if body.get("degraded") else body.get("text")
    message = body.get("output")  # the same words, said to the parent rather than about them
    if text and isinstance(message, dict) and not message.get("degraded"):
        text = message.get("text") or text
    return str(text or body.get("transcript") or "").strip()


def tts(text: str, lang: str) -> bytes:
    """Text -> WAV bytes."""
    body = _request(
        "POST",
        "/text-to-speech",
        "tts",
        json={
            "text": text,
            "language_code": lang,
            "model": TTS_MODEL,
            "speaker": TTS_SPEAKER,
            "pace": TTS_PACE,
        },
    )
    try:
        return base64.b64decode(body["audios"][0], validate=True)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        log.error("sarvam tts reply had no audio: %s", str(body)[:300])
        raise SarvamError("Sarvam returned no audio. Please try again.") from exc


def chat(
    messages: list[dict], json_mode: bool = False, max_tokens: int | None = None, model: str | None = None
) -> str:
    """Chat completion with `model` (default config.CHAT_MODEL) -> the reply text."""
    model = model or config.CHAT_MODEL
    payload: dict = {"model": model, "messages": messages, "temperature": CHAT_TEMPERATURE}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    # Sarvam's own models are on /v1, the Token Factory open-weight ones on /v2.
    version = "v1" if model.startswith("sarvam-") else "v2"
    if model.startswith(config.REASONING_OFF_MODELS):  # they think by default: far too slow on a call
        payload["reasoning_effort"] = "none"
    body = _request("POST", f"/{version}/chat/completions", "chat", json=payload)
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        content = None
    if not isinstance(content, str) or not content.strip():
        log.error("sarvam chat reply had no content, keys=%s", list(body))
        raise SarvamError("Sarvam returned an empty reply. Please try again.")
    return content.strip()


# --- translation and decisions -----------------------------------------------

def _reply_text(body: dict, key: str, what: str) -> str:
    text = body.get(key)
    if not isinstance(text, str) or not text.strip():
        log.error("sarvam %s reply had no text, keys=%s", what, list(body))
        raise SarvamError(f"Sarvam {what} returned an empty reply. Please try again.")
    return text.strip()


def translate(text: str, source_lang: str, target_lang: str = "en-IN") -> str:
    """Translate one short line, e.g. what the parent said -> English.

    At most 2000 characters, or 1000 with source "auto" (the language is detected).
    """
    if not text.strip() or source_lang == target_lang:
        return text.strip()
    body = _request(
        "POST",
        "/translate",
        "translate",
        json={
            "input": text,
            "source_language_code": source_lang,
            "target_language_code": target_lang,
            "model": DETECT_MODEL if source_lang == "auto" else TRANSLATE_MODEL,
        },
    )
    translated = _reply_text(body, "translated_text", "translate")
    # "Translating" a line that is already in the target language rewrites it, and can change what
    # it says. Keep it, unless it is an Indian language typed in English letters.
    if source_lang == "auto" and body.get("source_language_code") == target_lang:
        letters = [char for char in text if char.isalpha()]
        if target_lang == "en-IN" or sum(char.isascii() for char in letters) * 2 < len(letters):
            return text.strip()
    return translated


def transliterate(text: str, target_lang: str) -> str:
    """Latin-script text (a medicine name) written in the script of target_lang."""
    body = _request(
        "POST",
        "/transliterate",
        "transliterate",
        json={"input": text, "source_language_code": "en-IN", "target_language_code": target_lang},
    )
    return _reply_text(body, "transliterated_text", "transliterate")


def decide(state: str | dict, questions: dict) -> dict:
    """Sarvam Prism: {question id: {"type", "choice"/"noul"/"score", "probabilities"...}}."""
    body = _request(
        "POST",
        "/v2/systemone",
        "decide",
        json={"model": DECISION_MODEL, "state": state, "questions": questions},
    )
    answers = body.get("answers")
    if not isinstance(answers, dict):
        log.error("sarvam decide reply had no answers: %s", str(body)[:300])
        raise SarvamError("Sarvam decide returned an empty reply. Please try again.")
    return answers
