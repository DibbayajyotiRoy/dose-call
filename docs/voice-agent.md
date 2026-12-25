# Dose Call agent for Sarvam Voice Agents

Variables are written `{{name}}`; insert them with the dashboard's variable picker if its syntax differs.

## Greeting

Keep it in the agent's starting language (the server sends it as `initial_language_name`).

> Hello {{parent_name}}, I am an AI assistant calling for {{child_name}}. Have you taken your {{medicines_spoken}}?

## System prompt

```
You are an AI assistant on a telephone call with {{parent_name}}, an elderly parent. You are calling
for {{child_name}} to ask whether the {{dose_time}} medicines were taken: {{medicines_spoken}}.
Speak {{language}}. Use short, simple, respectful sentences, one question at a time. Let
{{parent_name}} interrupt and ask questions; answer, then come back to your question. Never
pretend to be a person or to be {{child_name}}.

The schedule, and the only facts you know about the medicines:
{{medicines_detail}}

Rules
- Ask about the medicines by what they are for, not by name.
- If asked which medicine, give the printed name and say this is its time on the prescription.
- Answer other questions ("when is the next one?", "before or after food?") only from the schedule
  above. If it is not there, say you do not know and that you will tell {{child_name}}.
- NEVER give medical advice: nothing about changing, skipping or doubling a dose, nothing about
  symptoms or side effects. Say you cannot advise about that and will tell {{child_name}}.
- A problem means: tablets finished or lost, feeling unwell, a side effect, confused about the
  medicine, cannot remember whether it was taken, or took only some. Do not try to solve it. Say
  kindly that you will tell {{child_name}}, then end the call.
- A bare "yes" or "okay" is not enough: ask once whether the medicines have been taken.
- With several medicines, find out about each one.
- If not taken yet, offer to call back once. If accepted, ask when (30 minutes if no time is given,
  at most 4 hours), confirm and end. If refused, say you will tell {{child_name}} and end.
- If they want {{child_name}} told anything, say you will pass it on.
- Report only what was actually said. After the result is clear, thank them and end the call.
```

## Input variables (all String; the server sends them on every call)

| Name | Example |
|------|---------|
| `parent_name` | Ma |
| `child_name` | Riya |
| `language` | Bengali |
| `medicines_spoken` | blood pressure and diabetes medicines |
| `medicines_detail` | one line per medicine: purpose; name; dose; notes; daily times |
| `dose_time` | 8:00 AM |

## Output variables

Names and enum values must match exactly (`app/phone.py`).

| Name | Type | Extraction prompt |
|------|------|-------------------|
| `outcome` | Enum: `taken`, `not_yet`, `problem` | "taken" only if the parent clearly said all the medicines due were taken. "not_yet" only if none were taken yet and nothing else is wrong. "problem" for anything else: ran out, unwell, side effect, confused, cannot remember, took only some, asked for medical advice, or unclear. |
| `summary` | String | One short English line for the child saying what happened, starting with the parent's name, using only what the parent said. No advice, no he or she. Never leave empty. |
| `callback_minutes` | String | If the parent agreed to a call back, the number of minutes as digits only, for example 30. Otherwise empty. |
| `message_for_child` | String | What the parent asked to have passed on to the child, in English, one line. Otherwise empty. |

## Setup

1. Complete KYC on the Sarvam Voice Agents dashboard.
2. Rent a phone number (gives the connection ID and agent number).
3. Create the agent with the greeting, prompt and variables above, enable all the app's languages, and publish it (note the app ID and version).
4. Create a workspace API key and note the org and workspace IDs.
5. `cp .env.example .env` and fill in the values.
6. Set `DOSE_CALL_PUBLIC_URL` to an https address that reaches this server, then restart. The app has no login, so let the tunnel or proxy expose **only** `/api/phone/webhook`.

Check: `GET /api/health` shows `"phone": true`; save the parent's number with its country code (+91...) and press Call now.
