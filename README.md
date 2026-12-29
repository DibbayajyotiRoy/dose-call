# Dose Call

[![Tests](https://github.com/DibbayajyotiRoy/dose-call/actions/workflows/ci.yml/badge.svg)](https://github.com/DibbayajyotiRoy/dose-call/actions/workflows/ci.yml)

**An AI calls your family at medicine time, in their language, and tells you what they said.**

**[Try it](https://preview-5tqt--dose-call.amplify.app)** · **[Watch the demo](https://preview-5tqt--dose-call.amplify.app/demo-video.mp4)** (3 min, with the real call to Ma) · [Launch film](https://preview-5tqt--dose-call.amplify.app/demo.mp4) (38 s) · [Both calls, uncut](https://preview-5tqt--dose-call.amplify.app/demo-full.mp4) (5 min)

[![Home page: Ma took the medicine, the week, and what Ma said](docs/images/home-laptop.png)](https://preview-5tqt--dose-call.amplify.app)

**Get a real call:** open the [live app](https://preview-5tqt--dose-call.amplify.app), sign up, add your own mobile number, tap **Call now** and pick up. **Just looking?** Tap **Try a sample family**. No sign-up.

## In short

| Question | Answer | See |
|---|---|---|
| Does it work? | Yes. It makes real phone calls, one of them to the builder's own mother. | [Two real calls](https://preview-5tqt--dose-call.amplify.app/demo-full.mp4) · [Live app](https://preview-5tqt--dose-call.amplify.app) |
| How deep is Sarvam? | 9 products, each with a job in the app. | [Table](#built-on-sarvam) |
| Who is it for? | Anyone living away from family who take medicines. Up to 5 people: parents, grandparents, a sister, your child. | [How it works](#how-it-works) |
| What is new? | It phones them. No app or smartphone needed. It asks again after a quick "yes". | [Phone calls](docs/voice-agent.md) |
| Is it safe? | No medical advice. Emergencies are flagged. | [Test results](#results) |

## How it works

1. **Photograph** the prescription.
2. **We call** them at each dose.
3. **You see** the answer: taken, not yet, or a problem.

**Speak a note**, like "I'll visit on Sunday". We pass it on in the next call.

**Stop calls** to anyone, for today, a week, or until you start them again.

**In an emergency**, like chest pain or a fall, it says to call 112 and marks the call urgent for you.

It says it is an AI. It never gives medical advice.

| Set up | Call | Answer | Urgent |
|---|---|---|---|
| ![Schedule](docs/images/child-setup.png) | ![Call in Bengali](docs/images/parent-call.png) | ![Home page](docs/images/child-home.png) | ![Urgent alert](docs/images/child-urgent.png) |

**11 languages:** Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia, English. Real phone calls so far: Bengali only.

## Built on Sarvam

| Job | Product | Code |
|---|---|---|
| Read the prescription | Document AI | [sarvam.py](app/sarvam.py) |
| Make the phone call | Voice Agents | [phone.py](app/phone.py) |
| Hear | Saaras v4 | [sarvam_stream.py](app/sarvam_stream.py) |
| Understand | Sarvam 105B | [conversation.py](app/conversation.py) |
| Speak | Bulbul v4 Flash | [sarvam_stream.py](app/sarvam_stream.py) |
| Translate for you | Sarvam Translate | [sarvam.py](app/sarvam.py) |
| Take your spoken note | Dictate | [sarvam.py](app/sarvam.py) |
| Spot emergencies, mood and intent | Prism | [feelings.py](app/feelings.py) |
| Block unsafe notes | Prism | [notes.py](app/notes.py) |
| Sum up the week | Token Factory (Gemma 4) | [summary.py](app/summary.py) |

On a phone call, Voice Agents hears, understands and speaks by itself. With no phone line, as when you run it locally, Saaras, Sarvam 105B and Bulbul run the call.

[Diagram and what we learned](docs/sarvam.md)

## Run it locally

You need [uv](https://docs.astral.sh/uv/), Node.js and a [Sarvam API key](https://indus.sarvam.ai/key-management). No AWS.

```bash
git clone https://github.com/DibbayajyotiRoy/dose-call
cd dose-call
export SARVAM_API_KEY=sk_...
./run.sh
```

1. Open <http://localhost:8000>, sign up and add someone. The phone number is optional here.
2. Tap **Try a sample prescription**, then save.
3. Open <http://localhost:8000/parent> in a second window. Tap **Turn on calls**.
4. In the first window, tap **Call … now**. Answer in the second.

## Use it from Claude Code or Codex

Ask "Did Ma take her medicine?" [Connect in 3 steps](https://preview-5tqt--dose-call.amplify.app/connect).

## Results

| Test | Result |
|---|---|
| Conversations handled correctly (text) | 109 of 110 |
| Emergencies missed | 0 of 10 |
| False alarms | 1 of 28 |
| Intent read correctly | 35 of 38 |
| Mood read correctly | 29 of 38 |
| Same, with computer-made speech (older version) | 46 of 48 |
| Medical advice given | 0 times |
| Prescription fields read correctly | 15 of 15 |
| Typical reply time in the browser | 2.1 s |

Tested in Bengali and Hindi, not yet in a noisy room. We wrote the test lines ourselves. It reads words, not tone of voice. [Details](docs/evals/).

## More

[Deploy to AWS](docs/deploy.md) · [Real phone calls](docs/voice-agent.md) · [Fix a failed call](docs/debugging.md) · [AI agents](docs/mcp.md) · Tests: `uv run pytest`
