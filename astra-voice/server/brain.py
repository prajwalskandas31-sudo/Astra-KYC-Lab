"""How Astra reads the person, not just the words.

Works offline (no key): mood detection and an everyday-questions knowledge
base in Kannada, Hindi, Tamil, Telugu and English, including the English words
Indians mix into every sentence ("details beku", "time kitna lagega"). The
dialogue engine uses it to:

  * notice how the customer feels and respond like a person would
      angry    "how many times will you call, this is irritating"  -> apologise, keep it short
      worried  "is this a fraud?"                                  -> reassure, then explain
      confused "I don't understand"                                -> say it more simply
      busy     "jaldi karo, I'm driving"                           -> keep it short
      sad      "my father is in hospital"                          -> offer to call another time
  * answer what customers really ask on these calls (which details, why KYC,
    any charge, how did you get my number, can I go to the branch, is my data
    safe, where is the SMS, how are you, what time is it) instead of "Sorry, I
    didn't understand".

Anything this can't handle goes to the optional conversation model (llm.py).
"""

from datetime import datetime, timedelta, timezone

from . import langs as _langs
from . import nlu

IST = timezone(timedelta(hours=5, minutes=30))

# ---------------------------------------------------------------- moods
_ANGRY = {
    "irritating", "irritated", "annoying", "annoyed", "nonsense", "rubbish", "stupid", "angry", "fed", "disturbing",
    "disturb", "harass", "harassing", "waste", "useless",
    "bakwas", "बकवास", "pareshaan", "परेशान", "dimaag", "दिमाग", "gussa", "गुस्सा", "tang", "तंग", "faltu", "फालतू",
    "ತಲೆನೋವು", "ತಲೆ", "ಕಿರಿಕಿರಿ", "ಸಿಟ್ಟು", "ಹಿಂಸೆ", "ತಲೆಕೆಡಿಸ್ಬೇಡಿ", "talenovu", "kirikiri", "sittu", "himse",
    "எரிச்சல்", "தொல்லை", "கோபம்", "erichal", "thollai", "kobam",
    "విసుగు", "చిరాకు", "కోపం", "visugu", "chiraku", "kopam",
}
_AGAIN_AND_AGAIN = ({"how", "many", "times"}, {"kitni", "baar"}, {"कितनी", "बार"}, {"ಎಷ್ಟು", "ಸಲ"},
                    {"ಎಷ್ಟು", "ಸಾರಿ"}, {"eshtu", "sala"}, {"எத்தனை", "தடவை"}, {"ఎన్ని", "సార్లు"}, {"again", "again"})
_WORRIED = {
    "fraud", "scam", "fake", "cheat", "cheating", "scared", "afraid", "worried", "hacked", "hack",
    "dar", "डर", "धोखा", "dhokha", "ठग", "thag", "फ्रॉड",
    "ಮೋಸ", "ಭಯ", "ಹೆದರಿಕೆ", "mosa", "bhaya", "ಮೋಸಗಾರರು",
    "மோசடி", "பயம்", "bayam", "mosadi", "ஏமாற்று",
    "మోసం", "భయం", "bhayam", "mosam",
}
_CONFUSED_WORDS = {"understand", "understood", "samajh", "समझ", "ಅರ್ಥ", "artha", "புரியல", "புரியவில்லை", "புரியலை",
                   "puriyala", "అర్థం", "artham", "matlab", "मतलब", "clear"}
_CONFUSED_ALWAYS = {"confused", "confusing", "ಗೊತ್ತಾಗ್ತಿಲ್ಲ", "ಅರ್ಥವಾಗ್ತಿಲ್ಲ", "ಅರ್ಥವಾಗಲಿಲ್ಲ", "gottagtilla",
                    "புரியல", "புரியவில்லை", "అర్థంకాలేదు", "అర్థం‌కాలేదు"}
_BUSY = {"hurry", "quick", "quickly", "fast", "driving", "meeting", "urgent", "jaldi", "जल्दी", "ड्राइव", "ड्राइविंग",
         "ಬೇಗ", "bega", "ಅರ್ಜೆಂಟ್", "ಡ್ರೈವಿಂಗ್", "சீக்கிரம்", "seekiram", "seekram", "త్వరగా", "twaraga", "tvaraga"}
_SAD = {
    "hospital", "sick", "ill", "unwell", "died", "death", "passed", "funeral", "accident", "surgery", "operation",
    "bimaar", "बीमार", "अस्पताल", "aspatal", "hospital", "मौत", "guzar", "गुज़र", "गुजर",
    "ಆಸ್ಪತ್ರೆ", "aspatre", "ಹುಷಾರಿಲ್ಲ", "husharilla", "ತೀರಿಕೊಂಡರು", "ಸತ್ತರು", "ಅಪಘಾತ", "ಆಪರೇಷನ್",
    "மருத்துவமனை", "ஆஸ்பத்திரி", "உடம்பு", "இறந்துவிட்டார்", "விபத்து",
    "ఆసుపత్రి", "హాస్పిటల్", "చనిపోయారు", "ప్రమాదం", "ఆరోగ్యం",
}


def mood(text: str) -> str | None:
    """'angry' | 'worried' | 'confused' | 'busy' | 'sad' | None. Sad wins: it changes what Astra should do."""
    toks = nlu.tokens(text)
    if not toks:
        return None
    s = set(toks)
    if s & _SAD:
        return "sad"
    if s & _ANGRY or any(pat <= s for pat in _AGAIN_AND_AGAIN) or ("again" in s and "calling" in s):
        return "angry"
    if s & _WORRIED:
        return "worried"
    negated = nlu.yes_no(text) == "no" or any(t.endswith(("ಿಲ್ಲ", "ಲ್ಲ", "ில்லை", "లేదు")) for t in toks)
    if s & _CONFUSED_ALWAYS or (s & _CONFUSED_WORDS and (negated or {"nahi", "nahin", "नहीं", "not", "don", "didn"} & s)):
        return "confused"
    if s & _BUSY:
        return "busy"
    return None


# ---------------------------------------------------------------- everyday questions
_DETAILS = {"details", "detail", "information", "info", "documents", "ವಿವರ", "ವಿವರಗಳು", "ವಿವರಗಳನ್ನು", "vivara",
            "vivaragalu", "jaankari", "jankari", "जानकारी", "विवरण", "விவரம்", "விவரங்கள்", "vivaram", "వివరాలు",
            "వివరాలను", "vivaralu"}
_NEED = {"need", "needed", "want", "require", "beku", "ಬೇಕು", "chahiye", "चाहिए", "vendum", "வேண்டும்", "venum",
         "வேணும்", "kaavaali", "కావాలి", "which", "what", "ಯಾವ", "yaava", "कौन", "kaun", "kya", "क्या",
         "என்ன", "ఏ", "ఏమి", "thara", "ಥರ", "ತರ", "type", "kind", "all"}
_KYC_WHY = {"why", "kyon", "kyun", "क्यों", "ಯಾಕೆ", "yaake", "ஏன்", "yen", "ఎందుకు", "enduku", "mandatory",
            "compulsory", "zaroori", "ज़रूरी", "जरूरी", "ಕಡ್ಡಾಯ", "kaddaya", "கட்டாயம்", "తప్పనిసరి", "needed", "need",
            "rule", "rules", "rbi", "sebi"}
_HAPPEN = {"happen", "happens", "happened", "hoga", "होगा", "ಏನಾಗುತ್ತೆ", "ಏನಾಗುತ್ತದೆ", "enaagutte", "என்னாகும்",
           "என்ன ஆகும்", "ఏమవుతుంది", "emavutundi", "blocked", "block", "band", "freeze", "frozen"}
_MONEY = {"charge", "charges", "fee", "fees", "cost", "pay", "payment", "money", "paisa", "paise", "पैसा", "पैसे",
          "शुल्क", "ಹಣ", "ದುಡ್ಡು", "ಶುಲ್ಕ", "duddu", "hana", "பணம்", "காசு", "கட்டணம்", "panam", "kaasu",
          "డబ్బు", "రుసుము", "dabbu"}
_FEE_WORDS = {"charge", "charges", "fee", "fees", "शुल्क", "ಶುಲ್ಕ", "கட்டணம்", "రుసుము"}
_NUMBER = {"number", "नंबर", "ನಂಬರ್", "ನಂಬರ", "எண்", "நம்பர்", "నంబర్"}
_FROM_WHERE = {"get", "got", "where", "how", "mila", "मिला", "kahan", "कहाँ", "कहां", "ಎಲ್ಲಿ", "elli", "ಸಿಕ್ತು",
               "sikthu", "ಹೇಗೆ", "எங்கே", "எப்படி", "kidaichadhu", "ఎక్కడ", "ఎలా", "dorikindi"}
_BRANCH = {"branch", "office", "ब्रांच", "शाखा", "ಬ್ರಾಂಚ್", "ಶಾಖೆ", "ஆபீஸ்", "கிளை", "బ్రాంచ్", "ఆఫీస్", "visit"}
_DATA = {"data", "privacy", "secure", "share", "shared", "misuse", "डेटा", "ಡೇಟಾ", "டேட்டா", "డేటా", "leak"}
_SMS = {"sms", "code", "message", "msg", "कोड", "मैसेज", "ಕೋಡ್", "ಮೆಸೇಜ್", "குறியீடு", "கோட்", "మెసేజ్", "కోడ్", "otp"}
_NOT_COME = {"not", "nahi", "nahin", "नहीं", "illa", "ಬಂದಿಲ್ಲ", "bandilla", "ಬರಲಿಲ್ಲ", "aaya", "आया", "வரவில்லை",
             "வரல", "varala", "రాలేదు", "raaledu", "didn", "received", "come", "came", "where", "which", "what"}
_THANKS = {"thanks", "thank", "dhanyavaad", "dhanyavad", "shukriya", "धन्यवाद", "शुक्रिया", "ಧನ್ಯವಾದ",
           "ಧನ್ಯವಾದಗಳು", "thanku", "நன்றி", "nandri", "ధన్యవాదాలు", "dhanyavaadaalu"}


def _how_are_you(s: set[str]) -> bool:
    return (("how" in s and "you" in s and s & {"are", "doing", "r"}) or
            (s & {"kaise", "कैसे"} and s & {"ho", "hain", "हो", "हैं", "hai"} and not s & {"kare", "karu", "karna"}) or
            bool(s & {"ಹೇಗಿದ್ದೀರಾ", "ಹೇಗಿದ್ದೀರಿ", "hegiddira", "hegiddiri", "ஹவ்", "எப்படியிருக்கீங்க", "ఎలాఉన్నారు"}) or
            ("எப்படி" in s and s & {"இருக்கீங்க", "இருக்கிறீர்கள்", "irukeenga"}) or
            (s & {"ఎలా", "ela"} and s & {"ఉన్నారు", "unnaru", "unnaaru"}) or
            any(set(words) <= s for words in _HOW_ARE_YOU_EXTRA))


def topic(text: str) -> str | None:
    """An everyday question with a known answer, as a prompt key suffix (kb_<topic>), or None."""
    toks = nlu.tokens(text)
    if not toks or len(toks) > 16:
        return None
    s = set(toks)
    q = nlu.is_question(text)
    if _how_are_you(s):
        return "how_are_you"
    if s & _THANKS and len(toks) <= 4:
        return "thanks"
    if "kyc" in s and s & (_KYC_WHY | _langs.scoped_now("kyc_why")):
        return "why_kyc"
    if s & _HAPPEN and (q or s & _IF):
        return "if_not_done"
    if s & _DETAILS and (q or s & _NEED):
        return "which_details"
    if s & _MONEY and (q or s & _FEE_WORDS):
        return "cost"
    if s & _NUMBER and s & _FROM_WHERE and not s & _SMS:
        return "number_source"
    if s & _BRANCH and q:
        return "branch"
    if s & _DATA:
        return "data_safety"
    if s & _SMS and (q or s & _NOT_COME) and not nlu.digit_string(text):
        return "sms_code"
    if (("what" in s and "time" in s and not s & {"take", "takes", "long", "need"}) or s & {"baje", "बजे"}
            or ("today" in s and s & {"date", "day"})):
        return "time"
    return None


# ---------------------------------------------------------------- Marathi, Bengali, Gujarati, Malayalam, Punjabi, Odia
_IF = {"if", "agar", "अगर", "not", "nahi"}
_HOW_ARE_YOU_EXTRA: list[tuple] = []
_W = _langs.with_variants
for _m in _langs.MODULES:
    _w = _m.WORDS
    _ANGRY |= _W(_w.get("angry", ()))
    _WORRIED |= _W(_w.get("worried", ()))
    _CONFUSED_WORDS |= _W(_w.get("confused", ()))
    _CONFUSED_ALWAYS |= _W(_w.get("confused_always", ()))
    _BUSY |= _W(_w.get("busy", ()))
    _SAD |= _W(_w.get("sad", ()))
    _DETAILS |= _W(_w.get("details", ()))
    _NEED |= _W(_w.get("need", ()))
    _KYC_WHY |= _W(_w.get("kyc_why", ()))
    _HAPPEN |= _W(_w.get("happen", ()))
    _MONEY |= _W(_w.get("money", ()))
    _FEE_WORDS |= _W(_w.get("fee", ()))
    _NUMBER |= _W(_w.get("number", ()))
    _FROM_WHERE |= _W(_w.get("from_where", ()))
    _BRANCH |= _W(_w.get("branch", ()))
    _DATA |= _W(_w.get("data", ()))
    _SMS |= _W(_w.get("sms", ()))
    _NOT_COME |= _W(_w.get("not_come", ()))
    _THANKS |= _W(_w.get("thanks", ()))
    _IF |= _W(_w.get("if", ()))
    _HOW_ARE_YOU_EXTRA += [tuple(nlu.normalise(w) for w in t) for t in _m.HOW_ARE_YOU]


PLEASANTRIES = {"how_are_you", "thanks"}   # answer and carry straight on, no side conversation needed


def now_ist() -> str:
    """'4:35 PM, Tuesday 8 December' in India time."""
    t = datetime.now(IST)
    return f"{t.strftime('%I:%M %p').lstrip('0')}, {t.strftime('%A')} {t.day} {t.strftime('%B')}"
