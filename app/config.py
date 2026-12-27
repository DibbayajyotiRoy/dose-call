"""Settings and constants. The only module that reads the environment."""
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent.parent


def load_env(path: Path) -> None:
    """Add the KEY=value lines of a .env file to the environment; what is already set wins."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        name, found, value = line.strip().partition("=")
        if found and not name.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


load_env(ROOT / ".env")

WEB_DIST = ROOT / "web" / "dist"  # the built frontend
DB_PATH = Path(os.environ.get("DOSE_CALL_DB", ROOT / "data.db"))
LOG_LEVEL = os.environ.get("DOSE_CALL_LOG_LEVEL", "INFO")
TIMEZONE = ZoneInfo(os.environ.get("DOSE_CALL_TZ", "Asia/Kolkata"))  # dose times are local to this
TIMESTAMP = "%Y-%m-%d %H:%M:%S"

SARVAM_BASE_URL = "https://api.sarvam.ai"
SARVAM_CREDENTIALS = Path.home() / ".sarvam" / "credentials"

# Languages the parent can be called in (BCP-47 code -> label shown to the child).
LANGUAGES = {
    "hi-IN": "Hindi",
    "bn-IN": "Bengali",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "mr-IN": "Marathi",
    "gu-IN": "Gujarati",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "pa-IN": "Punjabi",
    "od-IN": "Odia",
    "en-IN": "English",
}

# Phone calls through Sarvam Voice Agents (app/phone.py). All optional: see .env.example.
VA_BASE_URL = "https://apps.sarvam.ai/api/outbounds/v1"
VA_ANALYTICS_URL = "https://apps.sarvam.ai/api/analytics/v1"  # call recordings
RECORDING_TIMEOUT_SECONDS = 20
MAX_RECORDING_BYTES = 50 * 1024 * 1024
RECORDING_PART_BYTES = 3 * 1024 * 1024  # base64 of this is well inside Lambda's 6 MB response
VA_API_KEY = os.environ.get("DOSE_CALL_VA_API_KEY", "").strip()
VA_ORG_ID = os.environ.get("DOSE_CALL_VA_ORG_ID", "").strip()
VA_WORKSPACE_ID = os.environ.get("DOSE_CALL_VA_WORKSPACE_ID", "").strip()
VA_APP_ID = os.environ.get("DOSE_CALL_VA_APP_ID", "").strip()
VA_APP_VERSION = os.environ.get("DOSE_CALL_VA_APP_VERSION", "").strip()
VA_CONNECTION_ID = os.environ.get("DOSE_CALL_VA_CONNECTION_ID", "").strip()
VA_AGENT_NUMBER = os.environ.get("DOSE_CALL_VA_AGENT_NUMBER", "").strip()
# The owner's usage page (GET /api/admin/usage) exists only when ADMIN_KEY is set.
ADMIN_KEY = os.environ.get("DOSE_CALL_ADMIN_KEY", "").strip()
# WEB_ORIGIN: the site allowed to call this server from a browser (the Amplify URL).
WEB_ORIGIN = os.environ.get("DOSE_CALL_WEB_ORIGIN", "").strip().rstrip("/")

# Serverless hosting on AWS (deploy/). All empty on a laptop, where SQLite and a WebSocket are used.
STORE = os.environ.get("DOSE_CALL_STORE", "sqlite").strip()         # "sqlite" | "dynamodb"
TABLE = os.environ.get("DOSE_CALL_TABLE", "").strip()                # DynamoDB table name
EVENTS_HTTP = os.environ.get("DOSE_CALL_EVENTS_HTTP", "").strip()    # AppSync Events HTTP host
EVENTS_REALTIME = os.environ.get("DOSE_CALL_EVENTS_REALTIME", "").strip()  # ... realtime host
EVENTS_KEY = os.environ.get("DOSE_CALL_EVENTS_KEY", "").strip()      # ... API key
SESSION_FUNCTION = os.environ.get("DOSE_CALL_SESSION_FUNCTION", "").strip()  # Lambda that holds a call
SERVERLESS = bool(os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))        # running inside Lambda

PUBLIC_URL = os.environ.get("DOSE_CALL_PUBLIC_URL", "").strip().rstrip("/")  # https, for webhooks
PHONE_REQUEST_TIMEOUT_SECONDS = 10
PHONE_RESULT_TIMEOUT_SECONDS = 600  # a phone call with no webhook by then is closed
PHONE_TALK_SECONDS = 300        # the agent's own call limit: added once a call is known to be answered
PHONE_TRANSFER_SECONDS = 1800   # added when the call could be put through to the child: they talk
MAX_PHONE_MESSAGE_CHARS = 200   # each of the summary and the parent's message to the child

RING_TIMEOUT_SECONDS = 60       # an unanswered ring becomes "unanswered"
ACTIVE_TIMEOUT_SECONDS = 300    # a call with no activity for this long must not block later doses
CATCH_UP_MINUTES = 10           # a dose missed by a busy line or a restart still rings this late
DEFAULT_CALLBACK_MINUTES = 30   # "not yet" -> ring again after this long
MAX_CALLBACK_MINUTES = 240
CALLBACK_MAX_AGE_MINUTES = 120  # an older promised call back is no longer worth ringing
MAX_AGENT_TURNS = 8             # the call is forced to end after this many agent turns
MAX_QUESTIONS = 4               # answered per call; then the child is asked to ring
MAX_MEDICINE_ASKS = 3           # times a call may ask whether the medicine was taken
SCHEDULER_TICK_SECONDS = 20

# The live call (app/live.py)
MIC_SAMPLE_RATE = 16000         # what the phone sends and Sarvam transcribes
TTS_SAMPLE_RATE = 24000         # what the phone plays
STT_SILENCE_MS = 700            # this much quiet ends the parent's turn
NO_SPEECH_SECONDS = 8           # nothing said at all: ask again
MAX_TURN_SECONDS = 15
MAX_MUTED_SECONDS = 120         # a muted phone does not hold the line for ever
STT_CONNECT_RETRIES = 1         # opening the STT session is tried once more
STT_CONNECT_RETRY_SECONDS = 0.5
STT_PING_SECONDS = 20           # Sarvam closes a session with no audio for 60 s
FINAL_WAIT_SECONDS = 2          # for the transcript once a turn is forced to end
REPLY_TIMEOUT_SECONDS = 30      # the phone gives up after 45 s of connecting or thinking
START_TIMEOUT_SECONDS = 10
PENDING_MESSAGE_SECONDS = 0.05
PLAYBACK_GRACE_SECONDS = 10     # past the audio's length, stop waiting for `playback_done`
FINAL_PLAYBACK_WAIT_SECONDS = 2

# Accounts (app/accounts.py)
SESSION_DAYS = 30
LAST_SEEN_SECONDS = 300         # "last seen" is not rewritten more often than this
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
LOGIN_WINDOW_SECONDS = 900
TICK_WORKERS = 8                # accounts the scheduler serves at once

# Limits (app/limits.py): they keep strangers from unwanted calls, and protect the owner's credits.
CALL_WINDOW = ("07:00", "22:30")  # India time; real telephones ring only in here
CALL_WINDOW_ZONE = ZoneInfo("Asia/Kolkata")
NUMBER_DAYS = 7


def _limit(name: str, default: int) -> int:
    return int(os.environ.get(name, "").strip() or default)


PHONE_CALLS_PER_ACCOUNT = _limit("DOSE_CALL_PHONE_CALLS_PER_ACCOUNT", 6)
PHONE_CALLS_PER_NUMBER = _limit("DOSE_CALL_PHONE_CALLS_PER_NUMBER", 6)
PHONE_CALLS_PER_DAY = _limit("DOSE_CALL_PHONE_CALLS_PER_DAY", 40)
TRANSFERS_PER_NUMBER = _limit("DOSE_CALL_TRANSFERS_PER_NUMBER", 20)  # counts every call that could use it, not transfers
NUMBERS_PER_ACCOUNT = _limit("DOSE_CALL_NUMBERS_PER_ACCOUNT", 5)
PRESCRIPTIONS_PER_ACCOUNT = _limit("DOSE_CALL_PRESCRIPTIONS_PER_ACCOUNT", 10)
PRESCRIPTIONS_PER_DAY = _limit("DOSE_CALL_PRESCRIPTIONS_PER_DAY", 200)
BROWSER_CALLS_PER_ACCOUNT = _limit("DOSE_CALL_BROWSER_CALLS_PER_ACCOUNT", 20)
BROWSER_CALLS_PER_DAY = _limit("DOSE_CALL_BROWSER_CALLS_PER_DAY", 300)
SIGNUPS_PER_ADDRESS = _limit("DOSE_CALL_SIGNUPS_PER_ADDRESS", 20)  # Indian mobile networks share addresses
SIGNUPS_PER_DAY = _limit("DOSE_CALL_SIGNUPS_PER_DAY", 200)
LOGIN_FAILURES = _limit("DOSE_CALL_LOGIN_FAILURES", 10)
# "Try a sample family" (app/guest.py): accounts with no sign-up, which never ring a telephone
GUESTS_PER_ADDRESS = _limit("DOSE_CALL_GUESTS_PER_ADDRESS", 10)
GUESTS_PER_DAY = _limit("DOSE_CALL_GUESTS_PER_DAY", 200)
GUEST_BROWSER_CALLS = _limit("DOSE_CALL_GUEST_BROWSER_CALLS", 5)
GUEST_PRESCRIPTIONS = _limit("DOSE_CALL_GUEST_PRESCRIPTIONS", 3)
GUEST_HOURS = 24                # then the minute tick deletes it
GUEST_DELETES_PER_TICK = 5      # so no one tick takes long
DICTATIONS_PER_ACCOUNT = _limit("DOSE_CALL_DICTATIONS_PER_ACCOUNT", 20)
DICTATIONS_PER_DAY = _limit("DOSE_CALL_DICTATIONS_PER_DAY", 300)
NOTES_PER_ACCOUNT = _limit("DOSE_CALL_NOTES_PER_ACCOUNT", 10)
NOTES_PER_DAY = _limit("DOSE_CALL_NOTES_PER_DAY", 300)
SUMMARIES_PER_ACCOUNT = _limit("DOSE_CALL_SUMMARIES_PER_ACCOUNT", 20)
SUMMARIES_PER_DAY = _limit("DOSE_CALL_SUMMARIES_PER_DAY", 500)
USAGE_RECENT = 100

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 64 * 1024
MAX_MEDICINES = 20
MAX_TIMES_PER_MEDICINE = 6
MAX_NAME_LENGTH = 60            # medicine name
MAX_DOSE_LENGTH = 40
MAX_PURPOSE_LENGTH = 40
MAX_NOTES_LENGTH = 200
MAX_PARENT_NAME_LENGTH = 40
MAX_PHONE_LENGTH = 20
MAX_CHILD_NAME_LENGTH = 40
MAX_NOTE_LENGTH = 200           # the child's note for the parent
MAX_NOTE_SPOKEN_CHARS = 500     # its translation; with the call's last line, well inside speech's limit
MAX_NOTE_AUDIO_BYTES = 1_000_000  # 30 s of 16 kHz mono WAV
NOTE_SILENCE_PEAK = 300         # no 16-bit sample louder than this: silence, which speech-to-text invents words for
NOTE_REFUSAL_THRESHOLD = 0.5    # sarvam-prism's "yes" at or above this refuses the note

# app/feelings.py, chosen on the dev half of docs/evals/feelings.py
FEELING_MIN_CONFIDENCE = 0.6    # a mood or intent less likely than this is stored as unknown
URGENT_YES = 0.3                # sarvam-prism's "yes" at or above this is urgent
URGENT_NO = 0.1                 # at or below this is not urgent; in between is unknown (set by hand)

METRICS_EVENTS = 500            # /api/metrics summarises this many recent events
METRICS_CALLS = 20
METRICS_ERRORS = 20
MAX_EVENT_DETAIL_LENGTH = 500


def now() -> datetime:
    """The wall-clock time in TIMEZONE, naive, as stored in the database."""
    return datetime.now(TIMEZONE).replace(tzinfo=None)


def phone_missing() -> list[str]:
    """The names (never the values) of phone settings that are absent or unusable."""
    usable = {
        "VA_API_KEY": VA_API_KEY, "VA_ORG_ID": VA_ORG_ID, "VA_WORKSPACE_ID": VA_WORKSPACE_ID,
        "VA_APP_ID": VA_APP_ID, "VA_APP_VERSION": VA_APP_VERSION.isdecimal(),
        "VA_CONNECTION_ID": VA_CONNECTION_ID, "VA_AGENT_NUMBER": VA_AGENT_NUMBER,
        "PUBLIC_URL": PUBLIC_URL.startswith("https://"),
    }
    return [f"DOSE_CALL_{name}" for name, value in usable.items() if not value]


def phone_enabled() -> bool:
    """Whether every Voice Agents setting is there, so calls can go to a real telephone."""
    return not phone_missing()


def has_sarvam_key() -> bool:
    """Whether a Sarvam key is configured."""
    try:
        sarvam_api_key()
    except RuntimeError:
        return False
    return True


def sarvam_api_key() -> str:
    """SARVAM_API_KEY from the environment, else `api_key = sk_...` in ~/.sarvam/credentials."""
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if key:
        return key
    if SARVAM_CREDENTIALS.exists():
        for line in SARVAM_CREDENTIALS.read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "api_key" and value.strip():
                return value.strip()
    raise RuntimeError(
        "No Sarvam API key. Set SARVAM_API_KEY or put `api_key = sk_...` in ~/.sarvam/credentials."
    )

# Chat model for the conversation: "sarvam-*" on /v1, Token Factory open-weight models on /v2.
CHAT_MODEL = os.environ.get("DOSE_CALL_CHAT_MODEL", "sarvam-105b-conversations")
REASONING_OFF_MODELS = ("deepseek", "qwen")  # model-name prefixes sent reasoning_effort "none"
SARVAM_429_RETRIES = 1            # REST calls rate limited by Sarvam are tried once more
SARVAM_429_BACKOFF_SECONDS = 1.0  # wait when there is no Retry-After
SARVAM_429_MAX_WAIT_SECONDS = 4.0  # never wait longer: someone is on the phone

# Full duplex: the parent can talk over the agent (app/live.py)
BARGE_IN = True
BARGE_IN_MIN_CHARS = 6          # fewer letters than this do not interrupt the agent
BARGE_IN_ECHO_OVERLAP = 0.6     # share of 3-letter runs also in the agent's line that means echo

# The agent's voice per language: (model, speaker). Female, as the fixed lines use feminine verbs.
# hi/bn/en/gu/kn/mr/te have a native conversational persona; ta/pa/ml/od were picked by transcribing
# both candidates back (intelligibility, not warmth).
TTS_VOICES = {
    "hi-IN": ("bulbul:v4-flash", "roopa_hi_conversational"),
    "bn-IN": ("bulbul:v4-flash", "roopa_bn_conversational"),
    "ta-IN": ("bulbul:v4-flash", "roopa_hi_conversational"),
    "te-IN": ("bulbul:v4-flash", "kavitha_te_conversation"),
    "mr-IN": ("bulbul:v4-flash", "ishita_mr_conversational"),
    "gu-IN": ("bulbul:v4-flash", "pooja_gu_conversational"),
    "kn-IN": ("bulbul:v4-flash", "chaitra_kn_conversation"),
    "ml-IN": ("bulbul:v4-flash", "roopa_hi_conversational"),
    "pa-IN": ("bulbul:v3", "suhani"),
    "od-IN": ("bulbul:v4-flash", "roopa_hi_conversational"),
    "en-IN": ("bulbul:v4-flash", "roopa_en_conversational"),
}
