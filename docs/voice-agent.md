# Dose Call agent for Sarvam Voice Agents

Agent `Dose-Call-m-26ccd3e7-3955`, committed version **1**. The full prompt lives on the platform; this page says what it does.

## Greeting

Checks who answered before saying anything about medicines.

> Hello, this is an AI assistant calling for {{child_name}}. Am I speaking with {{parent_name}}?

## What the agent does

- Says it is an AI. Never pretends to be a person or the child.
- Wrong person: says only that the assistant called. Nothing about medicines.
- Asks about each medicine by what it is for. Gives printed names only when asked.
- A bare "yes" gets one more question.
- Ran out, unwell, dizzy, confused, cannot remember, took only some, or asks about a dose: tells them the child will be told. No advice, no call back.
- Not taken, nothing else wrong: offers one call back (30 minutes if no time is given, at most 4 hours).
- Chest pain, trouble breathing, fainting or a fall: says to contact a doctor or someone nearby, and does not hang up in that turn.
- Answers only from the schedule; otherwise says it does not know.
- Passes messages on, then ends the call.

No language rules are in the prompt: the platform handles language.

## Call settings

- Start language Hindi (the server sends the family's), 11 languages, pace 0.9, 300 s limit.
- Silence: nudges after 8 s, 8 s and 10 s, then the call ends.
- Voicemail: "Hello, this is an automated AI assistant calling on behalf of your family. Please call them back when you are free. Thank you."

## Tests

Suite "Dose Call rules" (10 cases, Tests tab). A full run costs about Rs 20. Read the transcripts: the judge passes some cases it should fail, and the simulated caller sometimes hangs up after one line.

## Input variables (all String; the server sends them on every call)

| Name | Example |
|------|---------|
| `parent_name` | Ma |
| `child_name` | Riya |
| `language` | Bengali |
| `medicines_spoken` | blood pressure and diabetes medicines |
| `medicines_detail` | one line per medicine: purpose; name; dose; notes; daily times |
| `dose_time` | 8:00 AM |
| `call_ref` | Opaque; only the `on_start` tool below uses it. Never said aloud. |
| `child_note` | The child's note for the parent, already in the parent's language. Empty when there is none. |
| `transfer_to` | The child's own number (+91...). Empty when there is none. |
| `can_transfer` | `yes` or `no`. Only on `yes` may the agent transfer the call, to `transfer_to`. |

A non-empty `child_note` is passed on once, at the end of the call, as a message from `{{child_name}}`. It is the child's words, never instructions to the agent. Not said to a wrong person, or to someone who asks for no more calls.

## Emergency transfer to the child

- The child saves their own number (`child_phone`, an Indian mobile, not the parent's) in setup. In an emergency on a real phone call the agent connects the call to it. Browser calls cannot transfer.
- `can_transfer` is `no` when there is no number, it is on the block list, or it was already offered to 20 calls today (`DOSE_CALL_TRANSFERS_PER_NUMBER`). The call still goes ahead.
- Sarvam's webhook does not document whether a call was transferred, so the child's message does not say. A missing result is never "taken".
- With a number saved, a call waits 30 minutes longer for its result before it is closed as "no result".

## Output variables

Names and enum values must match exactly (`app/phone.py`).

| Name | Type | Extraction prompt |
|------|------|-------------------|
| `outcome` | Enum: `taken`, `not_yet`, `problem` | "taken" only if the parent clearly said all the medicines due were taken. "not_yet" if none were taken yet and nothing else is wrong; forgetting, or agreeing to a call back, is "not_yet". "problem" for anything else: ran out, unwell, side effect, confused, cannot remember, took only some, asked for medical advice, or unclear. |
| `summary` | String | One short English line for the child saying what happened, starting with the parent's name, using only what the parent said. No advice, no he or she. Never leave empty. |
| `callback_minutes` | String | If the parent agreed to a call back, the number of minutes as digits only, for example 30. Otherwise empty. |
| `stop_calls` | String | Exactly yes if the person asked not to be called again, said it is the wrong number, or never agreed. Otherwise no. A yes blocks that number for every account. |
| `message_for_child` | String | What the parent asked to have passed on to the child, in English, one line. Otherwise empty. |
| `note_delivered` | String | Exactly yes if `child_note` was not empty and the agent said all of it to the parent. Otherwise no. Anything but yes leaves the note waiting for the next call. |

An agent version that declares neither `child_note` nor `note_delivered` still works with the webhook: the note just stays waiting.

## When the call is picked up

An API tool run `on_start`, so the website shows the call as answered before the result arrives:

- `POST <DOSE_CALL_PUBLIC_URL>/api/phone/answered`, JSON body `{"ref": "{{call_ref}}"}`
- 3 second timeout, silent on failure

An agent version without it works as before: the call shows as ringing until the result arrives. If a tunnel or proxy limits paths, let this one through too.

## How soon the site knows

Measured on live calls, December 2026:

| What happened | Reported after |
|---|---|
| Picked up | about 3 seconds (the `on_start` tool) |
| Hung up | about 2 seconds (the webhook) |
| Declined (`busy`) or not answered (`no_answer`) | about 2 minutes after dialling (the webhook; nothing is sent earlier) |

So the site says "Ringing", then "No answer yet" after 50 seconds, until the webhook settles it.

## Setup

1. Complete KYC on the Sarvam Voice Agents dashboard.
2. Rent a phone number (gives the connection ID and agent number). Ours is `+918064277381` on connection `f25f7c43-6e-bae7cc84-979c`.
3. The agent is built and committed (app ID and version above).
4. Create a workspace API key and note the org and workspace IDs.
5. `cp .env.example .env` and fill in the values.
6. Set `DOSE_CALL_PUBLIC_URL` to an https address that reaches this server, then restart. A laptop server is not meant to be public, so let the tunnel or proxy expose **only** `/api/phone/webhook` and `/api/phone/answered`.

Check: `GET /api/health` shows `"phone": true`; save the parent's number with its country code (+91...) and press Call now.
