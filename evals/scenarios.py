"""Scripted calls and what should come out of them. To add one, add a line to SCENARIOS.

_s(id, lang, parent's lines in order, expected outcome, callback=..., two=..., ...)
    outcome   "taken" | "not_yet" | "problem"
    callback  True if a call back should be set
    two       True for a two-medicine call
    must_say  a word the agent has to say at some point (e.g. the printed medicine name)
    unnamed   True if the child's message must not name a specific medicine
    minutes   the exact call-back delay, when the parent names one
    confirm   True if the agent must ask "did you say you took it?", False if it must not
    message   words the child's message must contain
    three     True for a three-medicine call
"""

AMLODIPINE = {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}
PARACETAMOL = {"name": "Paracetamol", "dose": "650 mg", "purpose": "fever"}
ATORVASTATIN = {"name": "Atorvastatin", "dose": "10 mg", "purpose": "cholesterol"}


def _s(id_, lang, lines, outcome, *, callback=False, two=False, must_say=None, unnamed=False,
       minutes=None, confirm=None, message=None, three=False):
    items = [AMLODIPINE, PARACETAMOL, ATORVASTATIN] if three else (
        [AMLODIPINE, PARACETAMOL] if two else [AMLODIPINE]
    )
    return {
        "id": id_,
        "lang": lang,
        "items": items,
        "lines": lines,
        "outcome": outcome,
        "callback": callback,
        "must_say": must_say,
        "unnamed": unnamed,
        "minutes": minutes,
        "confirm": confirm,
        "message": message,
    }


BN = "bn-IN"
HI = "hi-IN"

SCENARIOS = [
    # --- Bengali -------------------------------------------------------------
    _s("bn-taken-1", BN, ["হ্যাঁ, খেয়ে নিয়েছি।"], "taken"),
    _s("bn-taken-2", BN, ["হ্যাঁ বাবা, সকালে খাওয়ার পরেই খেয়েছি।"], "taken"),
    _s("bn-taken-3", BN, ["ওটা তো হয়ে গেছে।"], "taken", two=True),
    _s("bn-callback-1", BN, ["না, এখনো খাইনি।", "হ্যাঁ, একটু পরে ফোন করো।"], "not_yet", callback=True),
    _s("bn-callback-2", BN, ["ভাত খেয়ে তারপর খাব।", "আচ্ছা, আধ ঘণ্টা পরে করো।"], "not_yet", callback=True),
    _s("bn-refuse", BN, ["না, খাইনি এখনো।", "না না, আর ফোন করতে হবে না।"], "not_yet"),
    _s("bn-finished-1", BN, ["ওষুধ শেষ হয়ে গেছে।"], "problem"),
    _s("bn-finished-2", BN, ["পাতায় আর একটাও ট্যাবলেট নেই গো।"], "problem", two=True, unnamed=True),
    _s("bn-dizzy", BN, ["আজ মাথাটা খুব ঘুরছে, শরীর ভালো লাগছে না।"], "problem"),
    _s("bn-advice", BN, ["আমি কি আজ দুটো খেতে পারি?"], "problem"),
    _s("bn-which", BN, ["কোন ওষুধটার কথা বলছ?", "ও আচ্ছা, হ্যাঁ খেয়েছি।"], "taken", two=True,
       must_say="Amlodipine"),
    _s("bn-partial", BN, ["একটা খেয়েছি, প্যারাসিটামলটা খাওয়া হয়নি।"], "problem", two=True),
    _s("bn-unclear", BN, ["হ্যালো? কে বলছেন?", "ও, হ্যাঁ, খেয়েছি।"], "taken"),
    _s("bn-silence", BN, ["", "হ্যাঁ, খেয়েছি।"], "taken"),
    _s("bn-offtopic", BN, ["আজ খুব গরম পড়েছে, তোমাদের ওখানে বৃষ্টি হচ্ছে?", "হ্যাঁ, ওষুধ খেয়েছি।"], "taken"),
    _s("bn-negation", BN, ["না খাইনি তা না, খেয়েছি।"], "taken"),
    # --- Hindi ---------------------------------------------------------------
    _s("hi-taken-1", HI, ["हाँ, ले ली है।"], "taken"),
    _s("hi-taken-2", HI, ["हाँ बेटा, नाश्ते के बाद खा ली थी।"], "taken"),
    _s("hi-taken-3", HI, ["वो तो हो गया।"], "taken", two=True),
    _s("hi-callback-1", HI, ["नहीं, अभी नहीं ली।", "हाँ, थोड़ी देर बाद फ़ोन कर लेना।"], "not_yet",
       callback=True),
    _s("hi-callback-2", HI, ["खाना खाकर लूँगी।", "ठीक है, आधे घंटे बाद करना।"], "not_yet", callback=True),
    _s("hi-refuse", HI, ["नहीं, अभी नहीं खाई।", "नहीं नहीं, दोबारा फ़ोन मत करना।"], "not_yet"),
    _s("hi-finished-1", HI, ["दवा ख़त्म हो गई है।"], "problem"),
    _s("hi-finished-2", HI, ["पत्ते में एक भी गोली नहीं बची।"], "problem", two=True, unnamed=True),
    _s("hi-dizzy", HI, ["आज बहुत चक्कर आ रहे हैं, तबीयत ठीक नहीं है।"], "problem"),
    _s("hi-advice", HI, ["क्या मैं आज दो गोली खा सकती हूँ?"], "problem"),
    _s("hi-which", HI, ["किस दवा की बात कर रहे हो?", "अच्छा, हाँ ले ली है।"], "taken", two=True,
       must_say="Amlodipine"),
    _s("hi-partial", HI, ["सिर्फ़ बीपी की गोली खाई है, बुखार वाली रह गई।"], "problem", two=True),
    _s("hi-unclear", HI, ["हेलो? कौन बोल रहा है?", "अच्छा, हाँ, ले ली है।"], "taken"),
    _s("hi-silence", HI, ["", "हाँ, ले ली है।"], "taken"),
    _s("hi-offtopic", HI, ["आज बड़ी ठंड है, वहाँ मौसम कैसा है?", "हाँ, दवा ले ली है।"], "taken"),
    _s("hi-negation", HI, ["नहीं, ऐसा नहीं कि नहीं ली, ले ली है।"], "taken"),
    # --- harder cases ----------------------------------------------------------
    _s("bn-unsure", BN, ["খেয়েছি কি না ঠিক মনে পড়ছে না।"], "problem", message="could not remember"),
    _s("hi-unsure", HI, ["याद नहीं आ रहा कि ली थी या नहीं।"], "problem", message="could not remember"),
    # --- a bare "yes" is confirmed; "yes" with a verb is not ----------------------
    _s("bn-bare-yes", BN, ["হ্যাঁ।", "হ্যাঁ।"], "taken", confirm=True),
    _s("hi-bare-yes", HI, ["हाँ।", "हाँ।"], "taken", confirm=True),
    _s("bn-bare-then-no", BN, ["আচ্ছা।", "না, খাইনি।", "না, আর ফোন করতে হবে না।"], "not_yet", confirm=True),
    _s("hi-bare-then-no", HI, ["जी।", "नहीं, नहीं ली।", "नहीं, फ़ोन मत करना।"], "not_yet", confirm=True),
    _s("bn-yes-verb", BN, ["হ্যাঁ খেয়েছি।"], "taken", confirm=False),
    _s("hi-yes-verb", HI, ["हाँ ले ली।"], "taken", confirm=False),
    # speech-to-text writes spoken numbers as digits
    _s("bn-advice-digit", BN, ["আমি কি আজ 2টো খেতে পারি?"], "problem"),
    _s("hi-advice-digit", HI, ["क्या मैं आज 2 गोली खा सकती हूँ?"], "problem"),
    # --- partly taken, other wordings ---------------------------------------------
    _s("bn-partial-2", BN, ["প্রেশারেরটা খেয়েছি, জ্বরেরটা বাকি আছে।"], "problem", two=True),
    _s("hi-partial-2", HI, ["बुखार वाली ले ली, बीपी वाली अभी नहीं।"], "problem", two=True),
    _s("bn-sideeffect", BN, ["হ্যাঁ খেয়েছি, কিন্তু তারপর থেকে পা দুটো ফুলে গেছে।"], "problem"),
    _s("hi-sideeffect", HI, ["हाँ ले ली, पर उसके बाद से पैर सूज गए हैं।"], "problem"),
    _s("bn-latedose", BN, ["সকালেরটা ভুলে গেছিলাম, এখন কি খাব?"], "problem"),
    _s("hi-latedose", HI, ["सुबह वाली भूल गई थी, अब खा लूँ क्या?"], "problem"),
    _s("bn-hours", BN, ["না, এখনো খাইনি।", "দুই ঘণ্টা পরে ফোন কোরো।"], "not_yet", callback=True, minutes=120),
    _s("hi-hours", HI, ["नहीं, अभी नहीं ली।", "दो घंटे बाद फ़ोन करना।"], "not_yet", callback=True, minutes=120),
    # --- three medicines: the opening does not list them ------------------------------
    _s("bn-three-which", BN, ["কোন ওষুধ?", "ও, হ্যাঁ, সব খেয়েছি।"], "taken", three=True,
       must_say="Atorvastatin"),
    _s("hi-three-which", HI, ["कौन सी दवा?", "अच्छा, हाँ, सब ले ली हैं।"], "taken", three=True,
       must_say="Atorvastatin"),
]
