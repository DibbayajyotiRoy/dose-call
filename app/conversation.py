"""What the agent says on a call.

The model understands the parent; this module decides what happens and what is said. The parent
may ask questions back: the model only says which kind of question it was, and the answer is built
here from fixed lines and the facts the family entered. Every spoken sentence is a template. The
only model-written words ever spoken are what a medicine is for, when PURPOSE_WORDS has no entry,
and those are checked first. Anything that would need medical advice gets one fixed closing line.

NEEDS NATIVE REVIEW: the `urgent` line in TALK in all 11 languages; the ta, te, mr, gu, kn, ml, pa and od lines in PHRASES and TALK (and their
"at HH:MM" clock lines) have not been read by a native speaker; nor have the Bengali and Hindi
lines in TALK, the time words and NOTE_LINES.
"""
import json
import logging
import random
import re
import unicodedata
from typing import NamedTuple

from app import config, sarvam

log = logging.getLogger(__name__)

# {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}, plus optionally
# "times": ["08:00"] and "notes": "after food"
Item = dict

HEARD = ("problem", "unsure", "taken", "not_yet", "question", "unclear")
QUESTIONS = ("which", "purpose", "when", "food", "who", "tell", "chat")
MAX_PURPOSE_CHARS = 30  # a purpose word is a short noun phrase, not a sentence
MAX_PURPOSE_WORDS = 3
MAX_MESSAGE_CHARS = 200
PURPOSE_MAX_TOKENS = 200
URGENT_PREFIX = "Urgent: "  # starts the child's message when someone must act now
JUDGE_MAX_TOKENS = 400
MAX_LISTED_IN_OPENING = 2  # more than this and the opening just says "your medicines"


class Phrases(NamedTuple):
    """Fixed lines for one language."""

    disclosure: str  # always starts the call
    question: str  # opening, {medicines}
    question_all: str  # opening for more medicines than are worth listing
    noun: str  # "medicine", follows the purpose word
    joiner: str  # "and"
    ask_again: str  # words we could not make sense of
    unheard: str  # nothing was heard at all
    offer: str  # also how the next turn knows the parent is answering about a call back
    closing: str  # problems: no advice, the child will be told
    thanks: tuple[str, ...]  # taken
    will_call: tuple[str, ...]  # not yet, call back agreed, {when}
    noted: str  # not yet, no call back
    confirm: str  # after a bare "yes" or "okay", before believing it


PHRASES = {
    "hi-IN": Phrases(
        "{name}, मैं आपके रिश्तेदार की AI सहायक हूँ।",
        "क्या आपने {medicines} ले ली?",
        "क्या आपने अपनी दवाएँ ले लीं?",
        "दवा",
        "और",
        "माफ़ कीजिए, मैं समझ नहीं पाई। क्या आपने दवा ले ली है?",
        "आपकी आवाज़ नहीं आ रही। क्या आपने दवा ले ली है?",
        "कोई बात नहीं। क्या मैं थोड़ी देर बाद फिर से फ़ोन करूँ?",
        "ठीक है। दवा के बारे में मैं सलाह नहीं दे सकती, पर {child} को बता दूँगी। अपना ध्यान रखिए।",
        ("बहुत अच्छा, धन्यवाद। अपना ध्यान रखिए।", "अच्छी बात है, धन्यवाद। अपना ख़याल रखिए।"),
        ("ठीक है, मैं {when} फिर फ़ोन करूँगी।", "अच्छा, मैं आपको {when} फिर फ़ोन करूँगी।"),
        "ठीक है, मैं {child} को बता दूँगी। अपना ध्यान रखिए।",
        "क्या आपने कहा कि आपने दवा ले ली है?",
    ),
    "bn-IN": Phrases(
        "{name}, আমি আপনার আত্মীয়ের AI সহায়ক।",
        "{medicines} খেয়েছেন?",
        "আপনার ওষুধগুলো খেয়েছেন?",
        "ওষুধ",
        "আর",
        "মাফ করবেন, আমি বুঝতে পারিনি। আপনি কি ওষুধ খেয়েছেন?",
        "আপনার কথা শুনতে পাচ্ছি না। আপনি কি ওষুধ খেয়েছেন?",
        "ঠিক আছে। আমি কি একটু পরে আবার ফোন করব?",
        "আচ্ছা। ওষুধ নিয়ে আমি কোনো পরামর্শ দিতে পারি না, তবে {child} এটা জানতে পারবে। ভালো থাকবেন।",
        ("খুব ভালো, ধন্যবাদ। ভালো থাকবেন।", "বাহ, খুব ভালো। ভালো থাকবেন।"),
        ("আচ্ছা, আমি {when} আবার ফোন করব।", "ঠিক আছে, আমি আপনাকে {when} আবার ফোন করব।"),
        "আচ্ছা, {child} এটা জানতে পারবে। ভালো থাকবেন।",
        "আপনি কি বললেন যে ওষুধ খেয়েছেন?",
    ),
    "ta-IN": Phrases(
        "வணக்கம் {name}, நான் ஒரு AI உதவியாளர், உங்கள் உறவினர் சார்பாக அழைக்கிறேன்.",
        "{medicines} சாப்பிட்டீர்களா?",
        "உங்கள் மருந்துகளைச் சாப்பிட்டீர்களா?",
        "மருந்து",
        "மற்றும்",
        "மன்னிக்கவும், எனக்குப் புரியவில்லை. மருந்து சாப்பிட்டீர்களா?",
        "உங்கள் குரல் கேட்கவில்லை. மருந்து சாப்பிட்டீர்களா?",
        "பரவாயில்லை. கொஞ்ச நேரம் கழித்து மீண்டும் அழைக்கட்டுமா?",
        "சரி. மருந்து பற்றி என்னால் ஆலோசனை சொல்ல முடியாது, ஆனால் {child} இதைத் தெரிந்துகொள்வார். உடம்பைப் பார்த்துக்கொள்ளுங்கள்.",
        ("மிகவும் நல்லது, நன்றி. உடம்பைப் பார்த்துக்கொள்ளுங்கள்.",),
        ("சரி, கொஞ்ச நேரம் கழித்து மீண்டும் அழைக்கிறேன்.",),
        "சரி, {child} இதைத் தெரிந்துகொள்வார். உடம்பைப் பார்த்துக்கொள்ளுங்கள்.",
        "மருந்து சாப்பிட்டதாகச் சொன்னீர்களா?",
    ),
    "te-IN": Phrases(
        "నమస్కారం {name}, నేను ఒక AI సహాయకురాలిని, మీ బంధువు తరఫున ఫోన్ చేస్తున్నాను.",
        "{medicines} వేసుకున్నారా?",
        "మీ మందులు వేసుకున్నారా?",
        "మందు",
        "మరియు",
        "క్షమించండి, నాకు అర్థం కాలేదు. మందు వేసుకున్నారా?",
        "మీ మాట వినిపించడం లేదు. మందు వేసుకున్నారా?",
        "పర్వాలేదు. కాసేపటి తర్వాత మళ్ళీ ఫోన్ చేయనా?",
        "సరే. మందుల గురించి నేను సలహా ఇవ్వలేను, కానీ {child} ఈ విషయం తెలుసుకుంటారు. ఆరోగ్యం జాగ్రత్త.",
        ("చాలా మంచిది, ధన్యవాదాలు. ఆరోగ్యం జాగ్రత్త.",),
        ("సరే, కాసేపటి తర్వాత మళ్ళీ ఫోన్ చేస్తాను.",),
        "సరే, {child} ఈ విషయం తెలుసుకుంటారు. ఆరోగ్యం జాగ్రత్త.",
        "మందు వేసుకున్నానని చెప్పారా?",
    ),
    "mr-IN": Phrases(
        "नमस्कार {name}, मी एक AI सहाय्यक आहे आणि तुमच्या नातेवाईकांच्या वतीने फोन करत आहे.",
        "तुम्ही {medicines} घेतलं का?",
        "तुम्ही तुमची औषधं घेतलीत का?",
        "औषध",
        "आणि",
        "माफ करा, मला समजलं नाही. तुम्ही औषध घेतलं का?",
        "तुमचा आवाज येत नाही. तुम्ही औषध घेतलं का?",
        "हरकत नाही. थोड्या वेळाने पुन्हा फोन करू का?",
        "ठीक आहे. औषधाबद्दल मी सल्ला देऊ शकत नाही, पण मी {child} यांना कळवते. काळजी घ्या.",
        ("खूप छान, धन्यवाद. काळजी घ्या.",),
        ("ठीक आहे, मी थोड्या वेळाने पुन्हा फोन करेन.",),
        "ठीक आहे, मी {child} यांना कळवते. काळजी घ्या.",
        "तुम्ही औषध घेतलं असं म्हणालात का?",
    ),
    "gu-IN": Phrases(
        "નમસ્તે {name}, હું એક AI સહાયક છું અને તમારા સંબંધી વતી ફોન કરું છું.",
        "તમે {medicines} લીધી?",
        "તમે તમારી દવાઓ લીધી?",
        "દવા",
        "અને",
        "માફ કરશો, મને સમજાયું નહીં. તમે દવા લીધી?",
        "તમારો અવાજ સંભળાતો નથી. તમે દવા લીધી?",
        "કંઈ વાંધો નહીં. થોડી વાર પછી ફરી ફોન કરું?",
        "ભલે. દવા વિશે હું સલાહ આપી શકતી નથી, પણ {child} ને જણાવી દઈશ. તમારું ધ્યાન રાખજો.",
        ("બહુ સરસ, આભાર. તમારું ધ્યાન રાખજો.",),
        ("ભલે, હું થોડી વાર પછી ફરી ફોન કરીશ.",),
        "ભલે, હું {child} ને જણાવી દઈશ. તમારું ધ્યાન રાખજો.",
        "તમે દવા લીધી એમ કહ્યું?",
    ),
    "kn-IN": Phrases(
        "ನಮಸ್ಕಾರ {name}, ನಾನು ಒಬ್ಬ AI ಸಹಾಯಕಿ, ನಿಮ್ಮ ಸಂಬಂಧಿಯ ಪರವಾಗಿ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇನೆ.",
        "{medicines} ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ನಿಮ್ಮ ಔಷಧಿಗಳನ್ನು ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ಔಷಧಿ",
        "ಮತ್ತು",
        "ಕ್ಷಮಿಸಿ, ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ. ಔಷಧಿ ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ನಿಮ್ಮ ಮಾತು ಕೇಳಿಸುತ್ತಿಲ್ಲ. ಔಷಧಿ ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ಪರವಾಗಿಲ್ಲ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡಲೇ?",
        "ಸರಿ. ಔಷಧಿಯ ಬಗ್ಗೆ ನಾನು ಸಲಹೆ ನೀಡಲಾರೆ, ಆದರೆ {child} ಇದನ್ನು ತಿಳಿದುಕೊಳ್ಳುತ್ತಾರೆ. ಆರೋಗ್ಯ ನೋಡಿಕೊಳ್ಳಿ.",
        ("ತುಂಬಾ ಒಳ್ಳೆಯದು, ಧನ್ಯವಾದಗಳು. ಆರೋಗ್ಯ ನೋಡಿಕೊಳ್ಳಿ.",),
        ("ಸರಿ, ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತೇನೆ.",),
        "ಸರಿ, {child} ಇದನ್ನು ತಿಳಿದುಕೊಳ್ಳುತ್ತಾರೆ. ಆರೋಗ್ಯ ನೋಡಿಕೊಳ್ಳಿ.",
        "ಔಷಧಿ ತೆಗೆದುಕೊಂಡೆ ಎಂದು ಹೇಳಿದಿರಾ?",
    ),
    "ml-IN": Phrases(
        "നമസ്കാരം {name}, ഞാൻ ഒരു AI സഹായിയാണ്, നിങ്ങളുടെ ബന്ധുവിന്റെ ഭാഗത്തുനിന്ന് വിളിക്കുന്നു.",
        "{medicines} കഴിച്ചോ?",
        "നിങ്ങളുടെ മരുന്നുകൾ കഴിച്ചോ?",
        "മരുന്ന്",
        "ഒപ്പം",
        "ക്ഷമിക്കണം, എനിക്ക് മനസ്സിലായില്ല. മരുന്ന് കഴിച്ചോ?",
        "നിങ്ങൾ പറയുന്നത് കേൾക്കുന്നില്ല. മരുന്ന് കഴിച്ചോ?",
        "സാരമില്ല. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും വിളിക്കട്ടെ?",
        "ശരി. മരുന്നിനെക്കുറിച്ച് എനിക്ക് ഉപദേശം നൽകാനാവില്ല, പക്ഷേ {child} ഇത് അറിയും. ശ്രദ്ധിക്കണേ.",
        ("വളരെ നല്ലത്, നന്ദി. ശ്രദ്ധിക്കണേ.",),
        ("ശരി, കുറച്ചു കഴിഞ്ഞ് വീണ്ടും വിളിക്കാം.",),
        "ശരി, {child} ഇത് അറിയും. ശ്രദ്ധിക്കണേ.",
        "മരുന്ന് കഴിച്ചു എന്നാണോ പറഞ്ഞത്?",
    ),
    "pa-IN": Phrases(
        "ਸਤ ਸ੍ਰੀ ਅਕਾਲ {name}, ਮੈਂ ਇੱਕ AI ਸਹਾਇਕ ਹਾਂ ਅਤੇ ਤੁਹਾਡੇ ਰਿਸ਼ਤੇਦਾਰ ਵੱਲੋਂ ਫ਼ੋਨ ਕਰ ਰਹੀ ਹਾਂ।",
        "ਕੀ ਤੁਸੀਂ {medicines} ਲੈ ਲਈ?",
        "ਕੀ ਤੁਸੀਂ ਆਪਣੀਆਂ ਦਵਾਈਆਂ ਲੈ ਲਈਆਂ?",
        "ਦਵਾਈ",
        "ਅਤੇ",
        "ਮਾਫ਼ ਕਰਨਾ, ਮੈਨੂੰ ਸਮਝ ਨਹੀਂ ਆਇਆ। ਕੀ ਤੁਸੀਂ ਦਵਾਈ ਲੈ ਲਈ ਹੈ?",
        "ਤੁਹਾਡੀ ਆਵਾਜ਼ ਨਹੀਂ ਆ ਰਹੀ। ਕੀ ਤੁਸੀਂ ਦਵਾਈ ਲੈ ਲਈ ਹੈ?",
        "ਕੋਈ ਗੱਲ ਨਹੀਂ। ਕੀ ਮੈਂ ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਫ਼ੋਨ ਕਰਾਂ?",
        "ਠੀਕ ਹੈ। ਦਵਾਈ ਬਾਰੇ ਮੈਂ ਸਲਾਹ ਨਹੀਂ ਦੇ ਸਕਦੀ, ਪਰ {child} ਨੂੰ ਦੱਸ ਦਿਆਂਗੀ। ਆਪਣਾ ਖ਼ਿਆਲ ਰੱਖੋ।",
        ("ਬਹੁਤ ਵਧੀਆ, ਧੰਨਵਾਦ। ਆਪਣਾ ਖ਼ਿਆਲ ਰੱਖੋ।",),
        ("ਠੀਕ ਹੈ, ਮੈਂ ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਫ਼ੋਨ ਕਰਾਂਗੀ।",),
        "ਠੀਕ ਹੈ, ਮੈਂ {child} ਨੂੰ ਦੱਸ ਦਿਆਂਗੀ। ਆਪਣਾ ਖ਼ਿਆਲ ਰੱਖੋ।",
        "ਕੀ ਤੁਸੀਂ ਕਿਹਾ ਕਿ ਤੁਸੀਂ ਦਵਾਈ ਲੈ ਲਈ ਹੈ?",
    ),
    "od-IN": Phrases(
        "ନମସ୍କାର {name}, ମୁଁ ଜଣେ AI ସହାୟକ, ଆପଣଙ୍କ ସମ୍ପର୍କୀୟଙ୍କ ତରଫରୁ ଫୋନ୍ କରୁଛି।",
        "ଆପଣ {medicines} ଖାଇଛନ୍ତି କି?",
        "ଆପଣ ନିଜ ଔଷଧଗୁଡ଼ିକ ଖାଇଛନ୍ତି କି?",
        "ଔଷଧ",
        "ଏବଂ",
        "କ୍ଷମା କରିବେ, ମୁଁ ବୁଝିପାରିଲି ନାହିଁ। ଆପଣ ଔଷଧ ଖାଇଛନ୍ତି କି?",
        "ଆପଣଙ୍କ କଥା ଶୁଣାଯାଉନାହିଁ। ଆପଣ ଔଷଧ ଖାଇଛନ୍ତି କି?",
        "କିଛି ଅସୁବିଧା ନାହିଁ। ମୁଁ ଟିକେ ପରେ ପୁଣି ଫୋନ୍ କରିବି କି?",
        "ଠିକ୍ ଅଛି। ଔଷଧ ବିଷୟରେ ମୁଁ ପରାମର୍ଶ ଦେଇପାରିବି ନାହିଁ, କିନ୍ତୁ {child} ଏହା ଜାଣିପାରିବେ। ନିଜର ଯତ୍ନ ନେବେ।",
        ("ବହୁତ ଭଲ, ଧନ୍ୟବାଦ। ନିଜର ଯତ୍ନ ନେବେ।",),
        ("ଠିକ୍ ଅଛି, ମୁଁ ଟିକେ ପରେ ପୁଣି ଫୋନ୍ କରିବି।",),
        "ଠିକ୍ ଅଛି, {child} ଏହା ଜାଣିପାରିବେ। ନିଜର ଯତ୍ନ ନେବେ।",
        "ଆପଣ ଔଷଧ ଖାଇଛନ୍ତି ବୋଲି କହିଲେ କି?",
    ),
    "en-IN": Phrases(
        "Hello {name}, I am your family's AI assistant.",
        "Have you taken your {medicines}?",
        "Have you taken your medicines?",
        "medicine",
        "and",
        "Sorry, I did not catch that. Have you taken your medicine?",
        "I cannot hear you. Have you taken your medicine?",
        "That is all right. Shall I call you again in a little while?",
        "All right. I cannot give advice about medicines, but I will tell {child}. Take care.",
        ("Very good, thank you. Take care.", "That is good to hear. Take care."),
        ("All right, I will call you again {when}.", "Okay, I will call you again {when}."),
        "All right, I will tell {child}. Take care.",
        "Did you say you have taken your medicine?",
    ),
}

# How families say the common purposes; the language's word for "medicine" follows.
PURPOSE_WORDS = {
    "hi-IN": {
        "blood pressure": "बीपी की", "diabetes": "शुगर की", "fever": "बुखार की",
        "cholesterol": "कोलेस्ट्रॉल की", "acidity": "गैस की", "pain": "दर्द की",
        "thyroid": "थायराइड की", "heart": "दिल की",
    },
    "bn-IN": {
        "blood pressure": "প্রেশারের", "diabetes": "সুগারের", "fever": "জ্বরের",
        "cholesterol": "কোলেস্টেরলের", "acidity": "গ্যাসের", "pain": "ব্যথার",
        "thyroid": "থাইরয়েডের", "heart": "হার্টের",
    },
}

# When the call back comes, by minutes; None is for any other delay. Languages not listed say
# "after a little while" inside their will_call line.
WHEN = {
    "hi-IN": {
        None: "थोड़ी देर बाद", 10: "दस मिनट बाद", 15: "पंद्रह मिनट बाद", 20: "बीस मिनट बाद",
        30: "आधे घंटे बाद", 45: "पैंतालीस मिनट बाद", 60: "एक घंटे बाद", 90: "डेढ़ घंटे बाद",
        120: "दो घंटे बाद", 180: "तीन घंटे बाद", 240: "चार घंटे बाद",
    },
    "bn-IN": {
        None: "একটু পরে", 10: "দশ মিনিট পরে", 15: "পনেরো মিনিট পরে", 20: "কুড়ি মিনিট পরে",
        30: "আধ ঘণ্টা পরে", 45: "পঁয়তাল্লিশ মিনিট পরে", 60: "এক ঘণ্টা পরে",
        90: "দেড় ঘণ্টা পরে", 120: "দুই ঘণ্টা পরে", 180: "তিন ঘণ্টা পরে", 240: "চার ঘণ্টা পরে",
    },
    "en-IN": {
        None: "in a little while", 10: "in ten minutes", 15: "in fifteen minutes",
        20: "in twenty minutes", 30: "in half an hour", 45: "in forty five minutes",
        60: "in an hour", 90: "in an hour and a half", 120: "in two hours",
        180: "in three hours", 240: "in four hours",
    },
}

class Talk(NamedTuple):
    """Fixed lines for when the parent talks back. {child} is their name, else the `child` word."""

    disclosure: str  # starts the call when the child's name is known
    child: str  # "your family" or "your relative", when the name is not known
    reask: str  # follows every answer; no other line may end like it (answers are counted by it)
    who: str
    unknown: str  # the family did not enter that fact
    purpose: str  # {name}, {medicine}
    tell_ack: str  # a message for the child
    chat: str  # thanks, blessings, how are you
    child_calls: str  # enough questions
    before_food: str
    after_food: str
    with_food: str
    empty_stomach: str
    clock: str  # {time} as HH:MM, for languages without time words
    urgent: str  # an emergency: call 112 or someone nearby


TALK = {
    "hi-IN": Talk(
        "{name}, मैं {child} की AI सहायक हूँ।",
        "आपके रिश्तेदार", "तो, क्या आपने ले ली?",
        "मैं इंसान नहीं, AI सहायक हूँ। {child} की तरफ़ से दवा पूछने के लिए फ़ोन किया है।",
        "यह मेरे पास लिखा नहीं है। मैं {child} से बताने को कहूँगी।",
        "{name} {medicine} है।",
        "ठीक है, मैं {child} को बता दूँगी।", "आपसे बात करके अच्छा लगा।",
        "मैं {child} से कहूँगी कि आपको फ़ोन करें।",
        "खाने से पहले", "खाने के बाद", "खाने के साथ", "खाली पेट", "{time} बजे",
        "अभी 112 पर फ़ोन कीजिए या पास में किसी को बुलाइए। मैं {child} को बता दूँगी।",
    ),
    "bn-IN": Talk(
        "{name}, আমি {child}-এর AI সহায়ক।",
        "আপনার আত্মীয়", "তাহলে, খেয়েছেন কি?",
        "আমি মানুষ নই, AI সহায়ক। {child} চায় আমি আপনার ওষুধের খোঁজ নিই।",
        "এটা আমার কাছে লেখা নেই। {child} আপনাকে জানিয়ে দেবে।",
        "{name} হলো {medicine}।",
        "আচ্ছা, {child} এটা জানতে পারবে।", "আপনার সঙ্গে কথা বলে ভালো লাগল।",
        "{child} আপনাকে ফোন করবে।",
        "খাবার আগে", "খাবার পরে", "খাবারের সঙ্গে", "খালি পেটে", "{time}টায়",
        "এখনই 112 নম্বরে ফোন করুন বা কাছের কাউকে ডাকুন। {child} এটা জানতে পারবে।",
    ),
    "ta-IN": Talk(
        "வணக்கம் {name}, நான் {child} சார்பாக அழைக்கும் AI உதவியாளர்.",
        "உங்கள் உறவினர்", "இப்போது சொல்லுங்கள், சாப்பிட்டீர்களா?",
        "நான் மனிதர் அல்ல, AI உதவியாளர். {child} சார்பாக மருந்து பற்றிக் கேட்கிறேன்.",
        "அது என்னிடம் எழுதப்படவில்லை. {child} உங்களுக்குச் சொல்லும்படி கேட்கிறேன்.",
        "{name} என்பது {medicine}.",
        "சரி, {child} இதைத் தெரிந்துகொள்வார்.", "உங்களுடன் பேசியதில் மகிழ்ச்சி.",
        "{child} உங்களை அழைப்பார்.",
        "சாப்பாட்டுக்கு முன்", "சாப்பாட்டுக்குப் பின்", "சாப்பாட்டுடன்", "வெறும் வயிற்றில்", "{time} மணிக்கு",
        "உடனே 112-ஐ அழையுங்கள் அல்லது அருகில் உள்ள ஒருவரைக் கூப்பிடுங்கள். {child} இதைத் தெரிந்துகொள்வார்.",
    ),
    "te-IN": Talk(
        "నమస్కారం {name}, నేను {child} తరఫున ఫోన్ చేస్తున్న AI సహాయకురాలిని.",
        "మీ బంధువు", "ఇంతకీ, వేసుకున్నారా?",
        "నేను మనిషిని కాదు, AI సహాయకురాలిని. {child} తరఫున మందుల గురించి అడుగుతున్నాను.",
        "అది నా దగ్గర రాసి లేదు. {child} మీకు చెబుతారు.",
        "{name} అంటే {medicine}.",
        "సరే, {child} ఈ విషయం తెలుసుకుంటారు.", "మీతో మాట్లాడటం సంతోషంగా ఉంది.",
        "{child} మీకు ఫోన్ చేస్తారు.",
        "భోజనానికి ముందు", "భోజనం తర్వాత", "భోజనంతో", "ఖాళీ కడుపుతో", "{time} గంటలకు",
        "వెంటనే 112కి ఫోన్ చేయండి లేదా దగ్గరలో ఉన్న ఎవరినైనా పిలవండి. {child} ఈ విషయం తెలుసుకుంటారు.",
    ),
    "mr-IN": Talk(
        "नमस्कार {name}, मी {child} यांच्या वतीने फोन करणारी AI सहाय्यक आहे.",
        "तुमच्या नातेवाईकां", "तर मग, घेतलं का?",
        "मी माणूस नाही, AI सहाय्यक आहे. {child} यांच्या वतीने औषधाबद्दल विचारते आहे.",
        "ते माझ्याकडे लिहिलेलं नाही. {child} यांना सांगायला सांगते.",
        "{name} हे {medicine} आहे.",
        "ठीक आहे, मी {child} यांना कळवते.", "तुमच्याशी बोलून छान वाटलं.",
        "{child} यांना फोन करायला सांगते.",
        "जेवणाआधी", "जेवणानंतर", "जेवणासोबत", "रिकाम्या पोटी", "{time} वाजता",
        "लगेच 112 वर फोन करा किंवा जवळच्या कोणाला तरी बोलवा. मी {child} यांना कळवते.",
    ),
    "gu-IN": Talk(
        "નમસ્તે {name}, હું {child} વતી ફોન કરતી AI સહાયક છું.",
        "તમારા સંબંધી", "તો, તમે લીધી?",
        "હું માણસ નથી, AI સહાયક છું. {child} વતી દવા વિશે પૂછું છું.",
        "તે મારી પાસે લખેલું નથી. હું {child} ને કહેવા કહીશ.",
        "{name} એ {medicine} છે.",
        "ભલે, હું {child} ને જણાવી દઈશ.", "તમારી સાથે વાત કરીને સારું લાગ્યું.",
        "હું {child} ને તમને ફોન કરવા કહીશ.",
        "જમ્યા પહેલાં", "જમ્યા પછી", "જમવાની સાથે", "ખાલી પેટે", "{time} વાગ્યે",
        "હમણાં જ 112 પર ફોન કરો અથવા નજીકમાં કોઈને બોલાવો. હું {child} ને જણાવી દઈશ.",
    ),
    "kn-IN": Talk(
        "ನಮಸ್ಕಾರ {name}, ನಾನು {child} ಪರವಾಗಿ ಕರೆ ಮಾಡುವ AI ಸಹಾಯಕಿ.",
        "ನಿಮ್ಮ ಸಂಬಂಧಿ", "ಹಾಗಾದರೆ, ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ನಾನು ಮನುಷ್ಯಳಲ್ಲ, AI ಸಹಾಯಕಿ. {child} ಪರವಾಗಿ ಔಷಧಿಯ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೇನೆ.",
        "ಅದು ನನ್ನ ಬಳಿ ಬರೆದಿಲ್ಲ. {child} ನಿಮಗೆ ತಿಳಿಸುತ್ತಾರೆ.",
        "{name} ಅಂದರೆ {medicine}.",
        "ಸರಿ, {child} ಇದನ್ನು ತಿಳಿದುಕೊಳ್ಳುತ್ತಾರೆ.", "ನಿಮ್ಮೊಂದಿಗೆ ಮಾತನಾಡಿ ಸಂತೋಷವಾಯಿತು.",
        "{child} ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
        "ಊಟದ ಮೊದಲು", "ಊಟದ ನಂತರ", "ಊಟದ ಜೊತೆ", "ಖಾಲಿ ಹೊಟ್ಟೆಯಲ್ಲಿ", "{time} ಗಂಟೆಗೆ",
        "ಕೂಡಲೇ 112ಗೆ ಕರೆ ಮಾಡಿ ಅಥವಾ ಹತ್ತಿರದಲ್ಲಿರುವವರನ್ನು ಕರೆಯಿರಿ. {child} ಇದನ್ನು ತಿಳಿದುಕೊಳ್ಳುತ್ತಾರೆ.",
    ),
    "ml-IN": Talk(
        "നമസ്കാരം {name}, ഞാൻ {child} പറഞ്ഞിട്ട് വിളിക്കുന്ന AI സഹായിയാണ്.",
        "നിങ്ങളുടെ ബന്ധു", "അപ്പോൾ, കഴിച്ചോ?",
        "ഞാൻ മനുഷ്യനല്ല, AI സഹായിയാണ്. {child} പറഞ്ഞിട്ടാണ് മരുന്നിനെക്കുറിച്ച് ചോദിക്കുന്നത്.",
        "അത് എന്റെ പക്കൽ എഴുതിയിട്ടില്ല. {child} നിങ്ങളോട് പറയും.",
        "{name} {medicine} ആണ്.",
        "ശരി, {child} ഇത് അറിയും.", "നിങ്ങളോട് സംസാരിച്ചതിൽ സന്തോഷം.",
        "{child} നിങ്ങളെ വിളിക്കും.",
        "ഭക്ഷണത്തിന് മുമ്പ്", "ഭക്ഷണത്തിന് ശേഷം", "ഭക്ഷണത്തോടൊപ്പം", "വെറും വയറ്റിൽ", "{time} മണിക്ക്",
        "ഉടൻ 112-ൽ വിളിക്കൂ, അല്ലെങ്കിൽ അടുത്തുള്ള ആരെയെങ്കിലും വിളിക്കൂ. {child} ഇത് അറിയും.",
    ),
    "pa-IN": Talk(
        "ਸਤ ਸ੍ਰੀ ਅਕਾਲ {name}, ਮੈਂ {child} ਦੀ AI ਸਹਾਇਕ ਹਾਂ।",
        "ਤੁਹਾਡੇ ਰਿਸ਼ਤੇਦਾਰ", "ਤਾਂ, ਕੀ ਤੁਸੀਂ ਲੈ ਲਈ?",
        "ਮੈਂ ਇਨਸਾਨ ਨਹੀਂ, AI ਸਹਾਇਕ ਹਾਂ। {child} ਵੱਲੋਂ ਦਵਾਈ ਪੁੱਛਣ ਲਈ ਫ਼ੋਨ ਕੀਤਾ ਹੈ।",
        "ਇਹ ਮੇਰੇ ਕੋਲ ਲਿਖਿਆ ਨਹੀਂ ਹੈ। ਮੈਂ {child} ਨੂੰ ਦੱਸਣ ਲਈ ਕਹਾਂਗੀ।",
        "{name} {medicine} ਹੈ।",
        "ਠੀਕ ਹੈ, ਮੈਂ {child} ਨੂੰ ਦੱਸ ਦਿਆਂਗੀ।", "ਤੁਹਾਡੇ ਨਾਲ ਗੱਲ ਕਰਕੇ ਚੰਗਾ ਲੱਗਿਆ।",
        "ਮੈਂ {child} ਨੂੰ ਤੁਹਾਨੂੰ ਫ਼ੋਨ ਕਰਨ ਲਈ ਕਹਾਂਗੀ।",
        "ਖਾਣੇ ਤੋਂ ਪਹਿਲਾਂ", "ਖਾਣੇ ਤੋਂ ਬਾਅਦ", "ਖਾਣੇ ਨਾਲ", "ਖਾਲੀ ਪੇਟ", "{time} ਵਜੇ",
        "ਹੁਣੇ 112 'ਤੇ ਫ਼ੋਨ ਕਰੋ ਜਾਂ ਨੇੜੇ ਕਿਸੇ ਨੂੰ ਬੁਲਾਓ। ਮੈਂ {child} ਨੂੰ ਦੱਸ ਦਿਆਂਗੀ।",
    ),
    "od-IN": Talk(
        "ନମସ୍କାର {name}, ମୁଁ {child}ଙ୍କ ତରଫରୁ ଫୋନ୍ କରୁଥିବା AI ସହାୟକ।",
        "ଆପଣଙ୍କ ସମ୍ପର୍କୀୟ", "ତାହେଲେ, ଖାଇଛନ୍ତି କି?",
        "ମୁଁ ମଣିଷ ନୁହେଁ, AI ସହାୟକ। {child}ଙ୍କ ତରଫରୁ ଔଷଧ ବିଷୟରେ ପଚାରୁଛି।",
        "ତାହା ମୋ ପାଖରେ ଲେଖା ନାହିଁ। {child} ଆପଣଙ୍କୁ ଜଣାଇବେ।",
        "{name} ହେଉଛି {medicine}।",
        "ଠିକ୍ ଅଛି, {child} ଏହା ଜାଣିପାରିବେ।", "ଆପଣଙ୍କ ସହ କଥା ହୋଇ ଭଲ ଲାଗିଲା।",
        "{child} ଆପଣଙ୍କୁ ଫୋନ୍ କରିବେ।",
        "ଖାଇବା ପୂର୍ବରୁ", "ଖାଇବା ପରେ", "ଖାଇବା ସହିତ", "ଖାଲି ପେଟରେ", "{time}ଟାରେ",
        "ଏବେ ହିଁ 112କୁ ଫୋନ୍ କରନ୍ତୁ କିମ୍ବା ପାଖରେ କାହାକୁ ଡାକନ୍ତୁ। {child} ଏହା ଜାଣିପାରିବେ।",
    ),
    "en-IN": Talk(
        "Hello {name}, I am {child}'s AI assistant.",
        "your family", "So, have you taken it?",
        "I am an AI assistant, not a person. I am calling for {child} about your medicines.",
        "I do not have that written here. I will ask {child} to tell you.",
        "{name} is your {medicine}.",
        "All right, I will tell {child}.", "It is nice talking to you.",
        "{child} will call you.",
        "before food", "after food", "with food", "on an empty stomach", "at {time}",
        "Please call 112 now, or call someone near you. I will tell {child}.",
    ),
}

# The child's note, said after the goodbye: (with the child's name, without it).
NOTE_LINES = {
    "hi-IN": ("{child} का संदेश है: {note}", "आपके रिश्तेदार का संदेश है: {note}"),
    "bn-IN": ("{child} বলেছে: {note}", "আপনার আত্মীয় বলেছে: {note}"),
    "ta-IN": ("{child} சொல்லச் சொன்னது: {note}", "உங்கள் உறவினர் சொல்லச் சொன்னது: {note}"),
    "te-IN": ("{child} మీకు చెప్పమన్నది: {note}", "మీ బంధువు మీకు చెప్పమన్నది: {note}"),
    "mr-IN": ("{child} यांचा निरोप आहे: {note}", "तुमच्या नातेवाईकांचा निरोप आहे: {note}"),
    "gu-IN": ("{child} નો સંદેશ છે: {note}", "તમારા સંબંધીનો સંદેશ છે: {note}"),
    "kn-IN": ("{child} ಅವರ ಸಂದೇಶ: {note}", "ನಿಮ್ಮ ಸಂಬಂಧಿಯ ಸಂದೇಶ: {note}"),
    "ml-IN": ("{child} അറിയിക്കാൻ പറഞ്ഞത്: {note}", "നിങ്ങളുടെ ബന്ധു അറിയിക്കാൻ പറഞ്ഞത്: {note}"),
    "pa-IN": ("{child} ਦਾ ਸੁਨੇਹਾ ਹੈ: {note}", "ਤੁਹਾਡੇ ਰਿਸ਼ਤੇਦਾਰ ਦਾ ਸੁਨੇਹਾ ਹੈ: {note}"),
    "od-IN": ("{child}ଙ୍କ ବାର୍ତ୍ତା: {note}", "ଆପଣଙ୍କ ସମ୍ପର୍କୀୟଙ୍କ ବାର୍ତ୍ତା: {note}"),
    "en-IN": ("{child} says: {note}", "Your family says: {note}"),
}

# Meal instructions in the family's notes (English), by the Talk field that says them.
# ponytail: English notes only; anything else is "not written here".
MEALS = {
    "before_food": r"\bbefore (?:food|meals?|breakfast|lunch|dinner)\b",
    "after_food": r"\bafter (?:food|meals?|breakfast|lunch|dinner)\b",
    "with_food": r"\bwith (?:food|meals?|breakfast|lunch|dinner)\b",
    "empty_stomach": r"\bempty stomach\b",
}
DANDA_LANGUAGES = ("hi-IN", "bn-IN", "pa-IN", "od-IN")

# --- clock times said aloud --------------------------------------------------

# 1 to 59: Hindi and Bengali number words are all irregular.
NUMBERS = {
    "bn-IN": """এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো তেরো চোদ্দো পনেরো ষোলো সতেরো আঠারো
        উনিশ কুড়ি একুশ বাইশ তেইশ চব্বিশ পঁচিশ ছাব্বিশ সাতাশ আঠাশ ঊনত্রিশ ত্রিশ একত্রিশ বত্রিশ
        তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ ঊনচল্লিশ চল্লিশ একচল্লিশ বিয়াল্লিশ
        তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ ঊনপঞ্চাশ পঞ্চাশ একান্ন বাহান্ন
        তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন আটান্ন ঊনষাট""".split(),
    "hi-IN": """एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह
        उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस
        तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस
        पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन
        सत्तावन अट्ठावन उनसठ""".split(),
}
ONES = """one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
sixteen seventeen eighteen nineteen""".split()
NUMBERS["en-IN"] = ONES + [
    f"{tens} {one}".strip() for tens in ("twenty", "thirty", "forty", "fifty") for one in ("", *ONES[:9])
]
BENGALI_HOURS = "একটা দুটো তিনটে চারটে পাঁচটা ছটা সাতটা আটটা নটা দশটা এগারোটা বারোটা".split()
DAY_PARTS = {  # (first hour, name); hours before the first one belong to the last one
    "bn-IN": ((4, "সকাল"), (12, "দুপুর"), (16, "বিকেল"), (18, "সন্ধে"), (20, "রাত")),
    "hi-IN": ((4, "सुबह"), (12, "दोपहर"), (16, "शाम"), (20, "रात")),
    "en-IN": ((4, "in the morning"), (12, "in the afternoon"), (17, "in the evening"), (20, "at night")),
}


def _spoken_time(lang: str, at: str) -> str:
    """"20:30" -> "রাত সাড়ে আটটা"; the "at HH:MM" line for languages without time words."""
    if lang not in DAY_PARTS:
        return _talk(lang).clock.format(time=at)
    hour, minute = map(int, at.split(":"))
    part = next((name for start, name in reversed(DAY_PARTS[lang]) if hour >= start), DAY_PARTS[lang][-1][1])
    twelve, following = hour % 12 or 12, (hour + 1) % 12 or 12
    number = NUMBERS[lang]
    if lang == "en-IN":
        minutes = "" if not minute else f"oh {number[minute - 1]}" if minute < 10 else number[minute - 1]
        return " ".join(filter(None, (number[twelve - 1], minutes, part)))
    if lang == "bn-IN":
        hours, tail = BENGALI_HOURS, "" if not minute else f" বেজে {number[minute - 1]} মিনিট"
        quarter, half, three_quarters, halves = "সোয়া", "সাড়ে", "পৌনে", {1: "দেড়টা", 2: "আড়াইটে"}
    else:
        hours, tail = number, " बजे" if not minute else f" बजकर {number[minute - 1]} मिनट"
        quarter, half, three_quarters, halves = "सवा", "साढ़े", "पौने", {1: "डेढ़", 2: "ढाई"}
    bare = "" if lang == "bn-IN" else " बजे"
    if minute == 15:
        return f"{part} {quarter} {hours[twelve - 1]}{bare}"
    if minute == 30:
        return f"{part} {halves.get(twelve, f'{half} {hours[twelve - 1]}')}{bare}"
    if minute == 45:
        return f"{part} {three_quarters} {hours[following - 1]}{bare}"
    return f"{part} {hours[twelve - 1]}{tail}"


SCRIPTS = {  # Unicode block each language is written in
    "hi-IN": (0x0900, 0x097F), "mr-IN": (0x0900, 0x097F), "bn-IN": (0x0980, 0x09FF),
    "pa-IN": (0x0A00, 0x0A7F), "gu-IN": (0x0A80, 0x0AFF), "od-IN": (0x0B00, 0x0B7F),
    "ta-IN": (0x0B80, 0x0BFF), "te-IN": (0x0C00, 0x0C7F), "kn-IN": (0x0C80, 0x0CFF),
    "ml-IN": (0x0D00, 0x0D7F), "en-IN": (0x0041, 0x007A),
}

# Amounts and orders a purpose word must never carry.
# ponytail: Hindi, Bengali and English only; other languages rely on the digit and script checks.
BANNED_WORDS = frozenset(unicodedata.normalize("NFC", """
two three half double twice extra skip stop take mg ml
दो तीन आधा आधी दुगना दुगनी दोगुना दोगुनी डबल मिलीग्राम छोड़ें बंद लें
দুই দুটো দুটি তিন তিনটে অর্ধেক আধখানা ডবল দ্বিগুণ মিলিগ্রাম বাদ বন্ধ খান
""").split())
BANNED_PHRASES = tuple(unicodedata.normalize("NFC", phrase) for phrase in (
    "ले लीजिए", "ले लीजिये", "खा लीजिए", "खा लें",
    "খেয়ে নিন", "খেয়ে নেবেন", "খেয়ে ফেলুন", "খেয়ে নিও",
))


# A turn made only of these says nothing about medicine: speech-to-text also writes them for silence.
# ponytail: Hindi, Bengali and English only, like BANNED_WORDS.
def _words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFC", text).casefold()
    return [word for word in re.split(r"[\s,.;:!?।॥…\"'“”()-]+", plain) if word]


YES_WORDS = frozenset(_words("हाँ हां हा जी হ্যাঁ হ্যা হাঁ জি yes yeah ya"))
FILLER_WORDS = YES_WORDS | frozenset(_words(
    "अच्छा आच्छा ठीक है ओ अ ह हूँ हूं हम्म हम उम "
    "আচ্ছা ঠিক আছে ও ওহ অ এ হুম হুঁ হু হম উম "
    "ok okay hmm hm mm um uh oh ah"
))

# Telling us to put the phone down: the call ends and no call back is offered.
# ponytail: a few Hindi, Bengali and English commands; other wordings and languages still get the offer.
HANG_UP = tuple(" ".join(_words(phrase)) for phrase in (
    "ফোন রাখো", "ফোন রাখুন", "ফোন রাখ", "ফোনটা রাখো", "ফোনটা রাখুন",
    "फ़ोन रखो", "फ़ोन रखिए", "फ़ोन रख दो", "फ़ोन रख", "hang up",
))


def _told_to_hang_up(text: str) -> bool:
    said = f" {' '.join(_words(text))} "
    if " don t hang up " in said or " not hang up " in said:
        return False
    return any(f" {phrase} " in said for phrase in HANG_UP)


PURPOSE_PROMPT = """A family helper will say each of these medicine purposes aloud, in everyday spoken {language}, native script, just before the word "{noun}" (as Bengali says "প্রেশারের" before "ওষুধ" for blood pressure). For each purpose give only those words: at most three, without the word "{noun}", no numbers. Reply with one JSON object only, mapping each purpose exactly as given to its words."""

JUDGE_PROMPT = """An AI assistant is on a phone call with {name}, a relative of the user (called "the parent" below, of any age), to ask whether they took their medicine. The parent may ask things back. Medicines due now, numbered:
{medicines}
"heard", "question", "callback_minutes" and "message" are about the parent's LAST words only; earlier lines are history. Reply with one JSON object only, its keys in this order:
{{"last": "<the parent's LAST words in English>", "asks": true/false, "for_child": true/false, "urgent": true/false, "heard": "problem"/"unsure"/"taken"/"not_yet"/"question"/"unclear", "question": "which"/"purpose"/"when"/"food"/"who"/"chat"/"", "items": {{"1": "taken"/"not_taken"/"unknown"}}, "callback_minutes": number/null, "message": "...", "tell": "..."}}

"asks": true only if "last" itself asks a question.
"for_child": true only if "last" itself asks the assistant to tell their son, daughter or whichever relative set up these calls something, or to have them call. That is about that relative, never a call back from this assistant, and says nothing about the medicine.

"urgent": true only if "last" says that the person speaking needs emergency help now, or because of something that happened just now: chest pain, trouble breathing, fainting, a fall, signs of a stroke, heavy bleeding, an overdose, wanting to harm themselves, or asking for emergency help. false for an ordinary dizzy spell, ache or tiredness, something long ago and over, or someone else's emergency.

"heard": pick the FIRST that fits the parent's words:
- "problem": tablets finished, lost or missing; feeling unwell (dizzy, pain, weak); side effect; confused about the dose; or ANY question that needs medical judgement, even if they also say something else: how much or how many to take, whether to take it at all, take two, skip it, take it later or now after missing it, take it with another medicine or drink, whether it is good, safe or needed, or what "the doctor said" about changing it (e.g. "ডাক্তার বলেছিল দুটো খেতে, খাব?", "आज 2 गोली खा लूँ?", "সকালেরটা ভুলে গেছি, এখন খাব?").
- "problem" also: the parent proposes doing something with the medicine and wants a yes (e.g. "is it fine if I have it with tea?", "দুটো একসঙ্গে খেয়ে নিলে হবে তো?", "कल से बंद कर दूँ, ठीक है न?"). Asking what the instruction IS ("before or after food?", "what time?") is a question; asking whether THEIR idea is all right is "problem".
- "unsure": they do not remember, or are not sure, whether they took it (e.g. "মনে পড়ছে না", "याद नहीं").
- "taken": they took it, or took some of the medicines, even if they also ask something.
- "not_yet": they have not taken it, or will take it later, even if they also ask something. Saying when they will take it is "not_yet", never a question (e.g. "নাস্তার পরে নেব", "चाय पीकर लूँगा", "I'll have it after lunch"). Only words about taking the medicine or about this assistant calling back count: "tell my daughter to call me tonight" is "question".
- "question": they say nothing about whether they took it, but ask something, ask for something to be passed on, or make small talk.
- "unclear": hello, cannot hear, silence, noise, anything else.

"question": what "last" itself asks for besides that, else "" (a question asked on an earlier line is already answered; never repeat it):
- "which": which medicine is meant, or what it is called (e.g. "কোন ওষুধ?", "कौन सी दवा?").
- "purpose": what it is for.
- "when": at what time it is to be taken, when the next one is, or how many times a day (e.g. "রাতেরটা কখন?", "दिन में कितनी बार?"). Asking how many tablets is "problem".
- "food": they ask whether it is taken before or after food. "I will take it after food" asks nothing: "".
- "who": who is calling, why, or whether this is a person or a machine.
- "chat": a greeting that asks how you are, thanks, or a blessing. A bare hello is "unclear".

"items": one entry for EVERY numbered medicine, from all the parent has said in the call (later words win): "taken", "not_taken", or "unknown" if they have not said. A plain "yes, I took it" covers every medicine. "Only the blood pressure one" means the others are "not_taken".

"callback_minutes": minutes until they want the next call, if they named a time; 0 if they refused a call back; otherwise null.

"message": only for "problem", else "". One short line in simple English for that relative, starting with "{name}", reporting only what the parent actually said, including any question they asked. Do not name a medicine the parent did not mention. Invent nothing. Never write he, she, his or her.
Examples: "{name} says the tablets have run out." / "{name} feels dizzy and asked about taking a double dose."

"tell": everything the parent has asked, anywhere in the call, to have passed on to that relative, as one short line, always translated into English, in the parent's own voice (e.g. "please call me tonight"), else "". Questions about the medicine do not belong here. Invent nothing.
"""

OFFER_PENDING = (
    "\nThe assistant just asked whether to call back. A reply such as yes, ok, no need, later or "
    'after an hour answers that: heard is "not_yet" unless they report something else or only ask something.'
)


def _phrases(lang: str) -> Phrases:
    return PHRASES.get(lang, PHRASES["en-IN"])


def _talk(lang: str) -> Talk:
    return TALK.get(lang, TALK["en-IN"])


def _text(value: object) -> str:
    """Model value -> one clean NFC line ("" if it is not text)."""
    if not isinstance(value, str):
        return ""
    return unicodedata.normalize("NFC", " ".join(value.split())).strip('"“” ')


def _join(parts: list[str], joiner: str) -> str:
    """["a", "b", "c"] -> "a, b and c"."""
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} {joiner} {parts[-1]}"


def _json_object(raw: str) -> dict:
    """The JSON object in a model reply; ValueError if there is none."""
    data = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
    if not isinstance(data, dict):
        raise ValueError(f"not an object: {data!r}")
    return data


def _purpose(item: Item) -> str:
    return (item.get("purpose") or "").strip().casefold()


def _is_purpose_word(word: str, lang: str) -> bool:
    """Whether model-written words are safe to say: short, right script, no amounts or orders."""
    if not word or len(word) > MAX_PURPOSE_CHARS or len(word.split()) > MAX_PURPOSE_WORDS:
        return False
    rest = re.sub(r"\b(ai|bp)\b", " ", word.casefold())
    low, high = SCRIPTS[lang]
    if any(char.isdigit() or char in "?!.।" or (char.isalpha() and not low <= ord(char) <= high)
           for char in rest):
        return False
    return not BANNED_WORDS.intersection(_words(rest)) and not any(bad in rest for bad in BANNED_PHRASES)


def _ask_purpose_words(lang: str, purposes: list[str]) -> dict[str, str]:
    """The model's everyday words for purposes PURPOSE_WORDS lacks; only the usable ones."""
    noun = _phrases(lang).noun
    system = PURPOSE_PROMPT.format(language=config.LANGUAGES[lang], noun=noun)
    try:
        data = _json_object(sarvam.chat(
            [{"role": "system", "content": system},
             {"role": "user", "content": json.dumps(purposes, ensure_ascii=False)}],
            json_mode=True,
            max_tokens=PURPOSE_MAX_TOKENS,
        ))
    except (sarvam.SarvamError, ValueError) as exc:
        log.warning("no purpose words: %.300s", exc)
        return {}
    words = {purpose: _text(data.get(purpose)).removesuffix(noun).strip() for purpose in purposes}
    usable = {purpose: word for purpose, word in words.items() if _is_purpose_word(word, lang)}
    if len(usable) < len(words):
        log.warning("unusable purpose words: %.200s", words)
    return usable


def _purpose_words(lang: str, items: list[Item]) -> dict[str, str]:
    """{purpose: how to say it in this language}; a purpose with no safe wording is left out."""
    purposes = list(dict.fromkeys(filter(None, map(_purpose, items))))
    if lang == "en-IN" or lang not in PHRASES:
        return {purpose: purpose for purpose in purposes}
    known = PURPOSE_WORDS.get(lang, {})
    words = {purpose: known[purpose] for purpose in purposes if purpose in known}
    missing = [purpose for purpose in purposes if purpose not in words]
    asked = _ask_purpose_words(lang, missing) if missing else {}
    # The noun is added after the word, so a model word that already has it would say it twice.
    noun = PHRASES[lang].noun
    return words | {purpose: word for purpose, word in asked.items() if noun not in word}


def _medicine_phrase(lang: str, items: list[Item]) -> str:
    """"blood pressure and fever medicine"; a medicine we cannot describe goes by its name."""
    phrases = _phrases(lang)
    words = _purpose_words(lang, items)
    described = list(dict.fromkeys(words[_purpose(i)] for i in items if _purpose(i) in words))
    parts = [f"{_join(described, phrases.joiner)} {phrases.noun}"] if described else []
    parts += [item["name"] for item in items if _purpose(item) not in words]
    return _join(parts, phrases.joiner)


def opening(parent_name: str, lang: str, items: list[Item], child_name: str = "") -> str:
    """First thing the agent says: the AI disclosure, then the question, both kept short."""
    phrases = _phrases(lang)
    if len(items) > MAX_LISTED_IN_OPENING:
        question = phrases.question_all
    else:
        question = phrases.question.format(medicines=_medicine_phrase(lang, items))
    disclosure = _talk(lang).disclosure if child_name else phrases.disclosure
    return f"{disclosure.format(name=parent_name, child=child_name)} {question}"


def note_line(lang: str, child_name: str, note: str) -> str:
    """The child's note as the last thing said on a call. `child_name` is "" when unknown."""
    named, unnamed = NOTE_LINES.get(lang, NOTE_LINES["en-IN"])
    return (named if child_name else unnamed).format(child=child_name, note=note)


def _which(lang: str, items: list[Item]) -> str:
    """What each medicine is for and its printed name."""
    words = _purpose_words(lang, items)
    named = [
        f"{words[_purpose(item)]} {_phrases(lang).noun} {item['name']}" if _purpose(item) in words
        else item["name"]
        for item in items
    ]
    return ", ".join(named) + ("।" if lang in DANDA_LANGUAGES else ".")


def _facts(lang: str, items: list[Item], fact_of) -> tuple[list[str], bool]:
    """One sentence per distinct fact ("<medicines>: <fact>"), and whether any item lacks it."""
    grouped: dict[str, list[Item]] = {}
    for item in items:
        grouped.setdefault(fact_of(item), []).append(item)
    missing = bool(grouped.pop("", None))
    end = "।" if lang in DANDA_LANGUAGES else "."
    return [f"{_medicine_phrase(lang, group)}: {fact}{end}" for fact, group in grouped.items()], missing


def _times(lang: str, item: Item, now: str) -> str:
    """When this medicine is taken, the next time first if we know the time now."""
    times = sorted(at for at in item.get("times") or [] if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at))
    times.sort(key=lambda at: at <= now if now else False)
    return _join([_spoken_time(lang, at) for at in times], _phrases(lang).joiner)


def _meal(lang: str, item: Item) -> str:
    """The meal instruction in the family's notes; "" if there is none or they name two."""
    notes = (item.get("notes") or "").casefold()
    found = [field for field, pattern in MEALS.items() if re.search(pattern, notes)]
    return getattr(_talk(lang), found[0]) if len(found) == 1 else ""


def _answer(question: str, lang: str, items: list[Item], child: str, now: str) -> str:
    """The agent's answer, built only from fixed lines and what the family entered."""
    talk = _talk(lang)
    if question == "which":
        return _which(lang, items)
    if question in ("who", "tell_ack", "child_calls"):
        return getattr(talk, question).format(child=child)
    if question == "chat":
        return talk.chat
    if question == "purpose":
        words = _purpose_words(lang, items)
        parts = [
            talk.purpose.format(name=item["name"], medicine=f"{words[_purpose(item)]} {_phrases(lang).noun}")
            for item in items if _purpose(item) in words
        ]
        missing = len(parts) < len(items)
    elif question == "when":
        parts, missing = _facts(lang, items, lambda item: _times(lang, item, now))
    elif question == "food":
        parts, missing = _facts(lang, items, lambda item: _meal(lang, item))
    else:
        return ""
    return " ".join(parts + ([talk.unknown.format(child=child)] if missing else []))


def _judge(lang: str, items: list[Item], transcript: list[dict], name: str, offered: bool) -> dict:
    """The model's reading of the parent's last words, or {} if it failed or made no sense."""
    medicines = "\n".join(
        f"{number}. {item['name']} {item.get('dose', '')} (for {item.get('purpose') or 'unknown'})"
        for number, item in enumerate(items, 1)
    )
    system = JUDGE_PROMPT.format(name=name, medicines=medicines)
    call = "\n".join(
        f"{'Assistant' if turn['role'] == 'agent' else name}: {turn['text'] or '(silence)'}"
        for turn in transcript
    )
    try:
        data = _json_object(sarvam.chat(
            [
                {"role": "system", "content": system + (OFFER_PENDING if offered else "")},
                {
                    "role": "user",
                    "content": f"The call so far:\n{call}\n\n"
                    f"The parent's last words: {transcript[-1]['text'] or '(silence)'}\nYour JSON:",
                },
            ],
            json_mode=True,
            max_tokens=JUDGE_MAX_TOKENS,
        ))
    except (sarvam.SarvamError, ValueError) as exc:
        log.warning("no usable judgement: %.300s", exc)
        return {}
    if data.get("heard") in QUESTIONS:  # the kind of question, given as what was heard
        data |= {"heard": "question", "question": data["heard"]}
    if data.get("heard") not in HEARD and data.get("urgent") is not True:  # an alarm is never dropped
        log.warning("unusable model reply, keys=%.300s", list(data))  # values are about the parent
        return {}
    return data


def _callback_minutes(value: object) -> int | None:
    """None if the parent refused (0); the default for anything that is not a sensible number."""
    if type(value) is int:  # bool is an int subclass and means nothing here
        if value == 0:
            return None
        if 0 < value <= config.MAX_CALLBACK_MINUTES:
            return value
    return config.DEFAULT_CALLBACK_MINUTES


def _will_call(lang: str, minutes: int) -> str:
    """The promise that we will ring again, with the time when we have words for it."""
    times = WHEN.get(lang, WHEN["en-IN"])
    return random.choice(_phrases(lang).will_call).format(when=times.get(minutes, times[None]))


def _their_medicines(items: list[Item]) -> str:
    """"their blood pressure and fever medicines", for the child's message."""
    purposes = [item["purpose"].strip() for item in items if item.get("purpose")]
    parts = []
    if purposes:
        noun = "medicines" if len(purposes) > 1 else "medicine"
        parts.append(f"their {_join(list(dict.fromkeys(purposes)), 'and')} {noun}")
    parts += [item["name"] for item in items if not item.get("purpose")]
    return _join(parts, "and")


def _english_line(value: object, items: list[Item], transcript: list[dict]) -> str:
    """A model-written line for the child, or "" if it is too long or names unmentioned medicines."""
    line = _text(value)
    said = " ".join(turn["text"] for turn in transcript if turn["role"] == "parent").casefold()
    invented = len(items) > 1 and any(
        item["name"].casefold() in line.casefold() and item["name"].casefold() not in said
        for item in items
    )
    return "" if invented or len(line) > MAX_MESSAGE_CHARS else line


def _problem_message(
    value: object, items: list[Item], transcript: list[dict], parent_name: str
) -> str:
    """The model's summary if it may be trusted, else a plain fallback."""
    line = _english_line(value, items, transcript)
    return line or f"{parent_name} reported a problem. Please call."


def _english(value: object) -> str:
    """The text if it is English, else "": the model sometimes answers in the parent's language."""
    line = _text(value)
    return line if all(char.isascii() for char in line if char.isalpha()) else ""


def _relay(value: object, items: list[Item], transcript: list[dict], parent_name: str) -> str:
    """What the parent asked us to pass on, as the last part of the child's message."""
    line = _english_line(value, items, transcript).rstrip(" .!")
    if line.startswith(f"{parent_name} "):  # the model wrote it about the parent already
        return f"{parent_name} also {line.removeprefix(f'{parent_name} ')}."
    if line:
        return f"{parent_name} also asked: {line}."
    return f"{parent_name} also asked me to pass something on. Please call."


def urgent_message(parent_name: str) -> str:
    """The first words of the child's message when someone must act now."""
    return f"{URGENT_PREFIX}{parent_name} may need help now. Please call them or someone near them."


def _keep_talking(say: str) -> dict:
    return {"say": say, "done": False, "outcome": None, "callback_minutes": None, "message": None}


def _end(say: str, outcome: str, message: str, callback_minutes: int | None = None) -> dict:
    return {
        "say": say,
        "done": True,
        "outcome": outcome,
        "callback_minutes": callback_minutes,
        "message": message,
    }


def _verdict(heard: str, items: list[Item], data: dict, offered: bool) -> tuple[str, list, list]:
    """(what to do, medicines taken, medicines not taken). With several medicines the code, not the
    model's one-word reading, decides from the per-medicine answers."""
    answers = data.get("items")
    answers = answers if isinstance(answers, dict) else {}
    status = [answers.get(str(number)) for number in range(1, len(items) + 1)]
    taken = [item for item, state in zip(items, status) if state == "taken"]
    missed = [item for item, state in zip(items, status) if state == "not_taken"]
    # After the call-back offer a "yes" is about the call back, not the medicine.
    if len(items) < 2 or heard not in ("taken", "not_yet") or (offered and heard == "not_yet"):
        return heard, taken, missed
    if taken and missed:
        return "partial", taken, missed
    if len(taken) == len(items):
        return "taken", taken, missed
    if len(missed) == len(items) or (heard == "not_yet" and not taken):
        return "not_yet", taken, missed
    return "unclear", taken, missed


def _answered(lang: str, said: list[str], ack: str) -> int:
    """How many questions the agent has answered so far (only passing on a message is not one)."""
    endings = (_talk(lang).reask, _phrases(lang).offer)
    not_answers = {form for end in endings for form in (end, f"{ack} {end}")}
    return sum(line.endswith(endings) and line not in not_answers for line in said)


def _asked(heard: str, data: dict) -> tuple[str, bool]:
    """(the question we may answer, else ""; whether they asked us to pass something on).

    Nothing is answered or acknowledged on a problem: that only ever gets the fixed closing line.
    """
    question = data.get("question")
    if heard == "problem":
        return "", False
    passing_on = data.get("for_child") is True or question == "tell"
    if question not in QUESTIONS or question == "tell" or (question == "chat" and passing_on):
        question = ""
    return question, passing_on


def _told_earlier(lang: str, items: list[Item], transcript: list[dict], name: str, ack: str) -> str:
    """What an earlier line asked us to pass on, read again with that line as the last words.

    The model reports it reliably then, but often drops it on later turns.
    """
    for end in range(len(transcript) - 1, 0, -1):
        if transcript[end]["role"] == "agent" and transcript[end]["text"].startswith(ack):
            return _judge(lang, items, transcript[:end], name, False).get("tell", "")
    return ""


def reply(
    lang: str,
    items: list[Item],
    transcript: list[dict],
    parent_name: str = "Your parent",
    callback_allowed: bool = True,
    child_name: str = "",
    now: str = "",
) -> dict:
    """Next agent turn, given the transcript ending with the parent's latest words.

    `child_name` is "" when unknown; `now` is the local "HH:MM", or "".
    Returns {"say", "done", "outcome", "callback_minutes", "message", "model_ok"}. "model_ok" is
    False when the chat model failed or returned unusable output and a fixed fallback was used,
    so a failed judgement can be told apart from a parent who was really unclear.
    """
    phrases, talk = _phrases(lang), _talk(lang)
    child = child_name or talk.child
    said = [turn["text"] for turn in transcript if turn["role"] == "agent"]
    last = len(said) + 1 >= config.MAX_AGENT_TURNS
    # every line but a call-back offer has asked whether they took it
    spent = sum(not line.endswith(phrases.offer) for line in said) >= config.MAX_MEDICINE_ASKS
    offered = callback_allowed and bool(said) and said[-1].endswith(phrases.offer)
    words = _words(transcript[-1]["text"])
    model_ok, data, heard = True, {}, "unclear"

    if not words:
        if not offered and not last and not spent:
            return _keep_talking(phrases.unheard) | {"model_ok": True}
    # A bare "yes" or "okay" is never taken as proof (silence is transcribed that way): ask once,
    # then believe a second plain yes. Answers to the call-back offer are not about the medicine.
    elif not offered and FILLER_WORDS.issuperset(words):
        if phrases.confirm not in said:
            if not last and not spent:
                return _keep_talking(phrases.confirm) | {"model_ok": True}
        elif YES_WORDS.intersection(words):
            heard, data = "taken", {"items": {str(n): "taken" for n in range(1, len(items) + 1)}}
    else:
        data = _judge(lang, items, transcript, parent_name, offered)
        model_ok = bool(data)
        heard = data.get("heard", "unclear")

    # once something urgent was said, nothing more is asked, even if the goodbye was talked over
    if data.get("urgent") is True or any(line.endswith(talk.urgent.format(child=child)) for line in said):
        message = urgent_message(parent_name)
        detail = _english_line(data.get("message"), items, transcript)
        result = _end(talk.urgent.format(child=child), "problem", f"{message} {detail}".strip())
        return result | {"urgent": True, "model_ok": model_ok}

    question, passing_on = _asked(heard, data)
    ack, child_calls = (_answer(q, lang, items, child, now) for q in ("tell_ack", "child_calls"))
    # The model may report an earlier request again on a later line: acknowledge it only once.
    if heard != "question" and any(line.startswith(ack) for line in said):
        passing_on = False
    capped = child_calls + " " + talk.reask in said  # they were already told the child will call
    answer = _answer(question, lang, items, child, now)
    # The model may carry an earlier line's question over. "asks" alone misses real questions, so an
    # answer is only withheld when it was also spoken before.
    if answer and data.get("asks") is False and any(answer in line for line in said):
        answer = ""
    if answer and _answered(lang, said, ack) >= config.MAX_QUESTIONS:
        answer = child_calls
    answer = " ".join(filter(None, (ack if passing_on else "", answer)))

    result = _act(heard, data, lang, items, transcript, parent_name, callback_allowed, offered,
                  last, capped or spent, answer, child)
    if result["done"]:
        lines = [*said, result["say"]]
        notes = [result["message"]]
        if heard != "problem" and any(line.startswith(ack) for line in lines):
            tell = _english(data.get("tell")) or _english(
                _told_earlier(lang, items, transcript, parent_name, ack)
            )
            notes.append(_relay(tell, items, transcript, parent_name))
        if any(talk.unknown.format(child=child) in line for line in lines):
            notes.append(f"{parent_name} asked something that is not written here. Please tell them.")
        if any(child_calls in line for line in lines):
            notes.append(f"{parent_name} had more questions. Please call.")
        result["message"] = " ".join(notes)
    return result | {"model_ok": model_ok}


def _act(
    heard: str, data: dict, lang: str, items: list[Item], transcript: list[dict],
    parent_name: str, callback_allowed: bool, offered: bool, last: bool, capped: bool, answer: str,
    child: str,
) -> dict:
    """Turn what was heard into the agent's next line and, if the call ends, its result.

    `answer` is what to say first when the parent asked something.
    """
    phrases = _phrases(lang)
    closing, noted = (line.format(child=child) for line in (phrases.closing, phrases.noted))

    def with_answer(line: str) -> str:
        return f"{answer} {line}" if answer else line

    heard, taken, missed = _verdict(heard, items, data, offered)

    if heard == "problem":
        message = _problem_message(data.get("message"), items, transcript, parent_name)
        return _end(closing, "problem", message)

    if heard == "partial":
        message = (f"{parent_name} says they took {_their_medicines(taken)} "
                   f"but not {_their_medicines(missed)}. Please call.")
        return _end(with_answer(closing), "problem", message)

    if heard == "unsure":
        open_items = [item for item in items if item not in taken + missed] or items
        message = (f"{parent_name} could not remember whether they took "
                   f"{_their_medicines(open_items)}. Please call.")
        return _end(with_answer(closing), "problem", message)

    if heard != "taken" and _told_to_hang_up(transcript[-1]["text"]):
        message = (f"{parent_name} did not want to talk. Could not confirm that they took "
                   f"{_their_medicines(items)}. Please call.")
        return _end(noted, "problem", message)

    if heard in ("unclear", "question"):
        if not last and (offered or not capped):
            if answer:
                return _keep_talking(with_answer(phrases.offer if offered else _talk(lang).reask))
            return _keep_talking(phrases.offer if offered else phrases.ask_again)
        message = f"Could not confirm that {parent_name} took {_their_medicines(items)}. Please call."
        return _end(with_answer(closing), "problem", message)

    if heard == "taken":
        message = f"{parent_name} says they have taken {_their_medicines(items)}."
        return _end(with_answer(random.choice(phrases.thanks)), "taken", message)

    if callback_allowed and not offered and not last:
        return _keep_talking(with_answer(phrases.offer))
    message = f"{parent_name} says they have not taken {_their_medicines(items)} yet."
    minutes = _callback_minutes(data.get("callback_minutes")) if offered else None
    say = _will_call(lang, minutes) if minutes else noted
    return _end(with_answer(say), "not_yet", message, minutes)
