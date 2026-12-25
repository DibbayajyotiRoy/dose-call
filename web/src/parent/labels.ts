// The words on the parent's screen, for a parent who may not read English. Each is shown with an icon.
// NOT REVIEWED BY A NATIVE SPEAKER: hi, bn, ta, te, mr, gu, kn, ml, pa and od were all written by an AI.
// Have each one checked by someone who speaks it at home before real parents see it.

import { Clock, MicOff, TriangleAlert, WifiOff } from 'lucide-react'

import type { ErrorCode } from './live/protocol'

export type Problem = ErrorCode | 'mic'
/** Why calls could not be turned on. */
export type SetupProblem = 'micBlocked' | 'noMic' | 'needsHttps'

export const PROBLEM_ICONS = { busy: Clock, connection: WifiOff, unavailable: TriangleAlert, mic: MicOff }

export interface Labels extends Record<SetupProblem, string> {
  lang: string // the HTML lang attribute, so the right font shaping is picked
  incoming: string
  reminder: string
  answer: string
  decline: string
  connecting: string
  speaking: string // shown while the agent talks: "listen"
  speakNow: string
  oneMoment: string
  done: string
  mute: string
  muted: string
  endCall: string
  callEnded: string
  youSaid: string
  agentSaid: string
  turnOn: string
  ring: string
  talk: string
  waiting: string
  problems: Record<Problem, string>
  /** Only where the browser has no date names of its own (Chrome: Punjabi, Odia). Sunday first. */
  calendar?: { days: string[]; months: string[] }
}

const en: Labels = {
  lang: 'en',
  incoming: 'Incoming call',
  reminder: 'Medicine reminder',
  answer: 'Answer',
  decline: 'Decline',
  connecting: 'Connecting',
  speaking: 'Listen',
  speakNow: 'Speak now',
  oneMoment: 'One moment',
  done: "I'm done speaking",
  mute: 'Mute',
  muted: 'Muted',
  endCall: 'End call',
  callEnded: 'Call ended',
  youSaid: 'You said',
  agentSaid: 'Dose Call said',
  turnOn: 'Turn on calls',
  ring: 'Ring',
  talk: 'Talk',
  waiting: 'No calls right now',
  micBlocked: 'Microphone blocked. Allow it next to the web address, then tap again.',
  noMic: 'No microphone found. Connect one and tap again.',
  needsHttps: 'This needs a secure connection. Open the https address in an up-to-date browser.',
  problems: {
    busy: 'The line is busy. Please wait.',
    connection: 'No connection. Please wait.',
    unavailable: 'Not working right now. Please wait.',
    mic: 'The microphone is not working.',
  },
}

const hi: Labels = {
  lang: 'hi',
  incoming: 'फ़ोन आ रहा है',
  reminder: 'दवा का समय हो गया',
  answer: 'फ़ोन उठाएँ',
  decline: 'काट दें',
  connecting: 'फ़ोन जुड़ रहा है',
  speaking: 'सुनिए',
  speakNow: 'अब बोलिए',
  oneMoment: 'ज़रा रुकिए',
  done: 'मेरी बात हो गई',
  mute: 'माइक बंद',
  muted: 'माइक बंद है',
  endCall: 'फ़ोन रखें',
  callEnded: 'कॉल ख़त्म',
  youSaid: 'आपने कहा',
  agentSaid: 'Dose Call ने कहा',
  turnOn: 'कॉल चालू करें',
  ring: 'घंटी',
  talk: 'बात',
  waiting: 'अभी कोई कॉल नहीं',
  micBlocked: 'माइक की इजाज़त नहीं है। वेब पते के पास से इजाज़त दें, फिर दोबारा दबाएँ।',
  noMic: 'माइक नहीं मिला। माइक लगाकर दोबारा दबाएँ।',
  needsHttps: 'सुरक्षित कनेक्शन चाहिए। नए ब्राउज़र में https वाला पता खोलें।',
  problems: {
    busy: 'लाइन व्यस्त है। थोड़ा रुकिए।',
    connection: 'इंटरनेट नहीं है। थोड़ा रुकिए।',
    unavailable: 'अभी फ़ोन नहीं हो पा रहा। थोड़ा रुकिए।',
    mic: 'माइक नहीं चल रहा।',
  },
}

const bn: Labels = {
  lang: 'bn',
  incoming: 'ফোন আসছে',
  reminder: 'ওষুধের সময় হয়েছে',
  answer: 'ফোন ধরুন',
  decline: 'কেটে দিন',
  connecting: 'কানেক্ট হচ্ছে',
  speaking: 'শুনুন',
  speakNow: 'এখন বলুন',
  oneMoment: 'একটু অপেক্ষা করুন',
  done: 'আমার বলা হয়ে গেছে',
  mute: 'মাইক বন্ধ',
  muted: 'মাইক বন্ধ আছে',
  endCall: 'ফোন রাখুন',
  callEnded: 'ফোন শেষ',
  youSaid: 'আপনি বললেন',
  agentSaid: 'Dose Call বলল',
  turnOn: 'ফোন চালু করুন',
  ring: 'রিং',
  talk: 'কথা',
  waiting: 'এখন কোনো ফোন নেই',
  micBlocked: 'মাইকের অনুমতি নেই। ওয়েব ঠিকানার পাশে অনুমতি দিন, তারপর আবার টিপুন।',
  noMic: 'মাইক পাওয়া যায়নি। মাইক লাগিয়ে আবার টিপুন।',
  needsHttps: 'নিরাপদ সংযোগ দরকার। নতুন ব্রাউজারে https ঠিকানাটি খুলুন।',
  problems: {
    busy: 'লাইন ব্যস্ত। একটু অপেক্ষা করুন।',
    connection: 'ইন্টারনেট নেই। একটু অপেক্ষা করুন।',
    unavailable: 'এখন ফোন হচ্ছে না। একটু অপেক্ষা করুন।',
    mic: 'মাইক কাজ করছে না।',
  },
}

const ta: Labels = {
  lang: 'ta',
  incoming: 'போன் வருது',
  reminder: 'மருந்து நேரம்',
  answer: 'எடுங்க',
  decline: 'கட் பண்ணுங்க',
  connecting: 'கனெக்ட் ஆகுது',
  speaking: 'கேளுங்க',
  speakNow: 'இப்போ பேசுங்க',
  oneMoment: 'கொஞ்சம் இருங்க',
  done: 'பேசி முடிச்சுட்டேன்',
  mute: 'மைக் ஆஃப்',
  muted: 'மைக் ஆஃப்',
  endCall: 'போன் வைங்க',
  callEnded: 'கால் முடிஞ்சது',
  youSaid: 'நீங்க சொன்னது',
  agentSaid: 'Dose Call சொன்னது',
  turnOn: 'கால் ஆன் பண்ணுங்க',
  ring: 'ரிங்',
  talk: 'பேச்சு',
  waiting: 'இப்போ கால் எதுவும் இல்லை',
  micBlocked: 'மைக்குக்கு அனுமதி இல்லை. இணைய முகவரி பக்கத்தில் அனுமதி கொடுத்து, மறுபடி தட்டுங்க.',
  noMic: 'மைக் கிடைக்கலை. மைக்கை இணைச்சு மறுபடி தட்டுங்க.',
  needsHttps: 'பாதுகாப்பான இணைப்பு வேணும். புதிய பிரவுசரில் https முகவரியைத் திறங்க.',
  problems: {
    busy: 'லைன் பிஸியா இருக்கு. கொஞ்சம் இருங்க.',
    connection: 'இன்டர்நெட் இல்லை. கொஞ்சம் இருங்க.',
    unavailable: 'இப்போ கால் வேலை செய்யலை. கொஞ்சம் இருங்க.',
    mic: 'மைக் வேலை செய்யலை.',
  },
}

const te: Labels = {
  lang: 'te',
  incoming: 'ఫోన్ వస్తోంది',
  reminder: 'మందు వేళ అయింది',
  answer: 'ఎత్తండి',
  decline: 'కట్ చేయండి',
  connecting: 'కలుస్తోంది',
  speaking: 'వినండి',
  speakNow: 'ఇప్పుడు చెప్పండి',
  oneMoment: 'కాస్త ఆగండి',
  done: 'చెప్పడం అయిపోయింది',
  mute: 'మైక్ ఆఫ్',
  muted: 'మైక్ ఆఫ్‌లో ఉంది',
  endCall: 'పెట్టేయండి',
  callEnded: 'కాల్ ముగిసింది',
  youSaid: 'మీరు అన్నది',
  agentSaid: 'Dose Call అన్నది',
  turnOn: 'కాల్స్ ఆన్ చేయండి',
  ring: 'రింగ్',
  talk: 'మాట',
  waiting: 'ఇప్పుడు కాల్స్ ఏమీ లేవు',
  micBlocked: 'మైక్‌కు అనుమతి లేదు. వెబ్ అడ్రస్ పక్కన అనుమతి ఇచ్చి, మళ్ళీ నొక్కండి.',
  noMic: 'మైక్ కనబడలేదు. మైక్ పెట్టి మళ్ళీ నొక్కండి.',
  needsHttps: 'సురక్షిత కనెక్షన్ కావాలి. కొత్త బ్రౌజర్‌లో https అడ్రస్ తెరవండి.',
  problems: {
    busy: 'లైన్ బిజీగా ఉంది. కాస్త ఆగండి.',
    connection: 'ఇంటర్నెట్ లేదు. కాస్త ఆగండి.',
    unavailable: 'ఇప్పుడు కాల్ పని చేయడం లేదు. కాస్త ఆగండి.',
    mic: 'మైక్ పని చేయడం లేదు.',
  },
}

const mr: Labels = {
  lang: 'mr',
  incoming: 'फोन येतोय',
  reminder: 'औषधाची वेळ झाली',
  answer: 'फोन उचला',
  decline: 'कट करा',
  connecting: 'फोन जोडला जातोय',
  speaking: 'ऐका',
  speakNow: 'आता बोला',
  oneMoment: 'थोडं थांबा',
  done: 'माझं बोलून झालं',
  mute: 'माइक बंद',
  muted: 'माइक बंद आहे',
  endCall: 'फोन ठेवा',
  callEnded: 'कॉल संपला',
  youSaid: 'तुम्ही म्हणालात',
  agentSaid: 'Dose Call म्हणाले',
  turnOn: 'कॉल सुरू करा',
  ring: 'रिंग',
  talk: 'बोलणं',
  waiting: 'सध्या कोणताही कॉल नाही',
  micBlocked: 'माइकला परवानगी नाही. वेब पत्त्याजवळ परवानगी द्या, मग पुन्हा दाबा.',
  noMic: 'माइक सापडला नाही. माइक जोडून पुन्हा दाबा.',
  needsHttps: 'सुरक्षित कनेक्शन हवं. नवीन ब्राउझरमध्ये https पत्ता उघडा.',
  problems: {
    busy: 'लाइन व्यस्त आहे. थोडं थांबा.',
    connection: 'इंटरनेट नाही. थोडं थांबा.',
    unavailable: 'आत्ता फोन लागत नाही. थोडं थांबा.',
    mic: 'माइक चालत नाही.',
  },
}

const gu: Labels = {
  lang: 'gu',
  incoming: 'ફોન આવે છે',
  reminder: 'દવાનો સમય થયો',
  answer: 'ફોન ઉપાડો',
  decline: 'કાપી નાખો',
  connecting: 'ફોન જોડાય છે',
  speaking: 'સાંભળો',
  speakNow: 'હવે બોલો',
  oneMoment: 'જરા થોભો',
  done: 'મારી વાત થઈ ગઈ',
  mute: 'માઇક બંધ',
  muted: 'માઇક બંધ છે',
  endCall: 'ફોન મૂકો',
  callEnded: 'કૉલ પૂરો થયો',
  youSaid: 'તમે કહ્યું',
  agentSaid: 'Dose Call એ કહ્યું',
  turnOn: 'કૉલ ચાલુ કરો',
  ring: 'રિંગ',
  talk: 'વાત',
  waiting: 'હમણાં કોઈ કૉલ નથી',
  micBlocked: 'માઇકની પરવાનગી નથી. વેબ સરનામાની બાજુમાં પરવાનગી આપો, પછી ફરી દબાવો.',
  noMic: 'માઇક મળ્યું નહીં. માઇક લગાવીને ફરી દબાવો.',
  needsHttps: 'સુરક્ષિત કનેક્શન જોઈએ. નવા બ્રાઉઝરમાં https વાળું સરનામું ખોલો.',
  problems: {
    busy: 'લાઇન વ્યસ્ત છે. જરા થોભો.',
    connection: 'ઇન્ટરનેટ નથી. જરા થોભો.',
    unavailable: 'અત્યારે ફોન નથી થતો. જરા થોભો.',
    mic: 'માઇક ચાલતું નથી.',
  },
}

const kn: Labels = {
  lang: 'kn',
  incoming: 'ಫೋನ್ ಬರುತ್ತಿದೆ',
  reminder: 'ಔಷಧಿ ಸಮಯ ಆಗಿದೆ',
  answer: 'ಫೋನ್ ಎತ್ತಿ',
  decline: 'ಕಟ್ ಮಾಡಿ',
  connecting: 'ಕನೆಕ್ಟ್ ಆಗುತ್ತಿದೆ',
  speaking: 'ಕೇಳಿ',
  speakNow: 'ಈಗ ಹೇಳಿ',
  oneMoment: 'ಸ್ವಲ್ಪ ಇರಿ',
  done: 'ನನ್ನ ಮಾತು ಮುಗಿಯಿತು',
  mute: 'ಮೈಕ್ ಆಫ್',
  muted: 'ಮೈಕ್ ಆಫ್ ಆಗಿದೆ',
  endCall: 'ಫೋನ್ ಇಡಿ',
  callEnded: 'ಕಾಲ್ ಮುಗಿಯಿತು',
  youSaid: 'ನೀವು ಹೇಳಿದ್ದು',
  agentSaid: 'Dose Call ಹೇಳಿದ್ದು',
  turnOn: 'ಕಾಲ್ ಆನ್ ಮಾಡಿ',
  ring: 'ರಿಂಗ್',
  talk: 'ಮಾತು',
  waiting: 'ಈಗ ಯಾವ ಕಾಲ್ ಇಲ್ಲ',
  micBlocked: 'ಮೈಕ್‌ಗೆ ಅನುಮತಿ ಇಲ್ಲ. ವೆಬ್ ವಿಳಾಸದ ಪಕ್ಕದಲ್ಲಿ ಅನುಮತಿ ಕೊಟ್ಟು, ಮತ್ತೆ ಒತ್ತಿ.',
  noMic: 'ಮೈಕ್ ಸಿಗಲಿಲ್ಲ. ಮೈಕ್ ಹಾಕಿ ಮತ್ತೆ ಒತ್ತಿ.',
  needsHttps: 'ಸುರಕ್ಷಿತ ಕನೆಕ್ಷನ್ ಬೇಕು. ಹೊಸ ಬ್ರೌಸರ್‌ನಲ್ಲಿ https ವಿಳಾಸ ತೆರೆಯಿರಿ.',
  problems: {
    busy: 'ಲೈನ್ ಬ್ಯುಸಿ ಇದೆ. ಸ್ವಲ್ಪ ಇರಿ.',
    connection: 'ಇಂಟರ್ನೆಟ್ ಇಲ್ಲ. ಸ್ವಲ್ಪ ಇರಿ.',
    unavailable: 'ಈಗ ಕಾಲ್ ಆಗುತ್ತಿಲ್ಲ. ಸ್ವಲ್ಪ ಇರಿ.',
    mic: 'ಮೈಕ್ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ.',
  },
}

const ml: Labels = {
  lang: 'ml',
  incoming: 'ഫോൺ വരുന്നു',
  reminder: 'മരുന്നിന് സമയമായി',
  answer: 'എടുക്കൂ',
  decline: 'കട്ട് ചെയ്യൂ',
  connecting: 'കണക്ട് ആകുന്നു',
  speaking: 'കേൾക്കൂ',
  speakNow: 'ഇനി പറയൂ',
  oneMoment: 'ഒന്ന് നിൽക്കൂ',
  done: 'പറഞ്ഞു കഴിഞ്ഞു',
  mute: 'മൈക്ക് ഓഫ്',
  muted: 'മൈക്ക് ഓഫ് ആണ്',
  endCall: 'ഫോൺ വെക്കൂ',
  callEnded: 'കോൾ കഴിഞ്ഞു',
  youSaid: 'നിങ്ങൾ പറഞ്ഞത്',
  agentSaid: 'Dose Call പറഞ്ഞത്',
  turnOn: 'കോൾ ഓൺ ചെയ്യൂ',
  ring: 'റിങ്',
  talk: 'സംസാരം',
  waiting: 'ഇപ്പോൾ കോളൊന്നും ഇല്ല',
  micBlocked: 'മൈക്കിന് അനുമതിയില്ല. വെബ് വിലാസത്തിന് അടുത്ത് അനുമതി കൊടുത്ത്, വീണ്ടും അമർത്തൂ.',
  noMic: 'മൈക്ക് കണ്ടില്ല. മൈക്ക് ഘടിപ്പിച്ച് വീണ്ടും അമർത്തൂ.',
  needsHttps: 'സുരക്ഷിത കണക്ഷൻ വേണം. പുതിയ ബ്രൗസറിൽ https വിലാസം തുറക്കൂ.',
  problems: {
    busy: 'ലൈൻ തിരക്കിലാണ്. ഒന്ന് നിൽക്കൂ.',
    connection: 'ഇന്റർനെറ്റ് ഇല്ല. ഒന്ന് നിൽക്കൂ.',
    unavailable: 'ഇപ്പോൾ കോൾ കിട്ടുന്നില്ല. ഒന്ന് നിൽക്കൂ.',
    mic: 'മൈക്ക് പ്രവർത്തിക്കുന്നില്ല.',
  },
}

const pa: Labels = {
  lang: 'pa',
  incoming: 'ਫ਼ੋਨ ਆ ਰਿਹਾ ਹੈ',
  reminder: 'ਦਵਾਈ ਦਾ ਵੇਲਾ ਹੋ ਗਿਆ',
  answer: 'ਫ਼ੋਨ ਚੁੱਕੋ',
  decline: 'ਕੱਟ ਦਿਓ',
  connecting: 'ਫ਼ੋਨ ਜੁੜ ਰਿਹਾ ਹੈ',
  speaking: 'ਸੁਣੋ',
  speakNow: 'ਹੁਣ ਬੋਲੋ',
  oneMoment: 'ਜ਼ਰਾ ਰੁਕੋ',
  done: 'ਮੇਰੀ ਗੱਲ ਹੋ ਗਈ',
  mute: 'ਮਾਈਕ ਬੰਦ',
  muted: 'ਮਾਈਕ ਬੰਦ ਹੈ',
  endCall: 'ਫ਼ੋਨ ਰੱਖੋ',
  callEnded: 'ਕਾਲ ਖ਼ਤਮ',
  youSaid: 'ਤੁਸੀਂ ਕਿਹਾ',
  agentSaid: 'Dose Call ਨੇ ਕਿਹਾ',
  turnOn: 'ਕਾਲ ਚਾਲੂ ਕਰੋ',
  ring: 'ਘੰਟੀ',
  talk: 'ਗੱਲ',
  waiting: 'ਹੁਣ ਕੋਈ ਕਾਲ ਨਹੀਂ',
  micBlocked: 'ਮਾਈਕ ਦੀ ਇਜਾਜ਼ਤ ਨਹੀਂ ਹੈ। ਵੈੱਬ ਪਤੇ ਦੇ ਕੋਲੋਂ ਇਜਾਜ਼ਤ ਦਿਓ, ਫਿਰ ਦੁਬਾਰਾ ਦਬਾਓ।',
  noMic: 'ਮਾਈਕ ਨਹੀਂ ਲੱਭਿਆ। ਮਾਈਕ ਲਾ ਕੇ ਦੁਬਾਰਾ ਦਬਾਓ।',
  needsHttps: 'ਸੁਰੱਖਿਅਤ ਕਨੈਕਸ਼ਨ ਚਾਹੀਦਾ ਹੈ। ਨਵੇਂ ਬ੍ਰਾਊਜ਼ਰ ਵਿੱਚ https ਵਾਲਾ ਪਤਾ ਖੋਲ੍ਹੋ।',
  problems: {
    busy: 'ਲਾਈਨ ਰੁੱਝੀ ਹੋਈ ਹੈ। ਜ਼ਰਾ ਰੁਕੋ।',
    connection: 'ਇੰਟਰਨੈੱਟ ਨਹੀਂ ਹੈ। ਜ਼ਰਾ ਰੁਕੋ।',
    unavailable: 'ਹੁਣੇ ਫ਼ੋਨ ਨਹੀਂ ਹੋ ਰਿਹਾ। ਜ਼ਰਾ ਰੁਕੋ।',
    mic: 'ਮਾਈਕ ਨਹੀਂ ਚੱਲ ਰਿਹਾ।',
  },
  calendar: {
    days: ['ਐਤਵਾਰ', 'ਸੋਮਵਾਰ', 'ਮੰਗਲਵਾਰ', 'ਬੁੱਧਵਾਰ', 'ਵੀਰਵਾਰ', 'ਸ਼ੁੱਕਰਵਾਰ', 'ਸ਼ਨਿੱਚਰਵਾਰ'],
    months: ['ਜਨਵਰੀ', 'ਫ਼ਰਵਰੀ', 'ਮਾਰਚ', 'ਅਪ੍ਰੈਲ', 'ਮਈ', 'ਜੂਨ', 'ਜੁਲਾਈ', 'ਅਗਸਤ', 'ਸਤੰਬਰ', 'ਅਕਤੂਬਰ', 'ਨਵੰਬਰ', 'ਦਸੰਬਰ'],
  },
}

const od: Labels = {
  lang: 'or', // Sarvam calls Odia "od-IN"; browsers know it as "or"
  incoming: 'ଫୋନ୍ ଆସୁଛି',
  reminder: 'ଔଷଧ ସମୟ ହେଲା',
  answer: 'ଫୋନ୍ ଉଠାନ୍ତୁ',
  decline: 'କାଟି ଦିଅନ୍ତୁ',
  connecting: 'ଫୋନ୍ ଲାଗୁଛି',
  speaking: 'ଶୁଣନ୍ତୁ',
  speakNow: 'ଏବେ କୁହନ୍ତୁ',
  oneMoment: 'ଟିକେ ରୁହନ୍ତୁ',
  done: 'ମୋ କଥା ସରିଲା',
  mute: 'ମାଇକ୍ ବନ୍ଦ',
  muted: 'ମାଇକ୍ ବନ୍ଦ ଅଛି',
  endCall: 'ଫୋନ୍ ରଖନ୍ତୁ',
  callEnded: 'କଲ୍ ସରିଲା',
  youSaid: 'ଆପଣ କହିଲେ',
  agentSaid: 'Dose Call କହିଲା',
  turnOn: 'କଲ୍ ଚାଲୁ କରନ୍ତୁ',
  ring: 'ରିଂ',
  talk: 'କଥା',
  waiting: 'ଏବେ କୌଣସି କଲ୍ ନାହିଁ',
  micBlocked: 'ମାଇକ୍ ପାଇଁ ଅନୁମତି ନାହିଁ। ୱେବ୍ ଠିକଣା ପାଖରେ ଅନୁମତି ଦିଅନ୍ତୁ, ତାପରେ ପୁଣି ଦବାନ୍ତୁ।',
  noMic: 'ମାଇକ୍ ମିଳିଲା ନାହିଁ। ମାଇକ୍ ଲଗାଇ ପୁଣି ଦବାନ୍ତୁ।',
  needsHttps: 'ସୁରକ୍ଷିତ ସଂଯୋଗ ଦରକାର। ନୂଆ ବ୍ରାଉଜରରେ https ଠିକଣା ଖୋଲନ୍ତୁ।',
  problems: {
    busy: 'ଲାଇନ୍ ବ୍ୟସ୍ତ ଅଛି। ଟିକେ ରୁହନ୍ତୁ।',
    connection: 'ଇଣ୍ଟରନେଟ୍ ନାହିଁ। ଟିକେ ରୁହନ୍ତୁ।',
    unavailable: 'ଏବେ ଫୋନ୍ ହେଉନାହିଁ। ଟିକେ ରୁହନ୍ତୁ।',
    mic: 'ମାଇକ୍ କାମ କରୁନାହିଁ।',
  },
  calendar: {
    days: ['ରବିବାର', 'ସୋମବାର', 'ମଙ୍ଗଳବାର', 'ବୁଧବାର', 'ଗୁରୁବାର', 'ଶୁକ୍ରବାର', 'ଶନିବାର'],
    months: ['ଜାନୁଆରୀ', 'ଫେବୃଆରୀ', 'ମାର୍ଚ୍ଚ', 'ଅପ୍ରେଲ', 'ମଇ', 'ଜୁନ୍', 'ଜୁଲାଇ', 'ଅଗଷ୍ଟ', 'ସେପ୍ଟେମ୍ବର', 'ଅକ୍ଟୋବର', 'ନଭେମ୍ବର', 'ଡିସେମ୍ବର'],
  },
}

/** One entry for every language in app/config.py. */
type LangCode = `${'hi' | 'bn' | 'ta' | 'te' | 'mr' | 'gu' | 'kn' | 'ml' | 'pa' | 'od' | 'en'}-IN`

const BY_LANG: Record<LangCode, Labels> = {
  'hi-IN': hi,
  'bn-IN': bn,
  'ta-IN': ta,
  'te-IN': te,
  'mr-IN': mr,
  'gu-IN': gu,
  'kn-IN': kn,
  'ml-IN': ml,
  'pa-IN': pa,
  'od-IN': od,
  'en-IN': en,
}

export const labelsFor = (lang: string): Labels => BY_LANG[lang as LangCode] ?? en
