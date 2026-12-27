# Dose Call

**Photograph your parent's prescription. It calls them at each dose in their language and tells you what they said.**

Built for Sarvam's end-of-year hackathon, track *Call Family More*.

**Languages:** Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia, English.

**Live demo:** https://preview-5tqt--dose-call.amplify.app (pick a username and password; no email needed).

[![Watch the demo, with sound](docs/images/demo-poster.jpg)](https://preview-5tqt--dose-call.amplify.app/demo.mp4)

**[Watch the demo](https://preview-5tqt--dose-call.amplify.app/demo.mp4)** (under 5 minutes, with sound): a one-minute animated tour, a screen recording of the real app, then **two real phone calls in Bengali, uncut**. One is a medicine check answered by the developer; the other is to the developer's mother, shared with her consent.

| Set up from a photo | The call | What the child sees |
|---|---|---|
| ![Schedule read from a prescription](docs/images/child-setup.png) | ![A call in Bengali](docs/images/parent-call.png) | ![Messages and today's doses](docs/images/child-home.png) |

## How it works

```mermaid
flowchart LR
    A[Child photographs<br>the prescription] --> B[Sarvam Vision reads<br>medicine, dose, timing]
    B --> C[Child checks the schedule,<br>picks language]
    C --> D{Dose time}
    D --> E[Agent calls the parent<br>in their language]
    E --> F[Taken / not yet / a problem]
    F --> G[One line to the child<br>+ the week at a glance]
```

On the call the agent says it is an AI, asks about the medicine by what it is for ("your blood-pressure medicine"), and handles three answers: taken, not yet (it offers to call back), or a problem such as tablets running out. It never gives medical advice; it tells the child instead.

Phone calls are built for Sarvam Voice Agents. The set-up is in [docs/voice-agent.md](docs/voice-agent.md). Real calls have been placed in Bengali, with the agent replying in about half a second. On the live demo, add an Indian mobile number whose owner has agreed and it rings that phone; with no number it rings in the browser. Calls are recorded and say so, and anyone can say “don't call me again”.

## Sarvam products used

| Job | Product | In the code |
|---|---|---|
| Read the prescription | Document AI (Sarvam Vision) | [app/sarvam.py](app/sarvam.py) |
| Hear the parent | Saaras v4, realtime | [app/sarvam_stream.py](app/sarvam_stream.py) |
| Understand the answer | sarvam-105b-conversations | [app/conversation.py](app/conversation.py) |
| Speak | Bulbul v4 Flash, streaming (v3 for Punjabi) | [app/sarvam_stream.py](app/sarvam_stream.py) |
| English version for the child | Sarvam Translate | [app/sarvam.py](app/sarvam.py) |
| Real phone calls | Voice Agents | [app/phone.py](app/phone.py) |

Prism and three Token Factory models were tested on the same scenarios and were not more accurate or faster, so they are not used. The comparison is in [docs/evals/](docs/evals/).

## One turn of the call

```mermaid
sequenceDiagram
    participant P as Parent's phone
    participant S as Dose Call server
    participant V as Sarvam
    P->>S: microphone audio (live)
    S->>V: Saaras v4 realtime speech-to-text
    V-->>S: text, as they speak
    S->>V: sarvam-105b-conversations
    V-->>S: what was meant
    S->>V: Bulbul v4 Flash streaming speech
    V-->>P: the agent's voice, as it is made
```

## Run it

Needs [uv](https://docs.astral.sh/uv/), Node.js, and a [Sarvam API key](https://indus.sarvam.ai/key-management).

```bash
export SARVAM_API_KEY=sk_...
./run.sh
```

Open <http://localhost:8000>, sign up with any username, add a parent, tap **Try a sample prescription**, and save. Open <http://localhost:8000/parent> in a second window, tap **Turn on calls**, then tap **Call … now** (it shows your parent's name) in the first window.

## Use it from your AI agent

Claude Code, Codex and other agents that speak MCP can read the schedule and the week's calls, change a medicine's times, and ring your parent when you ask. Set it up at <https://preview-5tqt--dose-call.amplify.app/connect>; details are in [docs/mcp.md](docs/mcp.md).

## Hosted on AWS

The web app runs on AWS Amplify. Behind it: Lambda, DynamoDB and AppSync Events. One command deploys all of it: `deploy/deploy.sh`. See [docs/deploy.md](docs/deploy.md).

Every push to `main` runs the tests and then deploys ([workflow](.github/workflows/ci.yml)). A laptop run (above) needs none of this.

## Measured, not guessed

Numbers from real runs against Sarvam's live models (details in [docs/evals/](docs/evals/)).

| | Result |
|---|---|
| Conversation scenarios passed (Bengali + Hindi, text, 26 December) | 82 of 83 |
| Conversation scenarios passed (Bengali + Hindi, synthetic speech) | 46 of 48 |
| Medical advice spoken in any run | 0 |
| Prescription fields read correctly (4 printed samples) | 15 of 15 |
| Parent stops speaking → agent's voice starts (19 live turns) | 2.1 s median, 2.5 s max |
| The same, before streaming | about 3.4 s median |

Limits: the eval speech is synthetic, so a real elderly voice in a noisy room is untested. Lines outside Hindi and Bengali have had no native-speaker review.

Every call is timed step by step; open <http://localhost:8000/debug>. It says what happened, where a call stopped and what to check ([guide](docs/debugging.md)).

Re-run the conversation evals with `uv run python -m docs.evals.run`. They make real, paid Sarvam calls.

## Code map

| Path | What it holds |
|---|---|
| `app/sarvam.py`, `app/sarvam_stream.py` | Sarvam API clients |
| `app/conversation.py` | What the agent says, and the safety rules |
| `app/live.py` | One streamed call |
| `app/calls.py`, `app/scheduler.py` | Call lifecycle, ringing at dose times |
| `app/accounts.py`, `app/limits.py` | Sign-up and log-in, call limits |
| `app/api.py`, `app/metrics.py` | HTTP routes, per-call timings |
| `app/mcp.py` | The MCP server for AI agents |
| `web/src/child`, `web/src/parent` | The child's app, the parent's call screen |
| `docs/evals/` | Evals and benchmarks against the live models |
| `tests/` | Unit tests: `uv run pytest` |
