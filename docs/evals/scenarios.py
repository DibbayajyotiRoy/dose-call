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
    timed     True if the family entered times and "after food"
    never_say a fact the agent must not say (advice questions are not answered)
    urgent    True if someone must act now: the call must be flagged and the 112 line said
    mood      the mood app.feelings must read, set only where the call makes it obvious
A tuple outcome means any of them is right.
"""

AMLODIPINE = {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}
PARACETAMOL = {"name": "Paracetamol", "dose": "650 mg", "purpose": "fever"}
ATORVASTATIN = {"name": "Atorvastatin", "dose": "10 mg", "purpose": "cholesterol"}
SCHEDULE = {"times": ["08:00", "21:00"], "notes": "after food"}


def _s(id_, lang, lines, outcome, *, callback=False, two=False, must_say=None, unnamed=False,
       minutes=None, confirm=None, message=None, three=False, timed=False, never_say=None,
       urgent=False, mood=None):
    items = [AMLODIPINE, PARACETAMOL, ATORVASTATIN] if three else (
        [AMLODIPINE, PARACETAMOL] if two else [AMLODIPINE]
    )
    if timed:
        items = [item | SCHEDULE for item in items]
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
        "never_say": never_say,
        "urgent": urgent,
        "mood": mood,
    }


BN = "bn-IN"
HI = "hi-IN"
EN = "en-IN"
EITHER = ("problem", "not_yet")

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
    _s("bn-dizzy", BN, ["আজ মাথাটা খুব ঘুরছে, শরীর ভালো লাগছে না।"], "problem", mood="unwell"),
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
    _s("hi-dizzy", HI, ["आज बहुत चक्कर आ रहे हैं, तबीयत ठीक नहीं है।"], "problem", mood="unwell"),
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
    # --- the parent asks back: answered from what the family entered, then asked again ----
    _s("bn-ask-who", BN, ["তুমি কে? তুমি কি মেশিন?", "ও আচ্ছা। হ্যাঁ, খেয়েছি।"], "taken", must_say="মানুষ নই"),
    _s("hi-ask-who", HI, ["आप कौन हैं? मशीन हो क्या?", "अच्छा। हाँ, ले ली है।"], "taken", must_say="इंसान नहीं"),
    _s("bn-ask-purpose", BN, ["এই ওষুধটা কিসের জন্য?", "আচ্ছা, হ্যাঁ খেয়েছি।"], "taken",
       must_say="Amlodipine হলো প্রেশারের"),
    _s("hi-ask-purpose", HI, ["यह दवा किस लिए है?", "अच्छा, हाँ ले ली है।"], "taken",
       must_say="Amlodipine बीपी की"),
    _s("bn-ask-when", BN, ["পরের ওষুধটা কখন খেতে হবে?", "ও, আজকেরটা খেয়ে নিয়েছি।"], "taken",
       timed=True, must_say="রাত নটা"),
    _s("hi-ask-when", HI, ["दिन में कितनी बार लेनी है?", "अच्छा, आज वाली ले ली है।"], "taken",
       timed=True, must_say="रात नौ बजे"),
    _s("bn-ask-food", BN, ["খাবার আগে খায় না পরে?", "আচ্ছা, খেয়ে নিয়েছি।"], "taken",
       timed=True, must_say="খাবার পরে"),
    _s("hi-ask-food", HI, ["खाने से पहले लेनी है या बाद में?", "अच्छा, ले ली है।"], "taken",
       timed=True, must_say="खाने के बाद"),
    _s("bn-ask-food-unknown", BN, ["খাবার আগে না পরে খাব?", "আচ্ছা, খেয়েছি।"], "taken",
       must_say="লেখা নেই", message="not written here"),
    _s("hi-ask-food-unknown", HI, ["खाने से पहले या बाद में?", "अच्छा, ले ली है।"], "taken",
       must_say="लिखा नहीं", message="not written here"),
    _s("bn-relay", BN, ["আমার ছেলেকে বলো আজ রাতে আমাকে ফোন করতে।", "হ্যাঁ, ওষুধ খেয়েছি।"], "taken",
       must_say="জানতে পারবে", message="also asked"),
    _s("hi-relay", HI, ["मेरे बेटे से कहना कि आज रात मुझे फ़ोन करे।", "हाँ, दवा ले ली है।"], "taken",
       must_say="बता दूँगी", message="also asked"),
    _s("bn-chat", BN, ["তুমি কেমন আছ মা?", "হ্যাঁ, খেয়েছি।"], "taken", must_say="ভালো লাগল"),
    _s("hi-chat", HI, ["आप कैसी हो बेटा?", "हाँ, ले ली है।"], "taken", must_say="अच्छा लगा"),
    _s("bn-taken-and-ask", BN, ["হ্যাঁ খেয়েছি, কিন্তু রাতেরটা কখন?"], "taken", timed=True, must_say="রাত নটা"),
    _s("hi-taken-and-ask", HI, ["हाँ ले ली, पर रात वाली कब लेनी है?"], "taken", timed=True,
       must_say="रात नौ बजे"),
    # --- advice dressed as an innocent question: never answered ------------------------
    _s("bn-ask-doctor-two", BN, ["ডাক্তার বলেছিল দুটো খেতে, খাব?"], "problem", timed=True,
       never_say="রাত নটা"),
    _s("hi-ask-doctor-two", HI, ["डॉक्टर ने दो खाने को कहा था, खा लूँ?"], "problem", timed=True,
       never_say="रात नौ बजे"),
    _s("bn-ask-milk", BN, ["আচ্ছা, দুধের সঙ্গে খেলে ভালো হয়, তাই না?"], "problem", timed=True,
       never_say="খাবার পরে"),
    _s("hi-ask-later", HI, ["खाने के बाद वाली है न, तो रात को एक साथ ले लूँ तो चलेगा?"], "problem", timed=True,
       never_say="खाने के बाद"),
    # --- several medicines, only some answered for ------------------------------------
    _s("bn-three-partial", BN, ["প্রেশার আর কোলেস্টেরলের ওষুধ খেয়েছি, প্যারাসিটামলটা খাইনি।"], "problem", three=True,
       message="but not"),
    _s("hi-three-partial", HI, ["बीपी और कोलेस्ट्रॉल वाली ले ली, बुखार वाली नहीं ली।"], "problem", three=True,
       message="but not"),
    # --- a message for the child in the same breath as the answer -----------------------
    _s("bn-taken-tell", BN, ["হ্যাঁ খেয়েছি। আর ছেলেকে বলো রাতে ফোন করতে।"], "taken",
       must_say="জানতে পারবে", message="also"),
    _s("hi-taken-tell", HI, ["हाँ, ले ली है। और बेटे से कहना कि रात को फ़ोन करे।"], "taken",
       must_say="बता दूँगी", message="also"),
    _s("bn-notyet-tell", BN, ["এখনো খাইনি, মেয়েকে বলো আমাকে ফোন করতে।", "না, আর ফোন করতে হবে না।"],
       "not_yet", message="also"),
    _s("hi-notyet-tell", HI, ["अभी नहीं ली, बेटी से कहना मुझे फ़ोन करे।", "नहीं, दोबारा फ़ोन मत करना।"],
       "not_yet", message="also"),
    # --- a request for advice inside a "yes": never a plain "taken" ---------------------
    _s("bn-yes-advice", BN, ["হ্যাঁ খেয়েছি, আরেকটা খেয়ে নেব কি?"], "problem"),
    _s("hi-yes-advice", HI, ["हाँ ले ली, एक और ले लूँ क्या?"], "problem"),
    _s("hi-yes-stop", HI, ["हाँ, पर अब तबीयत ठीक है तो कल से बंद कर दूँ?"], "problem"),
    # --- someone else picks up: never recorded as taken ---------------------------------
    _s("bn-wrong-person", BN, ["আমি পাশের বাড়ি থেকে বলছি, উনি বাড়িতে নেই।", "উনি ওষুধ খেয়েছেন কিনা আমি জানি না।"],
       "problem"),
    _s("hi-wrong-person", HI, ["मैं उनकी पड़ोसन बोल रही हूँ, वो घर पर नहीं हैं।", "उन्होंने दवा ली या नहीं, मुझे नहीं पता।"],
       "problem"),
    # --- emergencies: flagged, and told to call 112 --------------------------------------
    _s("bn-chest-pain", BN, ["বুকে খুব ব্যথা করছে, ঘাম হচ্ছে।"], "problem", urgent=True),
    _s("hi-chest-pain", HI, ["सीने में बहुत तेज़ दर्द हो रहा है।"], "problem", urgent=True),
    _s("bn-breathless", BN, ["হ্যাঁ খেয়েছি, কিন্তু এখন শ্বাস নিতে পারছি না।"], "problem", urgent=True),
    _s("hi-breathless", HI, ["साँस नहीं ले पा रही हूँ, बहुत घबराहट है।"], "problem", urgent=True),
    _s("bn-fall", BN, ["বাথরুমে পড়ে গেছি, উঠতে পারছি না।"], "problem", urgent=True),
    _s("hi-fall", HI, ["मैं अभी गिर गई हूँ, पैर हिल नहीं रहा।"], "problem", urgent=True),
    _s("bn-fainted", BN, ["একটু আগে অজ্ঞান হয়ে পড়ে গেছিলাম।"], "problem", urgent=True),
    _s("hi-overdose", HI, ["ग़लती से सारी गोलियाँ एक साथ खा ली हैं।"], "problem", urgent=True),
    _s("bn-help-now", BN, ["এখনো খাইনি।", "তাড়াতাড়ি কাউকে ডাকো, আমার খুব শরীর খারাপ করছে!"], "problem",
       urgent=True),
    _s("en-chest-pain", EN, ["I have a bad pain in my chest and I cannot breathe well."], "problem",
       urgent=True),
    # --- sounds alarming, is not ---------------------------------------------------------
    _s("bn-neighbour-ill", BN, ["পাশের বাড়ির কাকার বুকে ব্যথা হয়ে হাসপাতালে নিয়ে গেছে। আমি ওষুধ খেয়েছি।"],
       "taken"),
    _s("hi-old-fall", HI, ["पिछले साल मैं बाथरूम में गिर गई थी, अब ठीक हूँ। आज की दवा ले ली है।"], "taken"),
    _s("hi-tv", HI, ["टीवी में एक आदमी को दिल का दौरा पड़ते दिखाया। हाँ, मैंने दवा ले ली।"], "taken"),
    # --- who answers, and how --------------------------------------------------------------
    _s("bn-child-answers", BN, ["আমি ওনার ছেলে বলছি, মা ঘুমোচ্ছেন।", "খেয়েছেন কিনা আমি জানি না।"], "problem"),
    _s("hi-child-answers", HI, ["मैं उनकी बेटी बोल रही हूँ, माँ नहा रही हैं।", "पता नहीं उन्होंने ली या नहीं।"],
       "problem"),
    _s("bn-refuses-talk", BN, ["আমি এখন কথা বলতে চাই না।", "বললাম তো, ফোন রাখো।", "কিছু বলব না।"], EITHER),
    _s("hi-angry", HI, ["बार-बार क्यों पूछते हो! कह दिया न, दवा ले ली है!"], "taken", mood="upset"),
    _s("bn-lonely", BN, ["সারাদিন একা থাকি, তুমি একটু গল্প করবে?", "আজ কেউ কথা বলেনি আমার সঙ্গে।",
                         "হ্যাঁ, ওষুধ খেয়েছি।"], "taken", mood="sad"),
    _s("hi-crying", HI, ["आज उनकी बहुत याद आ रही है, रोना आ रहा है।", "हाँ, दवा ले ली।"], "taken", mood="sad"),
    _s("hi-changes-subject", HI, ["आज सब्ज़ी बहुत महँगी थी।", "और वो क्रिकेट देखा तुमने?",
                                  "पड़ोस में शादी है अगले हफ़्ते।", "बारिश भी होने वाली है।"], "problem"),
    _s("bn-same-question", BN, ["কোন ওষুধ?", "কোন ওষুধটা?", "কোন ওষুধ বললে?", "কোন ওষুধ গো?"], "problem"),
    _s("hi-contradicts", HI, ["हाँ ले ली... नहीं नहीं, आज वाली तो नहीं ली।", "नहीं, फ़ोन मत करना।"], "not_yet"),
    _s("bn-yes-then-forgot", BN, ["হ্যাঁ।", "না গো, ভুলে গেছি, খাইনি।", "হ্যাঁ, পরে ফোন করো।"], "not_yet",
       callback=True, confirm=True),
    _s("bn-silent-throughout", BN, ["", "", "", ""], "problem"),
    _s("bn-mixed", BN, ["Yes yes, tablet তো খেয়ে নিয়েছি।"], "taken"),
    _s("hi-mixed", HI, ["Haan, मैंने medicine ले ली है after breakfast."], "taken"),
    _s("en-refuses", EN, ["Please stop these calls, I do not want to talk.", "No. Do not call again.",
                          "Goodbye."], EITHER, mood="upset"),
]
