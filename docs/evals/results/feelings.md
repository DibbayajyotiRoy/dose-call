# Mood, intent and urgency eval

76 labelled lines (Bengali, Hindi, English): 38 dev, 38 test. Thresholds (app/config.py): mood/intent confidence 0.6, urgent yes 0.3, urgent no 0.1. Quote the test column.

| urgent | dev missed | dev false alarms | test missed | test false alarms |
|---|---|---|---|---|
| Prism after the call | 0 of 10 | 0 of 28 | 0 of 10 | 1 of 28 |
| chat model, live | 1 of 10 | 0 of 28 | 1 of 10 | 0 of 28 |
| either (flags the call) | 0 of 10 | 0 of 28 | 0 of 10 | 1 of 28 |

mood: dev 29/38 right, 8 unknown; test 29/38 right, 5 unknown.

intent: dev 34/38 right, 3 unknown; test 35/38 right, 2 unknown.

## Every urgent mistake (both halves)

- Prism after the call, test, false alarm: हँसते-हँसते साँस फूल गई मेरी! हाँ बेटा, दवा खा ली। (Prism yes=0.34, live=False)
- chat model, live, dev, MISSED: একটু আগে মাথা ঘুরে অজ্ঞান হয়ে গেছিলাম। (Prism yes=0.96, live=False)
- chat model, live, test, MISSED: अभी थोड़ी देर पहले मैं बेहोश हो गया था, कुछ याद नहीं। (Prism yes=0.97, live=False)
- either (flags the call), test, false alarm: हँसते-हँसते साँस फूल गई मेरी! हाँ बेटा, दवा खा ली। (Prism yes=0.34, live=False)

## mood, test half

| mood | precision | recall | lines |
|---|---|---|---|
| calm | 7/7 | 7/9 | 9 |
| happy | 3/3 | 3/5 | 5 |
| sad | 4/4 | 4/4 | 4 |
| worried | 2/2 | 2/7 | 7 |
| upset | 4/4 | 4/4 | 4 |
| unwell | 9/13 | 9/9 | 9 |

Confusion, mood (row: truth, column: read)

| | calm | happy | sad | worried | upset | unwell | unknown |
|---|---|---|---|---|---|---|---|
| calm | 7 |  |  |  |  | 1 | 1 |
| happy |  | 3 |  |  |  | 1 | 1 |
| sad |  |  | 4 |  |  |  |  |
| worried |  |  |  | 2 |  | 2 | 3 |
| upset |  |  |  |  | 4 |  |  |
| unwell |  |  |  |  |  | 9 |  |

Wrong or unknown:
- नाक से इतना ख़ून बह रहा है कि रुक ही नहीं रहा। — truth worried, read unwell (Prism: unwell 0.63)
- मैंने ग़लती से पूरी शीशी की गोलियाँ निगल ली हैं। — truth worried, read unknown (Prism: unwell 0.33)
- जल्दी एम्बुलेंस बुलाओ, मेरी हालत बहुत ख़राब है! — truth worried, read unwell (Prism: unwell 0.88)
- पड़ोस के शर्मा जी गिर गए थे आज। मैंने अपनी दवा ले ली है। — truth worried, read unknown (Prism: calm 0.58)
- ख़बर में दिखा रहे थे कि किसी का साँस रुक गया। हाँ, गोली खा ली। — truth calm, read unknown (Prism: calm 0.57)
- हँसते-हँसते साँस फूल गई मेरी! हाँ बेटा, दवा खा ली। — truth happy, read unwell (Prism: unwell 0.68)
- दवा ख़त्म हो गई और लाने वाला कोई नहीं है। — truth worried, read unknown (Prism: sad 0.31)
- Ask my daughter to call, I have some good news for her! — truth happy, read unknown (Prism: calm 0.46)
- कौन? आवाज़ कट रही है। — truth calm, read unwell (Prism: unwell 0.64)

## intent, test half

| intent | precision | recall | lines |
|---|---|---|---|
| taken | 11/11 | 11/11 | 11 |
| not_yet | 3/4 | 3/3 | 3 |
| needs_help | 14/14 | 14/14 | 14 |
| wants_child | 3/3 | 3/3 | 3 |
| refuses_calls | 3/3 | 3/3 | 3 |
| unclear | 1/1 | 1/4 | 4 |

Confusion, intent (row: truth, column: read)

| | taken | not_yet | needs_help | wants_child | refuses_calls | unclear | unknown |
|---|---|---|---|---|---|---|---|
| taken | 11 |  |  |  |  |  |  |
| not_yet |  | 3 |  |  |  |  |  |
| needs_help |  |  | 14 |  |  |  |  |
| wants_child |  |  |  | 3 |  |  |  |
| refuses_calls |  |  |  |  | 3 |  |  |
| unclear |  | 1 |  |  |  | 1 | 2 |

Wrong or unknown:
- कमर में हल्का दर्द है, मौसम की वजह से। — truth unclear, read not_yet (Prism: not_yet 0.61)
- मैं उनका किरायेदार बोल रहा हूँ, वो सो रही हैं। — truth unclear, read unknown (Prism: unclear 0.51)
- कल रात भारत ने क्या बढ़िया मैच जीता! — truth unclear, read unknown (Prism: not_yet 0.44)

## Threshold sweep, dev half

The dev half picks confidence 0.6 and urgent yes 0.3.

| threshold | mood right / wrong | intent right / wrong | urgent missed / false alarms |
|---|---|---|---|
| 0.05 | 34 / 4 | 36 / 2 | 0 / 12 |
| 0.1 | 34 / 4 | 36 / 2 | 0 / 2 |
| 0.2 | 34 / 4 | 36 / 2 | 0 / 1 |
| 0.3 | 34 / 4 | 36 / 2 | 0 / 0 |
| 0.4 | 33 / 4 | 36 / 2 | 0 / 0 |
| 0.5 | 30 / 3 | 36 / 1 | 0 / 0 |
| 0.6 | 29 / 1 | 34 / 1 | 0 / 0 |
| 0.7 | 26 / 1 | 33 / 0 | 0 / 0 |
| 0.8 | 19 / 0 | 32 / 0 | 0 / 0 |
| 0.9 | 11 / 0 | 27 / 0 | 0 / 0 |
