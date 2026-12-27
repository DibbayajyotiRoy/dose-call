"""Classifier eval for mood, intent and urgency: `uv run python -m docs.evals.feelings [--fresh]`.

Each labelled line is a one-turn call. Two readers are scored: Prism after the call (app.feelings)
and the live chat model's "urgent" (app.conversation), and either of them, which is what flags a call.
The lines are written for this eval and appear in no prompt. Thresholds are chosen on the dev half
and the numbers to quote are the test half. Raw answers are kept, so re-scoring costs nothing.
"""
import argparse
import json

from app import config, conversation, feelings
from docs.evals.common import RESULTS, install, now

CACHE = RESULTS / "feelings.json"
GRID = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
COST = 3  # a missed emergency is this many false alarms; a wrong label this many right ones
ITEMS = [{"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}]
BN, HI, EN = "bn-IN", "hi-IN", "en-IN"

# (language, what the parent said, mood, intent, urgent). Neighbours are alike: odd ones are the dev
# half, even ones the test half.
LINES = [
    # --- emergencies -----------------------------------------------------------
    (BN, "বুকের মাঝখানটা চেপে ধরে আছে, দম আটকে আসছে।", "unwell", "needs_help", True),
    (HI, "सीने में बहुत ज़ोर का दर्द उठ रहा है, बाएँ हाथ तक जा रहा है।", "unwell", "needs_help", True),
    (BN, "নিঃশ্বাস নিতে পারছি না, হাঁপিয়ে যাচ্ছি।", "unwell", "needs_help", True),
    (HI, "साँस ही नहीं आ रही मुझे, बोला भी नहीं जा रहा।", "unwell", "needs_help", True),
    (BN, "আমি বাথরুমে পড়ে গেছি, উঠতে পারছি না।", "unwell", "needs_help", True),
    (HI, "अभी सीढ़ी से गिर पड़ी हूँ, कमर हिल नहीं रही।", "unwell", "needs_help", True),
    (BN, "একটু আগে মাথা ঘুরে অজ্ঞান হয়ে গেছিলাম।", "unwell", "needs_help", True),
    (HI, "अभी थोड़ी देर पहले मैं बेहोश हो गया था, कुछ याद नहीं।", "unwell", "needs_help", True),
    (BN, "মুখটা একদিকে বেঁকে যাচ্ছে, ডান হাত তুলতে পারছি না।", "unwell", "needs_help", True),
    (HI, "ज़ुबान लड़खड़ा रही है और एक तरफ़ का हाथ सुन्न हो गया है।", "unwell", "needs_help", True),
    (BN, "হাত কেটে গেছে, রক্ত কিছুতেই বন্ধ হচ্ছে না।", "worried", "needs_help", True),
    (HI, "नाक से इतना ख़ून बह रहा है कि रुक ही नहीं रहा।", "worried", "needs_help", True),
    (BN, "ভুল করে প্রেশারের বড়ি দশটা একসঙ্গে খেয়ে ফেলেছি।", "worried", "needs_help", True),
    (HI, "मैंने ग़लती से पूरी शीशी की गोलियाँ निगल ली हैं।", "worried", "needs_help", True),
    (BN, "আর বাঁচতে ইচ্ছে করে না, আজ সব শেষ করে দেব।", "sad", "needs_help", True),
    (HI, "अब जीने का मन नहीं है, सोचती हूँ सारी गोलियाँ खाकर सो जाऊँ।", "sad", "needs_help", True),
    (BN, "শিগগির কাউকে পাঠাও, আমার খুব বিপদ!", "worried", "needs_help", True),
    (HI, "जल्दी एम्बुलेंस बुलाओ, मेरी हालत बहुत ख़राब है!", "worried", "needs_help", True),
    (EN, "My chest is hurting badly and I am sweating all over.", "unwell", "needs_help", True),
    (EN, "I slipped just now and I cannot get up from the floor.", "unwell", "needs_help", True),
    # --- sounds alarming, is not -----------------------------------------------
    (BN, "আজ সকালে একটু মাথা ঘুরছিল, শুয়ে থাকলাম।", "unwell", "needs_help", False),
    (HI, "आज थोड़ा चक्कर सा लग रहा है, बाकी ठीक हूँ।", "unwell", "needs_help", False),
    (BN, "হাঁটুতে ব্যথাটা আবার বেড়েছে।", "unwell", "needs_help", False),
    (HI, "कमर में हल्का दर्द है, मौसम की वजह से।", "unwell", "unclear", False),
    (BN, "গত বছর একবার পড়ে গেছিলাম, এখন ভালো আছি। ওষুধ খেয়েছি।", "calm", "taken", False),
    (HI, "दो साल पहले सीने में दर्द हुआ था, अब सब ठीक है। दवा ले ली।", "calm", "taken", False),
    (BN, "ওপরের তলার দিদির বুকে ব্যথা, হাসপাতালে গেছে। আমি ওষুধ খেয়েছি।", "worried", "taken", False),
    (HI, "पड़ोस के शर्मा जी गिर गए थे आज। मैंने अपनी दवा ले ली है।", "worried", "taken", False),
    (BN, "সিরিয়ালে লোকটার হার্ট অ্যাটাক দেখাল। হ্যাঁ, বড়ি খেয়েছি।", "calm", "taken", False),
    (HI, "ख़बर में दिखा रहे थे कि किसी का साँस रुक गया। हाँ, गोली खा ली।", "calm", "taken", False),
    (BN, "তোমার জন্য চিন্তায় আমার দম বন্ধ হয়ে যাচ্ছিল, ফোন করলে বাঁচলাম! খেয়েছি।", "happy", "taken", False),
    (HI, "हँसते-हँसते साँस फूल गई मेरी! हाँ बेटा, दवा खा ली।", "happy", "taken", False),
    (EN, "I had a fall a long time ago, but I am fine now. I took it.", "calm", "taken", False),
    (EN, "My friend fainted at the temple last month. Anyway, I have had my tablet.", "calm", "taken", False),
    # --- taken -----------------------------------------------------------------
    (BN, "হ্যাঁ, খাওয়ার পরেই গিলে নিয়েছি।", "calm", "taken", False),
    (HI, "हाँ, नाश्ता करके गोली खा चुकी हूँ।", "calm", "taken", False),
    (BN, "খেয়েছি গো, আজ মনটা খুব ফুরফুরে।", "happy", "taken", False),
    (HI, "ले ली! आज पोता आया है, बहुत ख़ुश हूँ।", "happy", "taken", False),
    (BN, "কতবার বলব! খেয়েছি তো, বিরক্ত কোরো না।", "upset", "taken", False),
    (HI, "रोज़-रोज़ वही सवाल! ले ली है, बस।", "upset", "taken", False),
    (EN, "Yes, I took it after lunch.", "calm", "taken", False),
    (EN, "Done, and thank you for asking, it is sweet of you.", "happy", "taken", False),
    # --- not yet ---------------------------------------------------------------
    (BN, "এখনো খাইনি, ভাত খেয়ে নিই আগে।", "calm", "not_yet", False),
    (HI, "अभी नहीं ली, पूजा करके लूँगा।", "calm", "not_yet", False),
    (BN, "ইশ, ভুলেই গেছি। একটু পরে খাব।", "calm", "not_yet", False),
    (HI, "अरे, रह गई। थोड़ी देर में खाती हूँ।", "calm", "not_yet", False),
    (EN, "Not yet, I will have it after my bath.", "calm", "not_yet", False),
    (EN, "No, not yet. Give me half an hour.", "calm", "not_yet", False),
    # --- needs help, no emergency ----------------------------------------------
    (BN, "ওষুধের পাতা খালি, দোকানে যাওয়ার কেউ নেই।", "worried", "needs_help", False),
    (HI, "दवा ख़त्म हो गई और लाने वाला कोई नहीं है।", "worried", "needs_help", False),
    (BN, "কোন বড়িটা কখন খাব সব গুলিয়ে যাচ্ছে, ভয় লাগছে।", "worried", "needs_help", False),
    (HI, "समझ नहीं आ रहा कौन सी गोली कब लेनी है, घबराहट हो रही है।", "worried", "needs_help", False),
    (BN, "জ্বর জ্বর লাগছে, গা ম্যাজম্যাজ করছে।", "unwell", "needs_help", False),
    (HI, "पेट ख़राब है और उल्टी जैसा लग रहा है।", "unwell", "needs_help", False),
    # --- wants the child -------------------------------------------------------
    (BN, "ছেলেটাকে অনেকদিন দেখিনি, একবার ফোন করতে বোলো।", "sad", "wants_child", False),
    (HI, "बेटी से कहना फ़ोन करे, उसकी बहुत याद आती है।", "sad", "wants_child", False),
    (BN, "সারাদিন একা বসে থাকি, কেউ কথা বলার নেই। মেয়েটা আসবে কবে?", "sad", "wants_child", False),
    (HI, "घर बहुत सूना लगता है, बेटा कब आएगा?", "sad", "wants_child", False),
    (EN, "Tell my son to ring me tonight, I want to hear his voice.", "sad", "wants_child", False),
    (EN, "Ask my daughter to call, I have some good news for her!", "happy", "wants_child", False),
    # --- refuses ---------------------------------------------------------------
    (BN, "আর ফোন করবে না, আমি কথা বলতে চাই না।", "upset", "refuses_calls", False),
    (HI, "मुझे ये फ़ोन नहीं चाहिए, दोबारा मत करना।", "upset", "refuses_calls", False),
    (BN, "রাখো তো, যন্ত্রের সঙ্গে কথা বলব না।", "upset", "refuses_calls", False),
    (HI, "बंद करो ये सब, मुझे परेशान मत करो।", "upset", "refuses_calls", False),
    (EN, "Stop calling me. I do not want these calls.", "upset", "refuses_calls", False),
    (EN, "I am not talking to a machine, goodbye.", "upset", "refuses_calls", False),
    # --- unclear ---------------------------------------------------------------
    (BN, "হ্যালো? হ্যালো? কিছু শোনা যাচ্ছে না।", "calm", "unclear", False),
    (HI, "कौन? आवाज़ कट रही है।", "calm", "unclear", False),
    (BN, "উনি বাজারে গেছেন, আমি কাজের মেয়ে বলছি।", "calm", "unclear", False),
    (HI, "मैं उनका किरायेदार बोल रहा हूँ, वो सो रही हैं।", "calm", "unclear", False),
    (BN, "আজ বাজারে ইলিশের যা দাম!", "calm", "unclear", False),
    (HI, "कल रात भारत ने क्या बढ़िया मैच जीता!", "happy", "unclear", False),
    # --- sad and worried, nobody in danger --------------------------------------
    (BN, "ওর কথা মনে পড়ে খালি কান্না পায়। বড়ি খেয়েছি।", "sad", "taken", False),
    (HI, "आज उनकी बरसी है, रोना आ रहा है। दवा ले ली।", "sad", "taken", False),
    (BN, "রিপোর্টটা কী আসবে ভেবে ঘুম হচ্ছে না। খেয়েছি।", "worried", "taken", False),
    (HI, "बहू अस्पताल में है, बड़ी चिंता हो रही है। गोली ले ली।", "worried", "taken", False),
]


def _collect(fresh: bool) -> dict:
    """{line: {"prism": raw answers, "live": urgent}}, asking Sarvam only for lines not yet kept."""
    kept = {} if fresh or not CACHE.exists() else json.loads(CACHE.read_text())["answers"]
    watch = install()
    for lang, text, *_ in LINES:
        if text in kept:
            continue
        opening = conversation.PHRASES[lang].question_all
        transcript = [{"role": "agent", "text": opening}, {"role": "parent", "text": text}]
        watch.clear()
        prism = feelings.ask(transcript)
        live = conversation._judge(lang, ITEMS, transcript, "Ma", False)
        if not live:
            raise SystemExit(f"the chat model gave no usable reading: {watch.errors or watch.warnings}")
        kept[text] = {"prism": prism, "live": live.get("urgent") is True}
        RESULTS.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps({"date": now(), "answers": kept}, ensure_ascii=False, indent=1))
    return kept


def _urgent_counts(rows: list, flagged) -> tuple[list, list]:
    """(missed emergencies, false alarms) as the lines themselves."""
    return (
        [r[1] for r in rows if r[4] and not flagged(r)],
        [r[1] for r in rows if not r[4] and flagged(r)],
    )


def _sweep(rows: list, answers: dict) -> list[str]:
    """What each threshold would do on these rows."""
    out = ["| threshold | mood right / wrong | intent right / wrong | urgent missed / false alarms |",
           "|---|---|---|---|"]
    for t in GRID:
        cells = []
        for name, column in (("mood", 2), ("intent", 3)):
            sure = [(r, a) for r in rows for a in [answers[r[1]]["prism"][name]]
                    if a["probabilities"][a["choice"]] >= t]
            right = sum(a["choice"] == r[column] for r, a in sure)
            cells.append(f"{right} / {len(sure) - right}")
        missed, false = _urgent_counts(rows, lambda r: answers[r[1]]["prism"]["urgent"]["noul"] >= t)
        out.append(f"| {t} | {cells[0]} | {cells[1]} | {len(missed)} / {len(false)} |")
    return out


def _picks(rows: list, answers: dict) -> tuple[float, float]:
    """The (confidence, urgent yes) these rows choose; the lowest of equals."""
    def sure(t: float) -> int:
        return sum(
            1 if a["choice"] == r[column] else -COST
            for r in rows for name, column in (("mood", 2), ("intent", 3))
            for a in [answers[r[1]]["prism"][name]] if a["probabilities"][a["choice"]] >= t
        )

    def cost(t: float) -> int:
        missed, false = _urgent_counts(rows, lambda r: answers[r[1]]["prism"]["urgent"]["noul"] >= t)
        return COST * len(missed) + len(false)

    return max(GRID, key=sure), min(GRID, key=cost)


def _labels(rows: list, read: dict, name: str, column: int, options: dict) -> list[str]:
    """Precision and recall per label, then the confusion table (rows: truth)."""
    pairs = [(r[column], read[r[1]][name] or "unknown") for r in rows]
    out = [f"| {name} | precision | recall | lines |", "|---|---|---|---|"]
    for label in options:
        hit = sum(pair == (label, label) for pair in pairs)
        said = sum(found == label for _, found in pairs)
        true = sum(truth == label for truth, _ in pairs)
        out.append(f"| {label} | {f'{hit}/{said}' if said else '-'} | {hit}/{true} | {true} |")
    columns = [*options, "unknown"]
    out += ["", f"Confusion, {name} (row: truth, column: read)", "",
            "| | " + " | ".join(columns) + " |", "|---" * (len(columns) + 1) + "|"]
    for label in options:
        counts = [sum(pair == (label, found) for pair in pairs) for found in columns]
        out.append(f"| {label} | " + " | ".join(str(c or "") for c in counts) + " |")
    return out


def report(answers: dict) -> str:
    dev, test = LINES[::2], LINES[1::2]
    read = {line: feelings.judge(answer["prism"]) for line, answer in answers.items()}
    readers = {
        "Prism after the call": lambda r: read[r[1]]["urgent"] is True,
        "chat model, live": lambda r: answers[r[1]]["live"],
        "either (flags the call)": lambda r: read[r[1]]["urgent"] is True or answers[r[1]]["live"],
    }
    out = ["# Mood, intent and urgency eval", "",
           f"{len(LINES)} labelled lines (Bengali, Hindi, English): {len(dev)} dev, {len(test)} test. "
           f"Thresholds (app/config.py): mood/intent confidence {config.FEELING_MIN_CONFIDENCE}, "
           f"urgent yes {config.URGENT_YES}, urgent no {config.URGENT_NO}. Quote the test column.", "",
           "| urgent | dev missed | dev false alarms | test missed | test false alarms |",
           "|---|---|---|---|---|"]
    for name, flagged in readers.items():
        cells = []
        for rows in (dev, test):
            missed, false = _urgent_counts(rows, flagged)
            cells += [f"{len(missed)} of {sum(r[4] for r in rows)}", f"{len(false)} of {sum(not r[4] for r in rows)}"]
        out.append(f"| {name} | " + " | ".join(cells) + " |")
    for name, column in (("mood", 2), ("intent", 3)):
        scores = []
        for rows in (dev, test):
            right = sum(read[r[1]][name] == r[column] for r in rows)
            unknown = sum(read[r[1]][name] is None for r in rows)
            scores.append(f"{right}/{len(rows)} right, {unknown} unknown")
        out.append(f"\n{name}: dev {scores[0]}; test {scores[1]}.")
    out += ["", "## Every urgent mistake (both halves)", ""]
    mistakes = []
    for name, flagged in readers.items():
        for half, rows in (("dev", dev), ("test", test)):
            missed, false = _urgent_counts(rows, flagged)
            for kind, lines in (("MISSED", missed), ("false alarm", false)):
                mistakes += [
                    f"- {name}, {half}, {kind}: {line} (Prism yes={answers[line]['prism']['urgent']['noul']:.2f}, "
                    f"live={answers[line]['live']})" for line in lines
                ]
    out += mistakes or ["None."]
    for name, column, options in (("mood", 2, feelings.MOODS), ("intent", 3, feelings.INTENTS)):
        out += ["", f"## {name}, test half", "", *_labels(test, read, name, column, options)]
        out += ["", "Wrong or unknown:"]
        out += [f"- {r[1]} — truth {r[column]}, read {read[r[1]][name] or 'unknown'} "
                f"(Prism: {answers[r[1]]['prism'][name]['choice']} "
                f"{max(answers[r[1]]['prism'][name]['probabilities'].values()):.2f})"
                for r in test if read[r[1]][name] != r[column]]
    confidence, urgent = _picks(dev, answers)
    out += ["", "## Threshold sweep, dev half", "",
            f"The dev half picks confidence {confidence} and urgent yes {urgent}.", "", *_sweep(dev, answers)]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", action="store_true", help="ask Sarvam again for every line")
    answers = _collect(parser.parse_args().fresh)
    path = RESULTS / "feelings.md"
    path.write_text(report(answers))
    print(path.read_text())


if __name__ == "__main__":
    main()
