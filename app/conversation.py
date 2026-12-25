"""What the agent says on a call.

The model understands the parent; this module decides what happens and what is said.
Every spoken sentence is a fixed template. The only model-written words ever spoken are what a
medicine is for, when PURPOSE_WORDS has no entry, and those are checked first.

NEEDS NATIVE REVIEW: the ta, te, mr, gu, kn, ml, pa and od lines in PHRASES (above all question,
question_all, noun, joiner, unheard and which) have not been read by a native speaker.
"""
import json
import logging
import random
import re
import unicodedata
from typing import NamedTuple

from app import config, sarvam

log = logging.getLogger(__name__)

Item = dict  # {"name": "Amlodipine", "dose": "5 mg", "purpose": "blood pressure"}

HEARD = ("problem", "which", "unsure", "taken", "not_yet", "unclear")
MAX_PURPOSE_CHARS = 30  # a purpose word is a short noun phrase, not a sentence
MAX_PURPOSE_WORDS = 3
MAX_MESSAGE_CHARS = 200
PURPOSE_MAX_TOKENS = 200
JUDGE_MAX_TOKENS = 300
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
    which: str  # "which medicine?", {medicines}
    confirm: str  # after a bare "yes" or "okay", before believing it


PHRASES = {
    "hi-IN": Phrases(
        "{name}, मैं आपके बच्चे की AI सहायक हूँ।",
        "क्या आपने {medicines} ले ली?",
        "क्या आपने अपनी दवाएँ ले लीं?",
        "दवा",
        "और",
        "माफ़ कीजिए, मैं समझ नहीं पाई। क्या आपने दवा ले ली है?",
        "आपकी आवाज़ नहीं आ रही। क्या आपने दवा ले ली है?",
        "कोई बात नहीं। क्या मैं थोड़ी देर बाद फिर से फ़ोन करूँ?",
        "ठीक है। दवा के बारे में मैं सलाह नहीं दे सकती, पर आपके बच्चे को बता दूँगी। अपना ध्यान रखिए।",
        ("बहुत अच्छा, धन्यवाद। अपना ध्यान रखिए।", "अच्छी बात है, धन्यवाद। अपना ख़याल रखिए।"),
        ("ठीक है, मैं {when} फिर फ़ोन करूँगी।", "अच्छा, मैं आपको {when} फिर फ़ोन करूँगी।"),
        "ठीक है, मैं आपके बच्चे को बता दूँगी। अपना ध्यान रखिए।",
        "{medicines}। क्या आपने ले ली?",
        "क्या आपने कहा कि आपने दवा ले ली है?",
    ),
    "bn-IN": Phrases(
        "{name}, আমি আপনার সন্তানের AI সহায়ক।",
        "{medicines} খেয়েছেন?",
        "আপনার ওষুধগুলো খেয়েছেন?",
        "ওষুধ",
        "আর",
        "মাফ করবেন, আমি বুঝতে পারিনি। আপনি কি ওষুধ খেয়েছেন?",
        "আপনার কথা শুনতে পাচ্ছি না। আপনি কি ওষুধ খেয়েছেন?",
        "ঠিক আছে। আমি কি একটু পরে আবার ফোন করব?",
        "আচ্ছা। ওষুধ নিয়ে আমি কোনো পরামর্শ দিতে পারি না, তবে আপনার সন্তানকে জানিয়ে দেব। ভালো থাকবেন।",
        ("খুব ভালো, ধন্যবাদ। ভালো থাকবেন।", "বাহ, খুব ভালো। ভালো থাকবেন।"),
        ("আচ্ছা, আমি {when} আবার ফোন করব।", "ঠিক আছে, আমি আপনাকে {when} আবার ফোন করব।"),
        "আচ্ছা, আমি আপনার সন্তানকে জানিয়ে দেব। ভালো থাকবেন।",
        "{medicines}। আপনি কি খেয়েছেন?",
        "আপনি কি বললেন যে ওষুধ খেয়েছেন?",
    ),
    "ta-IN": Phrases(
        "வணக்கம் {name}, நான் ஒரு AI உதவியாளர், உங்கள் பிள்ளையின் சார்பாக அழைக்கிறேன்.",
        "{medicines} சாப்பிட்டீர்களா?",
        "உங்கள் மருந்துகளைச் சாப்பிட்டீர்களா?",
        "மருந்து",
        "மற்றும்",
        "மன்னிக்கவும், எனக்குப் புரியவில்லை. மருந்து சாப்பிட்டீர்களா?",
        "உங்கள் குரல் கேட்கவில்லை. மருந்து சாப்பிட்டீர்களா?",
        "பரவாயில்லை. கொஞ்ச நேரம் கழித்து மீண்டும் அழைக்கட்டுமா?",
        "சரி. மருந்து பற்றி என்னால் ஆலோசனை சொல்ல முடியாது, ஆனால் உங்கள் பிள்ளையிடம் சொல்கிறேன். உடம்பைப் பார்த்துக்கொள்ளுங்கள்.",
        ("மிகவும் நல்லது, நன்றி. உடம்பைப் பார்த்துக்கொள்ளுங்கள்.",),
        ("சரி, கொஞ்ச நேரம் கழித்து மீண்டும் அழைக்கிறேன்.",),
        "சரி, உங்கள் பிள்ளையிடம் சொல்கிறேன். உடம்பைப் பார்த்துக்கொள்ளுங்கள்.",
        "{medicines}. சாப்பிட்டீர்களா?",
        "மருந்து சாப்பிட்டதாகச் சொன்னீர்களா?",
    ),
    "te-IN": Phrases(
        "నమస్కారం {name}, నేను ఒక AI సహాయకురాలిని, మీ బిడ్డ తరఫున ఫోన్ చేస్తున్నాను.",
        "{medicines} వేసుకున్నారా?",
        "మీ మందులు వేసుకున్నారా?",
        "మందు",
        "మరియు",
        "క్షమించండి, నాకు అర్థం కాలేదు. మందు వేసుకున్నారా?",
        "మీ మాట వినిపించడం లేదు. మందు వేసుకున్నారా?",
        "పర్వాలేదు. కాసేపటి తర్వాత మళ్ళీ ఫోన్ చేయనా?",
        "సరే. మందుల గురించి నేను సలహా ఇవ్వలేను, కానీ మీ బిడ్డకు చెబుతాను. ఆరోగ్యం జాగ్రత్త.",
        ("చాలా మంచిది, ధన్యవాదాలు. ఆరోగ్యం జాగ్రత్త.",),
        ("సరే, కాసేపటి తర్వాత మళ్ళీ ఫోన్ చేస్తాను.",),
        "సరే, మీ బిడ్డకు చెబుతాను. ఆరోగ్యం జాగ్రత్త.",
        "{medicines}. వేసుకున్నారా?",
        "మందు వేసుకున్నానని చెప్పారా?",
    ),
    "mr-IN": Phrases(
        "नमस्कार {name}, मी एक AI सहाय्यक आहे आणि तुमच्या मुलांच्या वतीने फोन करत आहे.",
        "तुम्ही {medicines} घेतलं का?",
        "तुम्ही तुमची औषधं घेतलीत का?",
        "औषध",
        "आणि",
        "माफ करा, मला समजलं नाही. तुम्ही औषध घेतलं का?",
        "तुमचा आवाज येत नाही. तुम्ही औषध घेतलं का?",
        "हरकत नाही. थोड्या वेळाने पुन्हा फोन करू का?",
        "ठीक आहे. औषधाबद्दल मी सल्ला देऊ शकत नाही, पण तुमच्या मुलांना कळवते. काळजी घ्या.",
        ("खूप छान, धन्यवाद. काळजी घ्या.",),
        ("ठीक आहे, मी थोड्या वेळाने पुन्हा फोन करेन.",),
        "ठीक आहे, मी तुमच्या मुलांना कळवते. काळजी घ्या.",
        "{medicines}. तुम्ही घेतलं का?",
        "तुम्ही औषध घेतलं असं म्हणालात का?",
    ),
    "gu-IN": Phrases(
        "નમસ્તે {name}, હું એક AI સહાયક છું અને તમારા સંતાન વતી ફોન કરું છું.",
        "તમે {medicines} લીધી?",
        "તમે તમારી દવાઓ લીધી?",
        "દવા",
        "અને",
        "માફ કરશો, મને સમજાયું નહીં. તમે દવા લીધી?",
        "તમારો અવાજ સંભળાતો નથી. તમે દવા લીધી?",
        "કંઈ વાંધો નહીં. થોડી વાર પછી ફરી ફોન કરું?",
        "ભલે. દવા વિશે હું સલાહ આપી શકતી નથી, પણ તમારા સંતાનને જણાવી દઈશ. તમારું ધ્યાન રાખજો.",
        ("બહુ સરસ, આભાર. તમારું ધ્યાન રાખજો.",),
        ("ભલે, હું થોડી વાર પછી ફરી ફોન કરીશ.",),
        "ભલે, હું તમારા સંતાનને જણાવી દઈશ. તમારું ધ્યાન રાખજો.",
        "{medicines}. તમે લીધી?",
        "તમે દવા લીધી એમ કહ્યું?",
    ),
    "kn-IN": Phrases(
        "ನಮಸ್ಕಾರ {name}, ನಾನು ಒಬ್ಬ AI ಸಹಾಯಕಿ, ನಿಮ್ಮ ಮಗುವಿನ ಪರವಾಗಿ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇನೆ.",
        "{medicines} ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ನಿಮ್ಮ ಔಷಧಿಗಳನ್ನು ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ಔಷಧಿ",
        "ಮತ್ತು",
        "ಕ್ಷಮಿಸಿ, ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ. ಔಷಧಿ ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ನಿಮ್ಮ ಮಾತು ಕೇಳಿಸುತ್ತಿಲ್ಲ. ಔಷಧಿ ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ಪರವಾಗಿಲ್ಲ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡಲೇ?",
        "ಸರಿ. ಔಷಧಿಯ ಬಗ್ಗೆ ನಾನು ಸಲಹೆ ನೀಡಲಾರೆ, ಆದರೆ ನಿಮ್ಮ ಮಗುವಿಗೆ ತಿಳಿಸುತ್ತೇನೆ. ಆರೋಗ್ಯ ನೋಡಿಕೊಳ್ಳಿ.",
        ("ತುಂಬಾ ಒಳ್ಳೆಯದು, ಧನ್ಯವಾದಗಳು. ಆರೋಗ್ಯ ನೋಡಿಕೊಳ್ಳಿ.",),
        ("ಸರಿ, ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕರೆ ಮಾಡುತ್ತೇನೆ.",),
        "ಸರಿ, ನಿಮ್ಮ ಮಗುವಿಗೆ ತಿಳಿಸುತ್ತೇನೆ. ಆರೋಗ್ಯ ನೋಡಿಕೊಳ್ಳಿ.",
        "{medicines}. ತೆಗೆದುಕೊಂಡಿರಾ?",
        "ಔಷಧಿ ತೆಗೆದುಕೊಂಡೆ ಎಂದು ಹೇಳಿದಿರಾ?",
    ),
    "ml-IN": Phrases(
        "നമസ്കാരം {name}, ഞാൻ ഒരു AI സഹായിയാണ്, നിങ്ങളുടെ മകന്റെയോ മകളുടെയോ ഭാഗത്തുനിന്ന് വിളിക്കുന്നു.",
        "{medicines} കഴിച്ചോ?",
        "നിങ്ങളുടെ മരുന്നുകൾ കഴിച്ചോ?",
        "മരുന്ന്",
        "ഒപ്പം",
        "ക്ഷമിക്കണം, എനിക്ക് മനസ്സിലായില്ല. മരുന്ന് കഴിച്ചോ?",
        "നിങ്ങൾ പറയുന്നത് കേൾക്കുന്നില്ല. മരുന്ന് കഴിച്ചോ?",
        "സാരമില്ല. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും വിളിക്കട്ടെ?",
        "ശരി. മരുന്നിനെക്കുറിച്ച് എനിക്ക് ഉപദേശം നൽകാനാവില്ല, പക്ഷേ നിങ്ങളുടെ മക്കളെ അറിയിക്കാം. ശ്രദ്ധിക്കണേ.",
        ("വളരെ നല്ലത്, നന്ദി. ശ്രദ്ധിക്കണേ.",),
        ("ശരി, കുറച്ചു കഴിഞ്ഞ് വീണ്ടും വിളിക്കാം.",),
        "ശരി, നിങ്ങളുടെ മക്കളെ അറിയിക്കാം. ശ്രദ്ധിക്കണേ.",
        "{medicines}. കഴിച്ചോ?",
        "മരുന്ന് കഴിച്ചു എന്നാണോ പറഞ്ഞത്?",
    ),
    "pa-IN": Phrases(
        "ਸਤ ਸ੍ਰੀ ਅਕਾਲ {name}, ਮੈਂ ਇੱਕ AI ਸਹਾਇਕ ਹਾਂ ਅਤੇ ਤੁਹਾਡੇ ਬੱਚੇ ਵੱਲੋਂ ਫ਼ੋਨ ਕਰ ਰਹੀ ਹਾਂ।",
        "ਕੀ ਤੁਸੀਂ {medicines} ਲੈ ਲਈ?",
        "ਕੀ ਤੁਸੀਂ ਆਪਣੀਆਂ ਦਵਾਈਆਂ ਲੈ ਲਈਆਂ?",
        "ਦਵਾਈ",
        "ਅਤੇ",
        "ਮਾਫ਼ ਕਰਨਾ, ਮੈਨੂੰ ਸਮਝ ਨਹੀਂ ਆਇਆ। ਕੀ ਤੁਸੀਂ ਦਵਾਈ ਲੈ ਲਈ ਹੈ?",
        "ਤੁਹਾਡੀ ਆਵਾਜ਼ ਨਹੀਂ ਆ ਰਹੀ। ਕੀ ਤੁਸੀਂ ਦਵਾਈ ਲੈ ਲਈ ਹੈ?",
        "ਕੋਈ ਗੱਲ ਨਹੀਂ। ਕੀ ਮੈਂ ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਫ਼ੋਨ ਕਰਾਂ?",
        "ਠੀਕ ਹੈ। ਦਵਾਈ ਬਾਰੇ ਮੈਂ ਸਲਾਹ ਨਹੀਂ ਦੇ ਸਕਦੀ, ਪਰ ਤੁਹਾਡੇ ਬੱਚੇ ਨੂੰ ਦੱਸ ਦਿਆਂਗੀ। ਆਪਣਾ ਖ਼ਿਆਲ ਰੱਖੋ।",
        ("ਬਹੁਤ ਵਧੀਆ, ਧੰਨਵਾਦ। ਆਪਣਾ ਖ਼ਿਆਲ ਰੱਖੋ।",),
        ("ਠੀਕ ਹੈ, ਮੈਂ ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਫ਼ੋਨ ਕਰਾਂਗੀ।",),
        "ਠੀਕ ਹੈ, ਮੈਂ ਤੁਹਾਡੇ ਬੱਚੇ ਨੂੰ ਦੱਸ ਦਿਆਂਗੀ। ਆਪਣਾ ਖ਼ਿਆਲ ਰੱਖੋ।",
        "{medicines}। ਕੀ ਤੁਸੀਂ ਲੈ ਲਈ ਹੈ?",
        "ਕੀ ਤੁਸੀਂ ਕਿਹਾ ਕਿ ਤੁਸੀਂ ਦਵਾਈ ਲੈ ਲਈ ਹੈ?",
    ),
    "od-IN": Phrases(
        "ନମସ୍କାର {name}, ମୁଁ ଜଣେ AI ସହାୟକ, ଆପଣଙ୍କ ପିଲାଙ୍କ ତରଫରୁ ଫୋନ୍ କରୁଛି।",
        "ଆପଣ {medicines} ଖାଇଛନ୍ତି କି?",
        "ଆପଣ ନିଜ ଔଷଧଗୁଡ଼ିକ ଖାଇଛନ୍ତି କି?",
        "ଔଷଧ",
        "ଏବଂ",
        "କ୍ଷମା କରିବେ, ମୁଁ ବୁଝିପାରିଲି ନାହିଁ। ଆପଣ ଔଷଧ ଖାଇଛନ୍ତି କି?",
        "ଆପଣଙ୍କ କଥା ଶୁଣାଯାଉନାହିଁ। ଆପଣ ଔଷଧ ଖାଇଛନ୍ତି କି?",
        "କିଛି ଅସୁବିଧା ନାହିଁ। ମୁଁ ଟିକେ ପରେ ପୁଣି ଫୋନ୍ କରିବି କି?",
        "ଠିକ୍ ଅଛି। ଔଷଧ ବିଷୟରେ ମୁଁ ପରାମର୍ଶ ଦେଇପାରିବି ନାହିଁ, କିନ୍ତୁ ଆପଣଙ୍କ ପିଲାଙ୍କୁ ଜଣାଇଦେବି। ନିଜର ଯତ୍ନ ନେବେ।",
        ("ବହୁତ ଭଲ, ଧନ୍ୟବାଦ। ନିଜର ଯତ୍ନ ନେବେ।",),
        ("ଠିକ୍ ଅଛି, ମୁଁ ଟିକେ ପରେ ପୁଣି ଫୋନ୍ କରିବି।",),
        "ଠିକ୍ ଅଛି, ମୁଁ ଆପଣଙ୍କ ପିଲାଙ୍କୁ ଜଣାଇଦେବି। ନିଜର ଯତ୍ନ ନେବେ।",
        "{medicines}। ଆପଣ ଖାଇଛନ୍ତି କି?",
        "ଆପଣ ଔଷଧ ଖାଇଛନ୍ତି ବୋଲି କହିଲେ କି?",
    ),
    "en-IN": Phrases(
        "Hello {name}, I am your child's AI assistant.",
        "Have you taken your {medicines}?",
        "Have you taken your medicines?",
        "medicine",
        "and",
        "Sorry, I did not catch that. Have you taken your medicine?",
        "I cannot hear you. Have you taken your medicine?",
        "That is all right. Shall I call you again in a little while?",
        "All right. I cannot give advice about medicines, but I will tell your child. Take care.",
        ("Very good, thank you. Take care.", "That is good to hear. Take care."),
        ("All right, I will call you again {when}.", "Okay, I will call you again {when}."),
        "All right, I will tell your child. Take care.",
        "{medicines}. Have you taken it?",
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

PURPOSE_PROMPT = """A family helper will say each of these medicine purposes aloud, in everyday spoken {language}, native script, just before the word "{noun}" (as Bengali says "প্রেশারের" before "ওষুধ" for blood pressure). For each purpose give only those words: at most three, without the word "{noun}", no numbers. Reply with one JSON object only, mapping each purpose exactly as given to its words."""

JUDGE_PROMPT = """An AI assistant is on a phone call with {name}, an elderly parent, to ask whether they took their medicine. Medicines due now, numbered:
{medicines}
"heard", "callback_minutes" and "message" are about the parent's LAST words only; earlier lines are history. Reply with one JSON object only:
{{"heard": "problem"/"which"/"unsure"/"taken"/"not_yet"/"unclear", "items": {{"1": "taken"/"not_taken"/"unknown"}}, "callback_minutes": number/null, "message": "..."}}

"heard": pick the FIRST that fits the parent's words:
- "problem": tablets finished, lost or missing; feeling unwell (dizzy, pain, weak); side effect; confused about the dose; or ANY question about what to do or how much to take, even if they also say something else.
- "which": their last words ask which medicine is meant, or what it is called (e.g. "which medicine?", "কোন ওষুধ?", "कौन सी दवा?"). Asking how many to take, or whether to take it ("আজ 2টো খেতে পারি?", "2 गोली खा लूँ?"), is "problem", not "which".
- "unsure": they do not remember, or are not sure, whether they took it (e.g. "মনে পড়ছে না", "याद नहीं").
- "taken": they took it, or took some of the medicines.
- "not_yet": they have not taken it, or will take it later.
- "unclear": hello, who is this, cannot hear, silence, noise, off topic.

"items": one entry for EVERY numbered medicine, from all the parent has said in the call (later words win): "taken", "not_taken", or "unknown" if they have not said. A plain "yes, I took it" covers every medicine. "Only the blood pressure one" means the others are "not_taken".

"callback_minutes": minutes until they want the next call, if they named a time; 0 if they refused a call back; otherwise null.

"message": only for "problem", else "". One short line in simple English for their child, starting with "{name}", reporting only what the parent actually said, including any question they asked. Do not name a medicine the parent did not mention. Invent nothing. Never write he, she, his or her.
Examples: "{name} says the tablets have run out." / "{name} feels dizzy and asked about taking a double dose."
"""

OFFER_PENDING = (
    "\nThe assistant just asked whether to call back. A reply such as yes, ok, no need, later or "
    'after an hour answers that: heard is "not_yet" unless they report something else.'
)


def _phrases(lang: str) -> Phrases:
    return PHRASES.get(lang, PHRASES["en-IN"])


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
    return words | (_ask_purpose_words(lang, missing) if missing else {})


def _medicine_phrase(lang: str, items: list[Item]) -> str:
    """"blood pressure and fever medicine"; a medicine we cannot describe goes by its name."""
    phrases = _phrases(lang)
    words = _purpose_words(lang, items)
    described = list(dict.fromkeys(words[_purpose(i)] for i in items if _purpose(i) in words))
    parts = [f"{_join(described, phrases.joiner)} {phrases.noun}"] if described else []
    parts += [item["name"] for item in items if _purpose(item) not in words]
    return _join(parts, phrases.joiner)


def opening(parent_name: str, lang: str, items: list[Item]) -> str:
    """First thing the agent says: the AI disclosure, then the question, both kept short."""
    phrases = _phrases(lang)
    if len(items) > MAX_LISTED_IN_OPENING:
        question = phrases.question_all
    else:
        question = phrases.question.format(medicines=_medicine_phrase(lang, items))
    return f"{phrases.disclosure.format(name=parent_name)} {question}"


def _which(lang: str, items: list[Item]) -> str:
    """Answer to "which medicine?": what each is for and its printed name, then ask again."""
    phrases = _phrases(lang)
    words = _purpose_words(lang, items)
    named = [
        f"{words[_purpose(item)]} {phrases.noun} {item['name']}" if _purpose(item) in words
        else item["name"]
        for item in items
    ]
    return phrases.which.format(medicines=", ".join(named))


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
    if data.get("heard") not in HEARD:
        log.warning("unusable model reply: %.300s", data)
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


def _problem_message(
    value: object, items: list[Item], transcript: list[dict], parent_name: str
) -> str:
    """The model's summary if it only names medicines it may, else a plain fallback."""
    line = _text(value)
    said = " ".join(turn["text"] for turn in transcript if turn["role"] == "parent").casefold()
    invented = len(items) > 1 and any(
        item["name"].casefold() in line.casefold() and item["name"].casefold() not in said
        for item in items
    )
    if line and len(line) <= MAX_MESSAGE_CHARS and not invented:
        return line
    return f"{parent_name} reported a problem. Please call."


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


def reply(
    lang: str,
    items: list[Item],
    transcript: list[dict],
    parent_name: str = "Your parent",
    callback_allowed: bool = True,
) -> dict:
    """Next agent turn, given the transcript ending with the parent's latest words.

    Returns {"say", "done", "outcome", "callback_minutes", "message", "model_ok"}. "model_ok" is
    False when the chat model failed or returned unusable output and a fixed fallback was used,
    so a failed judgement can be told apart from a parent who was really unclear.
    """
    phrases = _phrases(lang)
    said = [turn["text"] for turn in transcript if turn["role"] == "agent"]
    last = len(said) + 1 >= config.MAX_AGENT_TURNS
    offered = callback_allowed and said[-1:] == [phrases.offer]
    words = _words(transcript[-1]["text"])
    model_ok, data, heard = True, {}, "unclear"

    if not words:
        if not offered and not last:
            return _keep_talking(phrases.unheard) | {"model_ok": True}
    # A bare "yes" or "okay" is never taken as proof (silence is transcribed that way): ask once,
    # then believe a second plain yes. Answers to the call-back offer are not about the medicine.
    elif not offered and FILLER_WORDS.issuperset(words):
        if phrases.confirm not in said:
            if not last:
                return _keep_talking(phrases.confirm) | {"model_ok": True}
        elif YES_WORDS.intersection(words):
            heard, data = "taken", {"items": {str(n): "taken" for n in range(1, len(items) + 1)}}
    else:
        data = _judge(lang, items, transcript, parent_name, offered)
        model_ok = bool(data)
        heard = data.get("heard", "unclear")

    return _act(heard, data, lang, items, transcript, parent_name,
                callback_allowed, offered, last) | {"model_ok": model_ok}


def _act(
    heard: str, data: dict, lang: str, items: list[Item], transcript: list[dict],
    parent_name: str, callback_allowed: bool, offered: bool, last: bool,
) -> dict:
    """Turn what was heard into the agent's next line and, if the call ends, its result."""
    phrases = _phrases(lang)
    heard, taken, missed = _verdict(heard, items, data, offered)

    if heard == "problem":
        message = _problem_message(data.get("message"), items, transcript, parent_name)
        return _end(phrases.closing, "problem", message)

    if heard == "partial":
        message = (f"{parent_name} says they took {_their_medicines(taken)} "
                   f"but not {_their_medicines(missed)}. Please call.")
        return _end(phrases.closing, "problem", message)

    if heard == "unsure":
        open_items = [item for item in items if item not in taken + missed] or items
        message = (f"{parent_name} could not remember whether they took "
                   f"{_their_medicines(open_items)}. Please call.")
        return _end(phrases.closing, "problem", message)

    if heard in ("unclear", "which"):
        if not last:
            if heard == "which":
                return _keep_talking(_which(lang, items))
            return _keep_talking(phrases.offer if offered else phrases.ask_again)
        message = f"Could not confirm that {parent_name} took {_their_medicines(items)}. Please call."
        return _end(phrases.closing, "problem", message)

    if heard == "taken":
        message = f"{parent_name} says they have taken {_their_medicines(items)}."
        return _end(random.choice(phrases.thanks), "taken", message)

    if callback_allowed and not offered and not last:
        return _keep_talking(phrases.offer)
    message = f"{parent_name} says they have not taken {_their_medicines(items)} yet."
    minutes = _callback_minutes(data.get("callback_minutes")) if offered else None
    say = _will_call(lang, minutes) if minutes else phrases.noted
    return _end(say, "not_yet", message, minutes)
