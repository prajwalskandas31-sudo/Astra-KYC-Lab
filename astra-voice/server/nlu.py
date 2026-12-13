"""Rule-based understanding for Kannada, Hindi, Tamil, Telugu, English, code-mixed speech, and
the languages in langs/ (Marathi, Bengali, Gujarati, Malayalam, Punjabi, Odia).

No model and no key needed. Everything works on the text the speech recogniser
gives back, which may be native script (ಹೌದು, हाँ), romanised (houdu, haan) or a
mix ("haan, 21 MG Road").
"""

import re

from . import langs as _langs
from . import numbers_indic as _ni

KN_RANGE = ("ಀ", "೿")
DEVA_RANGE = ("ऀ", "ॿ")
TA_RANGE = ("஀", "௿")
TE_RANGE = ("ఀ", "౿")
BN_RANGE = ("\u0980", "\u09ff")
PA_RANGE = ("\u0a00", "\u0a7f")
GU_RANGE = ("\u0a80", "\u0aff")
OR_RANGE = ("\u0b00", "\u0b7f")
ML_RANGE = ("\u0d00", "\u0d7f")
_SCRIPT_RANGES = {"kn": KN_RANGE, "hi": DEVA_RANGE, "ta": TA_RANGE, "te": TE_RANGE,
                  "bn": BN_RANGE, "pa": PA_RANGE, "gu": GU_RANGE, "or": OR_RANGE, "ml": ML_RANGE}
_ALL_RANGES = tuple(_SCRIPT_RANGES.values())
# Kannada, Devanagari, Tamil, Telugu, Bengali, Gurmukhi, Gujarati, Odia, Malayalam digits -> 0-9
_INDIC_DIGITS = str.maketrans("".join(chr(z + d) for z in (0x0CE6, 0x0966, 0x0BE6, 0x0C66, 0x09E6, 0x0A66, 0x0AE6, 0x0B66, 0x0D66)
                                      for d in range(10)), "0123456789" * 9)
# Bengali / Gurmukhi / Gujarati / Odia: drop the nukta (ਫ਼ = ਫ), as recognisers write it either way.
# (Devanagari is left alone: the Hindi word lists already spell both forms.)
_FOLD = {k: v for k, v in str.maketrans(_langs._table._DROP).items() if not 0x0900 <= k <= 0x097F}
# Malayalam chillu letters in the old ZWJ spelling (ന്‍) -> atomic form (ൻ), before ZWJ is dropped.
_ML_CHILLU = (("ണ്\u200d", "ൺ"), ("ന്\u200d", "ൻ"), ("ര്\u200d", "ർ"), ("ല്\u200d", "ൽ"), ("ള്\u200d", "ൾ"), ("ക്\u200d", "ൿ"))
_SPLIT = re.compile(r"[\s,.;:!?।|\"'()\[\]/\\\-–—]+")


def normalise(text: str) -> str:
    text = (text or "").translate(_INDIC_DIGITS)
    if "\u200d" in text:
        for old, new in _ML_CHILLU:
            text = text.replace(old, new)
    text = text.replace("‌", "").replace("‍", "").translate(_FOLD)
    return text.strip().lower()


# English words that speech recognisers write in Indic script when people mix
# languages ("ಡೀಟೇಲ್ಸ್ ಬೇಕು", "कॉल कट करो", "ಡು ಯು ವಾಂಟ್"). Mapped back to English so
# every rule below understands everyday code-mixed speech.
LOANS = {
    # Kannada script
    "ಕಾಲ್": "call", "ಡೀಟೇಲ್ಸ್": "details", "ಡಿಟೇಲ್ಸ್": "details", "ಡೀಟೈಲ್ಸ್": "details", "ಡಿಟೈಲ್ಸ್": "details",
    "ಡು": "do", "ಯು": "you", "ವಾಂಟ್": "want", "ಓಕೆ": "ok", "ಯೆಸ್": "yes", "ನೋ": "no", "ಕೆವೈಸಿ": "kyc",
    "ಎಸ್ಎಂಎಸ್": "sms", "ಮೆಸೇಜ್": "message", "ಕೋಡ್": "code", "ಫ್ರಾಡ್": "fraud", "ಟೈಮ್": "time",
    "ಬ್ಯಾಂಕ್": "bank", "ಲೇಟರ್": "later", "ಬ್ಯುಸಿ": "busy", "ಬಿಜಿ": "busy", "ವೇಟ್": "wait", "ಪ್ಲೀಸ್": "please",
    "ಹಲೋ": "hello", "ಕಟ್": "cut", "ಥ್ಯಾಂಕ್ಸ್": "thanks", "ಥ್ಯಾಂಕ್ಯೂ": "thanks", "ಫೋನ್": "phone",
    "ನಂಬರ್": "number", "ಡೇಟಾ": "data", "ಆಫೀಸ್": "office", "ಬ್ರಾಂಚ್": "branch", "ವಾಟ್": "what", "ವೈ": "why",
    "ಹೌ": "how", "ಆರ್": "are", "ರೋಬೋ": "robot", "ಡಿಸ್ಕನೆಕ್ಟ್": "disconnect", "ಕಂಟಿನ್ಯೂ": "continue",
    # Devanagari
    "कॉल": "call", "काल": "call", "डिटेल्स": "details", "डीटेल्स": "details", "डिटेल": "details", "ओके": "ok",
    "यस": "yes", "यैस": "yes", "नो": "no", "केवाईसी": "kyc", "मैसेज": "message", "कोड": "code", "फ्रॉड": "fraud",
    "टाइम": "time", "बैंक": "bank", "लेटर": "later", "बिज़ी": "busy", "बिजी": "busy", "वेट": "wait",
    "सॉरी": "sorry", "प्लीज़": "please", "प्लीज": "please", "कट": "cut", "थैंक्स": "thanks", "थैंक्यू": "thanks",
    "फ़ोन": "phone", "फोन": "phone", "नंबर": "number", "डेटा": "data", "ब्रांच": "branch", "ऑफिस": "office",
    "कंटिन्यू": "continue",
    # Tamil script
    "கால்": "call", "டீடெயில்ஸ்": "details", "டீடைல்ஸ்": "details", "ஓகே": "ok", "எஸ்": "yes", "நோ": "no",
    "மெசேஜ்": "message", "கோட்": "code", "ஃப்ராட்": "fraud", "டைம்": "time", "பேங்க்": "bank", "பிஸி": "busy",
    "வெயிட்": "wait", "சாரி": "sorry", "ப்ளீஸ்": "please", "கட்": "cut", "தேங்க்ஸ்": "thanks", "போன்": "phone",
    "நம்பர்": "number", "டேட்டா": "data", "பிராஞ்ச்": "branch", "கண்டினியூ": "continue",
    # Telugu script
    "కాల్": "call", "డీటెయిల్స్": "details", "డిటైల్స్": "details", "ఓకే": "ok", "యెస్": "yes", "నో": "no",
    "మెసేజ్": "message", "కోడ్": "code", "ఫ్రాడ్": "fraud", "టైమ్": "time", "బ్యాంక్": "bank", "బిజీ": "busy",
    "వెయిట్": "wait", "సారీ": "sorry", "ప్లీజ్": "please", "కట్": "cut", "థ్యాంక్స్": "thanks", "ఫోన్": "phone",
    "నంబర్": "number", "డేటా": "data", "బ్రాంచ్": "branch", "కంటిన్యూ": "continue",
}


def tokens(text: str) -> list[str]:
    t = normalise(text).replace("’", "'")
    return [LOANS.get(w, w) for w in (w.strip("'") for w in _SPLIT.split(t)) if w]


def _in(tok: str, rng: tuple[str, str]) -> bool:
    return any(rng[0] <= c <= rng[1] for c in tok)


def _is_kn(tok: str) -> bool:
    return _in(tok, KN_RANGE)


def _is_indic(tok: str) -> bool:
    return any(_in(tok, r) for r in _ALL_RANGES)


# ---------------------------------------------------------------- yes / no
YES = {
    # English
    "yes", "yeah", "yea", "yep", "yup", "ya", "yah", "correct", "right", "sure", "ok", "okay",
    "fine", "absolutely", "definitely", "continue", "proceed", "alright", "true", "exactly",
    "certainly", "ahead", "course", "yess", "yesh", "haanji",
    # Hindi
    "हाँ", "हां", "हा", "हाँजी", "हांजी", "जी", "सही", "ठीक", "बिल्कुल", "बिलकुल", "चलिए", "जरूर", "ज़रूर",
    "haan", "han", "haa", "haanji", "hanji", "ji", "jee", "sahi", "theek", "thik", "bilkul", "chaliye", "zaroor",
    # Kannada
    "ಹೌದು", "ಹೌದ್", "ಹೌದೌದು", "ಹೂಂ", "ಹೂ", "ಹುಂ", "ಹಾ", "ಹಾಂ", "ಹಾಂಜಿ", "ಸರಿ", "ಸರಿಯಿದೆ", "ಸರಿಯಾಗಿದೆ", "ಓಕೆ", "ಖಂಡಿತ", "ಮುಂದುವರಿಸಿ",
    "houdu", "haudu", "howdu", "hodu", "hoon", "hu", "sari", "sariyide", "sariyagide", "khanditha", "munduvarisi",
    # Tamil
    "ஆமா", "ஆமாம்", "ஆம்", "சரி", "சரிதான்", "ஓகே", "தொடருங்கள்", "aama", "aamaa", "aamaam", "aamam", "saridhaan", "sarithaan",
    # Telugu
    "అవును", "అవునండి", "సరే", "సరైనది", "ఓకే", "కొనసాగించండి", "avunu", "avunandi", "aunu", "sare", "sarainadi",
}
NO = {
    "no", "nope", "nah", "not", "wrong", "incorrect", "never", "don't", "dont", "stop", "cancel",
    "नहीं", "नही", "ना", "न", "गलत", "ग़लत", "मत", "nahi", "nahin", "nai", "na", "galat", "mat",
    "ಇಲ್ಲ", "ಇಲ್ಲಾ", "ಇಲ್ಲಪ್ಪ", "ಇಲ್ಲರೀ", "ಇಲ್ರಿ", "ಬೇಡ", "ಬೇಡಾ", "ತಪ್ಪು", "ಸರಿಯಿಲ್ಲ",
    "illa", "illaa", "illappa", "ilri", "beda", "bedaa", "thappu", "tappu", "sariyilla",
    "இல்லை", "இல்ல", "வேண்டாம்", "தப்பு", "தவறு", "illai", "vendaam", "vendam", "thavaru",
    "కాదు", "లేదు", "వద్దు", "తప్పు", "kaadu", "kadu", "ledu", "vaddu",
}
_KN_ALL = {"ಎಲ್ಲ", "ಎಲ್ಲಾ", "ಎಲ್ಲವೂ"}  # "all", which also ends in ಲ್ಲ


def _is_no(tok: str) -> bool:
    if tok in NO:
        return True
    # Kannada / Tamil negation is usually a suffix: ಸರಿಯಿಲ್ಲ, ಗೊತ್ತಿಲ್ಲ, சரியில்லை
    if _is_kn(tok) and tok not in _KN_ALL and tok.endswith("ಿಲ್ಲ"):
        return True
    if _in(tok, TA_RANGE) and tok.endswith(("ில்லை", "ில்ல")):
        return True
    return _in(tok, ML_RANGE) and tok.endswith(_NO_SUFFIX_ML)   # അറിയില്ല, ശരിയല്ല


def yes_no(text: str) -> str | None:
    """'yes', 'no' or None. A negation anywhere wins ('sahi nahi', 'ಸರಿ ಇಲ್ಲ')."""
    toks = tokens(text)
    if any(_is_no(t) for t in toks):
        return "no"
    yes = YES | _langs.scoped_now("yes")      # Marathi "हो" = yes only on a Marathi call
    if any(t in yes for t in toks):
        return "yes"
    return None


# ---------------------------------------------------------------- human handoff
HUMAN = {
    "agent", "human", "manager", "officer", "executive", "representative", "operator",
    "इंसान", "व्यक्ति", "आदमी", "एजेंट", "अधिकारी", "मैनेजर", "insaan", "insan", "vyakti", "aadmi",
    "manushya", "manushyaru", "sibbandi", "adhikari", "manithar", "manishi", "oozhiyar",
}
_HUMAN_KN_PREFIX = ("ಮನುಷ್ಯ", "ಸಿಬ್ಬಂದಿ", "ಅಧಿಕಾರಿ", "ಏಜೆಂಟ್", "ಮ್ಯಾನೇಜರ್",
                    "மனித", "அதிகாரி", "ஊழியர்", "மேனேஜர்", "మనిషి", "మనుష", "అధికారి", "సిబ్బంది", "మేనేజర్")


_HUMAN_WEAK = {"person", "someone", "somebody", "staff", "people"}
_HUMAN_VERBS = {"talk", "speak", "connect", "transfer", "want", "need", "real", "actual", "give", "put"}


def wants_human(text: str) -> bool:
    toks = tokens(text)
    if "customer" in toks and "care" in toks:
        return True
    if any(t in HUMAN or t.startswith(_HUMAN_KN_PREFIX) for t in toks):
        return True
    # "person" alone is too common ("yes, I am the right person"); require a request verb
    return any(t in _HUMAN_WEAK for t in toks) and any(t in _HUMAN_VERBS for t in toks)


# ---------------------------------------------------------------- "say that again?"
_REPEAT = {
    "repeat", "again", "pardon", "what", "sorry", "hello", "hallo", "hey", "huh", "come",
    "क्या", "दोबारा", "फिर", "हैलो", "हेलो", "हलो", "kya", "dobara", "phir", "fir",
    "ಏನು", "ಏನಂದ್ರಿ", "ಏನ್", "ಮತ್ತೊಮ್ಮೆ", "ಮತ್ತೆ", "ಹಲೋ", "enu", "enandri", "matte", "mattomme",
    "என்ன", "மறுபடியும்", "மறுபடி", "ஹலோ", "enna", "marubadiyum", "marupadiyum",
    "ఏమిటి", "ఏంటి", "మళ్ళీ", "మళ్లీ", "హలో", "emiti", "enti", "malli",
}


def wants_repeat(text: str) -> bool:
    """Short 'what? / say again / hello?' with no answer content."""
    toks = tokens(text)
    return 0 < len(toks) <= 5 and any(t in _REPEAT for t in toks) and yes_no(text) is None         and not parse_numbers(text)


def same_as_record(text: str, value: str) -> bool:
    """Customer repeated the value on record instead of saying yes ('Ramesh Kumar')."""
    heard = set(tokens(text))
    want = [t for t in tokens(value) if len(t) > 1]
    if not want or yes_no(text) == "no":
        return False
    return sum(t in heard for t in want) / len(want) >= 0.7


# ---------------------------------------------------------------- language
_LANG_WORDS = {
    # Each name as every phone recogniser spells it: a Tamil call hears "Hindi" as "இந்தி", a Telugu one as "హిందీ".
    "en": {"english", "इंग्लिश", "अंग्रेज़ी", "अंग्रेजी", "ಇಂಗ್ಲಿಷ್", "ಇಂಗ್ಲೀಷ್", "ಆಂಗ್ಲ", "angrezi",
           "இங்கிலீஷ்", "ஆங்கிலம்", "ஆங்கிலத்தில்", "ఇంగ్లీష్", "ఇంగ్లిష్", "ఆంగ్లం", "ఆంగ్లంలో"},
    "hi": {"hindi", "हिंदी", "हिन्दी", "ಹಿಂದಿ", "ಹಿಂದಿಯಲ್ಲಿ", "இந்தி", "ஹிந்தி", "இந்தியில்", "హిందీ", "హిందీలో"},
    "kn": {"kannada", "kannadalli", "कन्नड़", "कन्नड", "ಕನ್ನಡ", "ಕನ್ನಡದಲ್ಲಿ", "கன்னடம்", "కన్నడ", "కన్నడలో"},
    "ta": {"tamil", "tamizh", "thamizh", "தமிழ்", "தமிழில்", "तमिल", "ತಮಿಳು", "ತಮಿಳಿನಲ್ಲಿ", "తమిళం", "తమిళంలో"},
    "te": {"telugu", "telugulo", "తెలుగు", "తెలుగులో", "तेलुगु", "ತೆಲುಗು", "ತೆಲುಗಿನಲ್ಲಿ", "தெலுங்கு", "தெலுங்கில்"},
}
_LANG_PREFIX = {"kn": "ಕನ್ನಡ", "ta": "தமிழ", "te": "తెలుగ"}
_HI_HINTS = {"haan", "nahi", "nahin", "sahi", "theek", "thik", "mera", "meri", "hai", "hain",
             "bilkul", "galat", "kya", "aap", "mujhe", "naam", "pata", "haanji"}
_KN_HINTS = {"houdu", "haudu", "howdu", "illa", "beda", "sari", "nanna", "namma", "hesaru",
             "vilasa", "heli", "gottilla", "tappu", "thappu", "sariyide", "sariyilla"}
_TA_HINTS = {"aama", "aamaam", "illai", "vendaam", "enna", "peyar", "mugavari", "saridhaan"}
_TE_HINTS = {"avunu", "avunandi", "ledu", "kaadu", "vaddu", "peru", "chirunama", "sare", "emiti"}
_EN_COMMON = {"yes", "my", "is", "the", "name", "address", "correct", "it", "i", "am", "that's",
              "that", "this", "please", "right", "wrong", "date", "birth", "you", "speak", "can",
              "okay", "sure", "what", "of", "and"}


def requested_lang(text: str) -> str | None:
    """Explicit 'speak in Hindi' style request (short utterances only)."""
    toks = tokens(text)
    if not toks or len(toks) > 7:
        return None
    for lang, words in _LANG_WORDS.items():
        if any(t in words or (lang in _LANG_PREFIX and t.startswith(_LANG_PREFIX[lang])) for t in toks):
            return lang
    return None


_HI_DEVA_MARKERS = {"है", "हैं", "नहीं", "नही", "मेरा", "मेरी", "मेरे", "मुझे", "आप", "आपका", "आपको", "क्या",
                    "था", "थी", "रहा", "रही", "में", "और", "को", "से", "कीजिए", "बोलिए", "हूँ", "हूं"}


def _deva_lang(toks: list[str], current: str | None) -> str:
    """Hindi or Marathi? Both use Devanagari, so decide by everyday marker words."""
    hi = sum(t in _HI_DEVA_MARKERS for t in toks)
    mr = sum(t in _MR_DEVA_MARKERS for t in toks)
    if mr > hi:
        return "mr"
    if hi > mr:
        return "hi"
    return current if current in ("hi", "mr") else "hi"


def detect_lang(text: str, current: str | None = None) -> str | None:
    """Best guess of the language a reply is in, or None if unsure.

    `current` is the call's language, used to break a Hindi/Marathi tie.
    """
    t = normalise(text)
    counts = {lang: sum(rng[0] <= c <= rng[1] for c in t) for lang, rng in _SCRIPT_RANGES.items()}
    best = max(counts, key=counts.get)
    if counts[best] >= 2:
        return _deva_lang(tokens(t), current) if best == "hi" else best
    toks = tokens(t)
    scores = {lang: sum(tok in words for tok in toks) for lang, words in _HINTS.items()}
    top = max(scores, key=scores.get)
    if scores[top] and list(scores.values()).count(scores[top]) == 1:
        return top
    words = [tok for tok in toks if tok.isalpha()]
    if len(words) >= 3 and sum(w in _EN_COMMON for w in words) >= 2:
        return "en"
    return None


# ---------------------------------------------------------------- numbers
_UNITS = {
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9,
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
    "eighth": 8, "ninth": 9,
}
_TEENS = {
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "twentieth": 20, "thirtieth": 30, **_ni.TENS_EXTRA,
}
_ORD_SUFFIX = re.compile(r"^(\d+)(st|nd|rd|th)$")


def _small(tok: str) -> int | None:
    """0-99 from English, Hindi, Kannada, Tamil or Telugu number words."""
    if tok in _UNITS:
        return _UNITS[tok]
    if tok in _TEENS:
        return _TEENS[tok]
    return _ni.lookup_small(tok)


def parse_numbers(text: str) -> list[str]:
    """All numbers in the text, in order, as digit strings.

    Handles digits ('15', '0123', '15th'), English words incl. years ('nineteen ninety
    five', 'two thousand five'), Hindi 1-99 ('unnis sau athattar' = 1978), Kannada /
    Tamil / Telugu numbers incl. fused forms (ಎಪ್ಪತ್ತೆಂಟು = 78) and hundred/thousand
    words, and digit-by-digit speech ('one two three four' -> ['1','2','3','4']).

    Each number is built as `total` (thousands) + `group` (0-999).
    """
    out: list[str] = []
    total = 0
    group: int | None = None   # None = no number in progress

    def flush():
        nonlocal total, group
        if group is not None:
            out.append(str(total + group))
        total, group = 0, None

    def start(v: int):
        nonlocal group
        flush()
        group = v

    toks = tokens(text)

    def _numberish(t: str) -> bool:
        return t.isdigit() or _small(t) is not None or t in _TENS

    # Romanised Hindi "do" (= 2) is also an English word, so it only counts next to other numbers:
    # "chaar aath do ek" -> 4 8 2 1, but "I do" stays a word.
    toks = ["2" if t in ("do", "doh") and ((i > 0 and _numberish(toks[i - 1])) or
                                          (i + 1 < len(toks) and _numberish(toks[i + 1]))) else t
            for i, t in enumerate(toks)]

    for tok in toks:
        m = _ORD_SUFFIX.match(tok)
        if m:
            tok = m.group(1)
        if tok.isdigit():
            flush()
            out.append(tok)
            continue
        if tok in _ni.SCALE_1000 or tok == "thousand":
            if group is not None and group >= 1000:
                flush()
            total += (group or 1) * 1000
            group = 0
            continue
        if tok in _ni.SCALE_100 or tok == "hundred":
            if not group:
                group = 100
            elif group < 100:
                group *= 100
            else:
                start(100)
            continue
        if tok in _ni.HUNDREDS:
            v = _ni.HUNDREDS[tok]
            if group == 0 and total:
                group = v                      # ಸಾವಿರದ ಒಂಬೈನೂರ
            elif group is not None and 0 < group < 10 and v == 100:
                group *= 100                   # ಒಂಬತ್ತು ನೂರು
            else:
                start(v)
            continue
        if tok in _TENS:
            t = _TENS[tok]
            if group is not None and group % 100 == 0 and (group >= 100 or total):
                group += t                     # nineteen hundred + seventy
            else:
                start(t)
            continue
        v = _small(tok)
        if v is not None:
            if group is not None and v > 0 and (
                (group % 100 == 0 and (group >= 100 or total))          # unnis sau + athattar
                or (v < 10 and group % 10 == 0 and group % 100 >= 20)   # twenty + one
            ):
                group += v
            else:
                start(v)
            continue
        if tok == "and" and group is not None and (group >= 100 or total):
            continue
        flush()
    flush()

    # "nineteen ninety" -> 1990, "twenty twenty" -> 2020
    merged: list[str] = []
    i = 0
    while i < len(out):
        a = out[i]
        b = out[i + 1] if i + 1 < len(out) else None
        if a in ("19", "20") and b is not None and len(b) == 2 and 10 <= int(b) <= 99:
            merged.append(a + b)
            i += 2
        else:
            merged.append(a)
            i += 1
    return merged


def digit_string(text: str) -> str:
    return "".join(parse_numbers(text))


# ---------------------------------------------------------------- dates
_MONTH_WORDS: dict[str, int] = {}
for _i, _names in enumerate([
    ["january", "jan", "जनवरी", "ಜನವರಿ", "ஜனவரி", "జనవరి"],
    ["february", "feb", "फरवरी", "फ़रवरी", "ಫೆಬ್ರವರಿ", "ಫೆಬ್ರುವರಿ", "பிப்ரவரி", "ఫిబ్రవరి"],
    ["march", "mar", "मार्च", "ಮಾರ್ಚ್", "ಮಾರ್ಚ", "மார்ச்", "మార్చి", "మార్చ్"],
    ["april", "apr", "अप्रैल", "ಏಪ್ರಿಲ್", "ஏப்ரல்", "ఏప్రిల్"],
    ["may", "मई", "ಮೇ", "மே", "మే"],
    ["june", "jun", "जून", "ಜೂನ್", "ஜூன்", "జూన్"],
    ["july", "jul", "जुलाई", "ಜುಲೈ", "ஜூலை", "జూలై"],
    ["august", "aug", "अगस्त", "ಆಗಸ್ಟ್", "ಆಗಸ್ಟ", "ஆகஸ்ட்", "ఆగస్టు", "ఆగస్ట్"],
    ["september", "sep", "sept", "सितंबर", "सितम्बर", "ಸೆಪ್ಟೆಂಬರ್", "செப்டம்பர்", "సెప్టెంబర్"],
    ["october", "oct", "अक्टूबर", "अक्तूबर", "ಅಕ್ಟೋಬರ್", "அக்டோபர்", "అక్టోబర్"],
    ["november", "nov", "नवंबर", "नवम्बर", "ನವೆಂಬರ್", "நவம்பர்", "నవంబర్"],
    ["december", "dec", "दिसंबर", "दिसम्बर", "ಡಿಸೆಂಬರ್", "டிசம்பர்", "డిసెంబర్"],
], start=1):
    for _n in _names:
        _MONTH_WORDS[_n] = _i


def find_month(text: str) -> int | None:
    for tok in tokens(text):
        if tok in _MONTH_WORDS:
            return _MONTH_WORDS[tok]
        if _is_indic(tok):
            # Indic languages add case endings: ಮಾರ್ಚ್‌ನಲ್ಲಿ, ஜூன்ல
            for name, idx in _MONTH_WORDS.items():
                if len(name) >= 3 and not name.isascii() and tok.startswith(name):
                    return idx
    return None


def _compact_date(digits: str) -> list[str] | None:
    """'15031990' -> ['15','03','1990']; '19900315' -> ['15','03','1990']."""
    if len(digits) != 8:
        return None
    if 1900 <= int(digits[4:]) <= 2035:
        return [digits[:2], digits[2:4], digits[4:]]
    if 1900 <= int(digits[:4]) <= 2035:
        return [digits[6:], digits[4:6], digits[:4]]
    return None


def _expand_year(yy: int) -> int:
    """78 -> 1978, 05 -> 2005 (customers are adults, so at least ~15 years old)."""
    from datetime import date
    return 2000 + yy if 2000 + yy <= date.today().year - 15 else 1900 + yy


def check_dob(text: str, expected_iso: str) -> tuple[str, dict | str | None]:
    """Compare a spoken date of birth to 'YYYY-MM-DD', accepting any order.

    Returns (result, heard) where result is 'match', 'mismatch' or 'unclear'
    and heard is what we understood (for repeating back).
    """
    from .prompts import format_date

    ey, em, ed = (int(x) for x in expected_iso.split("-"))
    nums = parse_numbers(text)
    month = find_month(text)

    if month is None:
        single = [n for n in nums if len(n) == 1]
        if len(nums) == 1 and len(nums[0]) == 8:
            nums = _compact_date(nums[0]) or nums
        elif len(single) == len(nums) and len(nums) == 8:
            nums = _compact_date("".join(nums)) or nums

    # "zero three June 2000" / "0 3 June 2000": Astra asks for the day as "03", and people (and the
    # browser's recogniser) say that zero on its own. A lone 0 before a digit is that digit's leading zero.
    merged: list[str] = []
    for n in nums:
        if merged and merged[-1] == "0" and len(n) == 1 and n != "0":
            merged[-1] = n
        else:
            merged.append(n)
    nums = merged

    ints = [int(n) for n in nums]
    years = [n for n in ints if 1900 <= n <= 2035]
    if not years:
        # two-digit year, always spoken last: "12 June 78", "12 06 78"
        if (month is not None and len(ints) == 2) or (month is None and len(ints) == 3):
            if 0 <= ints[-1] <= 99 and all(1 <= n <= 31 for n in ints[:-1]):
                ints[-1] = _expand_year(ints[-1])
                nums = [str(n) for n in ints]
                years = [ints[-1]]
    if not years:
        return "unclear", " ".join(nums) or None
    if len(years) > 1:
        return "unclear", " ".join(nums)  # several years: refuse to guess
    year = years[0]
    rest = list(ints)
    rest.remove(year)

    # Security: exactly one candidate date. Listing many numbers must not
    # brute-force a match, so extra numbers make the answer unclear.
    if month is not None:
        if len(rest) != 1 or not 1 <= rest[0] <= 31:
            return "unclear", None
        day = rest[0]
        ok = (year, month, day) == (ey, em, ed)
        return ("match" if ok else "mismatch"), format_date(day, month, year)

    if len(rest) != 2:
        return "unclear", " ".join(nums)
    a, b = rest
    # Spoken day/month order varies, so accept DD MM or MM DD (only these two readings).
    ok = year == ey and ((a, b) == (ed, em) or (a, b) == (em, ed))
    if ok:
        return "match", format_date(ed, em, ey)
    d, m = (b, a) if a <= 12 < b else (a, b)
    heard = format_date(d, m, year) if 1 <= m <= 12 and 1 <= d <= 31 else " ".join(nums)
    return "mismatch", heard


def check_pan_last4(text: str, expected: str) -> tuple[str, str | None]:
    digits = digit_string(text)
    if len(digits) != 4:  # exactly four digits; no guessing from longer strings
        return "unclear", (" ".join(digits) or None)
    got = digits
    return ("match" if got == expected else "mismatch"), " ".join(got)


# ---------------------------------------------------------------- corrections
_LEAD_FILLERS = YES | NO | {
    "it's", "its", "it", "is", "the", "actually", "my", "name", "address", "correct", "should",
    "be", "write", "please", "sorry", "i", "am", "and", "but", "that", "this",
    "मेरा", "मेरी", "नाम", "पता", "है", "सही", "वो", "यह", "mera", "meri", "naam", "pata", "hai",
    "ನನ್ನ", "ಹೆಸರು", "ವಿಳಾಸ", "ಸರಿಯಾದ", "nanna", "hesaru", "vilasa",
}


_TRAIL_FILLERS = {"है", "हैं", "hai", "hain", "ಆಗಿದೆ", "ಇದೆ", "ide", "aagide", "please", "only", "ಅಷ್ಟೇ"}


def correction_content(text: str) -> str:
    """Strip leading 'No, it's ...' style words, keeping the corrected value."""
    words = (text or "").split()
    while words and normalise(words[0]).strip(",.!?।") in _LEAD_FILLERS:
        words.pop(0)
    while words and normalise(words[-1]).strip(",.!?।") in _TRAIL_FILLERS:
        words.pop()
    return " ".join(words).strip(" ,.!?।")


# ---------------------------------------------------------------- accessibility / control intents
_STOP = {
    "stop", "end", "hang", "quit", "बंद", "रोको", "रोकिए", "band", "roko", "rokiye", "bas",
    "ನಿಲ್ಲಿಸಿ", "ನಿಲ್ಲಿಸು", "ಸಾಕು", "nillisi", "saaku", "saku",
    "நிறுத்து", "நிறுத்துங்க", "நிறுத்துங்கள்", "போதும்", "niruthu", "nirutthunga", "podhum",
    "ఆపండి", "ఆపు", "చాలు", "aapandi", "aapu", "chaalu",
    # "cut the call / put the phone down" in everyday speech
    "cut", "disconnect", "kaat", "काट", "काटो", "काटिए", "rakh", "रख", "rakho", "रखो", "rakhiye", "रखिए",
    "ಇಡ್ತೀನಿ", "idtini", "ವಯ್ಯಿ", "வையுங்க", "வைங்க", "vaiyunga", "పెట్టేయండి", "పెట్టేస్తా", "petteyandi",
}
_STOP_OK = _STOP | {
    "call", "this", "it", "please", "now", "up", "the", "just", "i", "want", "to", "you", "can", "ji", "jee",
    "karo", "kijiye", "kar", "do", "कीजिए", "करो", "करें", "कर", "दो", "यह", "ये", "कॉल", "yeh", "ye",
    "ಕರೆ", "ಮಾಡಿ", "ಈ", "kare", "ee", "கால்", "இந்த", "inda", "ఈ", "కాల్", "చేయండి",
    "phone", "de", "दे", "दो", "ok", "okay", "sari", "ಸರಿ", "theek", "ठीक", "hai", "है", "ನಾನು", "naanu",
    "பண்ணுங்க", "pannunga", "பண்ணு", "cheyandi", "నేను", "nenu", "ab", "अब", "ಈಗ", "eega",
}


def wants_stop(text: str) -> bool:
    """'Stop the call / band karo / ನಿಲ್ಲಿಸಿ': the customer can end the call at any time.

    Every word must be a stop word or call-control filler, so an address like
    'near the bus stop' or 'don't stop' is never treated as a stop request.
    """
    toks = tokens(text)
    if not toks or len(toks) > 6 or not any(t in _STOP for t in toks):
        return False
    if toks[0] in ("end", "hang", "band", "rakh", "रख") and len(toks) == 1:
        return False  # a lone "end" or "band" is too ambiguous
    return all(t in _STOP_OK for t in toks)


_SLOW = {
    "slow", "slowly", "slower", "धीरे", "धीरे-धीरे", "आराम", "dheere", "dhire", "aaram",
    "ನಿಧಾನ", "ನಿಧಾನವಾಗಿ", "nidhaana", "nidhana", "nidhanavagi",
    "மெதுவா", "மெதுவாக", "medhuva", "methuva", "medhuvaaga",
    "నెమ్మదిగా", "నెమ్మది", "nemmadiga", "nemmadi",
}


def wants_slower(text: str) -> bool:
    toks = tokens(text)
    return 0 < len(toks) <= 8 and any(t in _SLOW or t.startswith(("ನಿಧಾನ", "మెల్ల", "నెమ్మ", "மெதுவ")) for t in toks)


_LATER = {
    "later", "busy", "tomorrow", "evening", "बाद", "baad", "व्यस्त", "busy", "kal", "कल", "shaam",
    "ಆಮೇಲೆ", "ನಾಳೆ", "amele", "aamele", "naale", "bijiyagiddini",
    "பிறகு", "அப்புறம்", "நாளை", "appuram", "piragu", "naalai",
    "తర్వాత", "తరువాత", "రేపు", "tarvata", "taruvata", "repu",
}
_CALL_WORDS = {"call", "phone", "कॉल", "फोन", "ಕರೆ", "ಫೋನ್", "kare", "கால்", "போன்", "కాల్", "ఫోన్", "karo", "maadi", "pannunga", "cheyyandi"}


def wants_callback(text: str) -> bool:
    """'Call me later / I'm busy / baad mein call karo / ಆಮೇಲೆ ಕರೆ ಮಾಡಿ'."""
    toks = tokens(text)
    if not toks or len(toks) > 9:
        return False
    if "busy" in toks or "व्यस्त" in toks or any(t in _BUSY_WORDS for t in toks):
        return True
    later = any(t in _LATER for t in toks)
    return later and (len(toks) <= 3 or any(t in _CALL_WORDS for t in toks))


_HELPER = {
    "son", "daughter", "wife", "husband", "brother", "sister", "father", "mother", "nephew", "niece", "friend", "neighbour", "neighbor",
    "बेटा", "बेटी", "पत्नी", "पति", "भाई", "बहन", "beta", "beti", "patni", "pati", "bhai", "behen",
    "ಮಗ", "ಮಗಳು", "ಹೆಂಡತಿ", "ಗಂಡ", "ಅಣ್ಣ", "ತಮ್ಮ", "ಅಕ್ಕ", "maga", "magalu", "hendati", "ganda", "anna", "akka",
    "மகன்", "மகள்", "மனைவி", "கணவர்", "அண்ணன்", "தம்பி", "magan", "magal", "manaivi", "kanavar",
    "కొడుకు", "కూతురు", "భార్య", "భర్త", "అన్న", "తమ్ముడు", "koduku", "kuthuru", "bharya", "bharta",
}


def helper_relation(text: str) -> str | None:
    """'My son is helping' -> 'son'. Returns the relation word that was said, if any."""
    for t in tokens(text):
        if t in _HELPER:
            return t
    return None


# "Is anyone helping you?" -> "just me" / "ನಾನು ಒಬ್ಬನೇ" / "मैं अकेला हूँ": the most natural answer is not a
# yes or a no. A word meaning "alone", or "I" + "only", means nobody is helping.
_ALONE_RAW = {
    "alone", "myself", "nobody", "akela", "akeli", "akele", "अकेला", "अकेली", "अकेले",
    "ಒಬ್ಬನೇ", "ಒಬ್ಬಳೇ", "ನಾನೊಬ್ಬನೇ", "ನಾನೊಬ್ಬಳೇ", "ನಾನೇ", "obbane", "obbale", "naane",
    "தனியாக", "தனியா", "thaniyaaga", "ఒక్కడినే", "ఒక్కదాన్నే", "ఒంటరిగా", "okkadine",
    "एकटा", "एकटी", "ekta", "ekti", "একা", "eka", "એકલો", "એકલી", "eklo", "ekli",
    "ഒറ്റയ്ക്ക്", "ottaykku", "ਇਕੱਲਾ", "ਇਕੱਲੀ", "ikalla", "ଏକା", "ଏକୁଟିଆ",
}
_SELF_RAW = {"me", "मैं", "main", "mai", "ನಾನು", "naanu", "நான்", "naan", "నేను", "nenu", "मी", "mi",
             "আমি", "ami", "હું", "hu", "ഞാൻ", "njan", "ਮੈਂ", "ମୁଁ", "mu"}
_ONLY_RAW = {"just", "only", "sirf", "सिर्फ़", "सिर्फ", "केवल", "kewal", "ही", "ಮಾತ್ರ", "maatra", "மட்டும்", "mattum",
             "మాత్రమే", "maatrame", "फक्त", "fakt", "শুধু", "shudhu", "ફક્ત", "fakt", "മാത്രം", "maathram",
             "ਸਿਰਫ਼", "ਸਿਰਫ", "କେବଳ", "kebala"}
_ALONE_SETS: tuple[set, set, set] | None = None


def says_alone(text: str) -> bool:
    """'Just me', 'I'm alone', 'ನಾನು ಒಬ್ಬನೇ', 'सिर्फ़ मैं': nobody is helping on the call."""
    global _ALONE_SETS
    if _ALONE_SETS is None:
        _ALONE_SETS = (_W(_ALONE_RAW), _W(_SELF_RAW), _W(_ONLY_RAW))
    alone, me, only = _ALONE_SETS
    toks = tokens(text)
    if not toks or len(toks) > 8 or helper_relation(text):
        return False
    return any(t in alone for t in toks) or (any(t in me for t in toks) and any(t in only for t in toks))


# ---------------------------------------------------------------- turn-taking
# Used by the barge-in / digression logic in dialogue.py. A customer can talk
# over Astra ("mm-hmm", "wait", "will you call me tomorrow?"), take the call on
# a short side conversation, and then say "yes, continue". These helpers tell
# those apart from real answers to the KYC question.

BACKCHANNEL = {
    "hmm", "hm", "hmmm", "mm", "mmm", "mhm", "mmhmm", "uh", "uhh", "um", "umm", "ah", "aha", "oh",
    "ok", "okay", "okk", "yes", "yeah", "yep", "yup", "ya", "right", "alright", "sure", "fine", "i", "see", "got", "it",
    "achha", "accha", "acha", "haan", "han", "ha", "haa", "ji", "jee", "hanji", "haanji", "theek", "thik", "hai",
    "अच्छा", "हम्म", "हूँ", "हूं", "हाँ", "हां", "हा", "जी", "ठीक", "है", "हाँजी", "हांजी",
    "ಹೂಂ", "ಹುಂ", "ಹೂ", "ಹಾ", "ಹಾಂ", "ಸರಿ", "ಓಕೆ", "ಹೌದು", "ಹೌದೌದು", "hoon", "hu", "houdu", "sari",
    "ம்ம்", "ம்", "ம்ம", "ஆமா", "ஆமாம்", "சரி", "ஓகே", "aama", "aamaa",
    "ఊ", "ఊం", "అవును", "సరే", "ఓకే", "హా", "avunu", "sare", "oo",
}


def is_backchannel(text: str) -> bool:
    """'mm-hmm / okay / haan ji / ಹೂಂ': listener feedback, not a turn of its own."""
    toks = tokens(text)
    words = BACKCHANNEL | _langs.scoped_now("backchannel")
    return 0 < len(toks) <= 4 and all(t in words for t in toks)


# Listener feedback that is NOT an explicit yes ("okay", "accha", "theek hai", "ಸರಿ"). Said straight after Astra
# answers a side question, it acknowledges the answer: it never answers the KYC question that was just replayed.
ACKNOWLEDGE = {
    "hmm", "hm", "hmmm", "mm", "mmm", "mhm", "mmhmm", "uh", "uhh", "um", "umm", "ah", "aha", "oh",
    "ok", "okay", "okk", "right", "alright", "fine", "i", "see", "got", "it",
    "achha", "accha", "acha", "theek", "thik", "hai", "अच्छा", "हम्म", "हूँ", "हूं", "ठीक", "है",
    "ಹೂಂ", "ಹುಂ", "ಹೂ", "ಸರಿ", "ಓಕೆ", "hoon", "hu", "sari",
    "ம்ம்", "ம்", "ம்ம", "சரி", "ஓகே", "ఊ", "ఊం", "సరే", "ఓకే", "sare", "oo",
}


def is_acknowledgement(text: str) -> bool:
    """'okay / accha / theek hai / ಸರಿ': heard you, but not a yes (unlike 'yes / haan / ಹೌದು')."""
    toks = tokens(text)
    return 0 < len(toks) <= 4 and all(t in ACKNOWLEDGE for t in toks)


_CONTINUE = {
    "continue", "proceed", "resume", "carry",
    "जारी", "आगे", "चलिए", "बढ़िए", "बढ़ें", "बोलिए", "कहिए", "jaari", "aage", "chaliye", "badhiye", "boliye", "kahiye",
    "ಮುಂದುವರಿಸಿ", "ಮುಂದುವರಿಸೋಣ", "ಮುಂದೆ", "ಹೇಳಿ", "munduvarisi", "munduvarisona", "munde", "heli",
    "தொடருங்கள்", "தொடரலாம்", "தொடருங்க", "சொல்லுங்கள்", "சொல்லுங்க", "thodarungal", "thodaralaam", "thodarunga", "sollunga", "sollungal",
    "కొనసాగించండి", "కొనసాగిద్దాం", "కొనసాగించు", "చెప్పండి", "konasaaginchandi", "konasaagiddaam", "cheppandi",
}
_CONTINUE_PAIRS = (("go", "on"), ("go", "ahead"), ("carry", "on"), ("move", "on"), ("lets", "go"))


def wants_continue(text: str) -> bool:
    """'Yes, let's continue / go on / aage badhiye / ಮುಂದುವರಿಸಿ': back to the KYC questions."""
    toks = tokens(text)
    if not toks or len(toks) > 8 or yes_no(text) == "no":
        return False
    s = set(toks)
    if s & {"don", "dont", "not", "never", "mat", "मत", "wait"}:   # "don't continue", "not yet"
        return False
    return bool(s & _CONTINUE) or any(a in s and b in s for a, b in _CONTINUE_PAIRS)


_Q_LEAD = {"will", "would", "are", "is", "do", "does", "did", "shall", "can", "could", "what", "why",
           "who", "whom", "whose", "how", "when", "where", "which"}
_Q_FILLERS = {"wait", "but", "and", "so", "okay", "ok", "hey", "sorry", "hello", "actually", "madam", "sir", "ji",
              "arre", "oh", "um", "uh", "hmm", "listen", "one", "sec", "second", "minute", "hold", "on", "just",
              "excuse", "me", "please", "also", "then", "अरे", "सुनिए", "suniye"}
_Q_ANY = {
    "kya", "क्या", "kyon", "kyun", "क्यों", "kab", "कब", "kaun", "कौन", "kaise", "कैसे", "kahan", "कहाँ", "कहां",
    "kitna", "kitni", "कितना", "कितनी", "kisliye", "किसलिए",
    "ಯಾಕೆ", "ಏಕೆ", "yaake", "ಯಾವಾಗ", "yaavaga", "yavaga", "ಯಾರು", "yaaru", "ಹೇಗೆ", "hege", "ಎಲ್ಲಿ", "elli", "ಎಷ್ಟು", "eshtu", "ಏನು", "enu",
    "ஏன்", "yen", "எப்போது", "eppo", "eppodhu", "யார்", "yaar", "எப்படி", "eppadi", "எங்கே", "enge", "எவ்வளவு", "evvalavu", "என்ன", "enna",
    "ఎందుకు", "enduku", "ఎప్పుడు", "eppudu", "ఎవరు", "evaru", "ఎలా", "ela", "ఎక్కడ", "ekkada", "ఎంత", "enta", "ఏమిటి", "emiti", "ఏంటి", "enti",
}
# Kannada / Tamil / Telugu yes-no questions end in -ā: ಮಾಡ್ತೀರಾ, அழைப்பீர்களா, చేస్తారా
_Q_SUFFIX = ("ಾ", "ா", "ా")
_Q_VERBS = {"karoge", "karogi", "karenge", "aaoge", "aaogi", "aayenge", "aaenge", "करोगे", "करेंगे", "आओगे", "आएंगे",
            "maadteera", "maadtira", "barteera", "bartira", "varuveengala", "pannuveengala", "azhaippeergala",
            "chestaaraa", "chestara", "vastaaraa", "vastara"}


def is_question(text: str) -> bool:
    """Does this sound like the customer asking something (rather than answering)?"""
    if "?" in (text or ""):
        return True
    toks = tokens(text)
    if not toks:
        return False
    rest = list(toks)
    while rest and rest[0] in _Q_FILLERS:
        rest.pop(0)
    if rest and rest[0] in _Q_LEAD:
        return True
    q_any = _Q_ANY | _langs.scoped_now("q_any")
    if any(t in q_any or t in _Q_VERBS for t in toks):
        return True
    last = toks[-1]
    return (_is_indic(last) and len(last) >= 4 and last.endswith(_Q_SUFFIX)
            and last not in YES and not _is_no(last))


_BOT = {"robot", "bot", "machine", "computer", "ai", "automated", "रोबोट", "मशीन", "ರೋಬೋಟ್", "ಯಂತ್ರ",
        "ரோபோ", "ரோபோட்", "இயந்திரம்", "రోబో", "రోబోట్", "యంత్రం"}
_REALNESS = {"human", "real", "person", "man", "woman", "lady", "insaan", "इंसान", "asli", "असली"}
_WHO = {"who", "kaun", "कौन", "ಯಾರು", "yaaru", "யார்", "yaar", "ఎవరు", "evaru"}
_PURPOSE = {"why", "purpose", "reason", "kyon", "kyun", "क्यों", "kisliye", "किसलिए", "maksad", "मकसद",
            "ಯಾಕೆ", "ಏಕೆ", "yaake", "ஏன்", "yen", "ఎందుకు", "enduku"}
_SAFETY = {"fraud", "scam", "fake", "genuine", "safe", "dhokha", "धोखा", "फ्रॉड", "ಮೋಸ", "mosa", "மோசடி", "mosadi", "మోసం", "mosam"}
_AGAIN = {"tomorrow", "again", "later", "next", "kal", "कल", "phir", "फिर", "dobara", "दोबारा", "baad", "बाद",
          "ನಾಳೆ", "naale", "ಮತ್ತೆ", "matte", "ಆಮೇಲೆ", "aamele", "amele",
          "நாளை", "naalai", "மீண்டும்", "meendum", "பிறகு", "piragu",
          "రేపు", "repu", "మళ్ళీ", "మళ్లీ", "malli", "తర్వాత", "tarvata"}
_COME = {"come", "visit", "aaoge", "aaogi", "aayenge", "aaenge", "आओगे", "आएंगे", "barteera", "bartira", "ಬರ್ತೀರಾ", "ಬರುತ್ತೀರಾ",
         "varuveengala", "வருவீர்களா", "வருவீங்களா", "vastaaraa", "vastara", "వస్తారా"}
_TIME = {"time", "long", "minutes", "samay", "समय", "der", "देर", "टाइम", "ಸಮಯ", "ಹೊತ್ತು", "samaya", "hottu",
         "நேரம்", "neram", "సమయం", "సేపు", "samayam", "sepu"}
_HOW_MUCH = {"how", "kitna", "kitni", "कितना", "कितनी", "ಎಷ್ಟು", "eshtu", "எவ்வளவு", "evvalavu", "ఎంత", "enta"}
_YOU = {"you", "this", "speaking", "calling", "aap", "आप", "ho", "हो", "hai", "है", "ನೀವು", "neevu",
        "நீங்கள்", "neenga", "మీరు", "meeru"}
_WAIT = {"wait", "hold", "moment", "minute", "sec", "second", "ruko", "rukiye", "रुको", "रुकिए", "ठहरो", "ठहरिए",
         "ನಿಮಿಷ", "nimisha", "ತಾಳಿ", "taali", "இருங்க", "இருங்கள்", "irunga", "நிமிடம்", "nimidam",
         "ఆగండి", "aagandi", "నిమిషం", "nimisham"}


def side_intent(text: str) -> str | None:
    """Classify an off-script remark. Returns one of:

    'identity'    who are you / are you a robot / are you a real person?
    'future_call' will you call (or come) again tomorrow?
    'purpose'     why are you calling / is this a fraud?
    'how_long'    how long will this take?
    'wait'        wait / hold on / one minute
    'question'    any other question
    None          not a side remark (probably an answer, or unclear)
    """
    toks = tokens(text)
    if not toks or len(toks) > 14:
        return None
    s = set(toks)
    q = is_question(text)
    you = bool(s & _YOU)
    if q and (s & _BOT or (s & _WHO and (you or len(toks) <= 3)) or ("you" in s or s & {"aap", "आप"}) and s & _REALNESS):
        return "identity"
    if s & _AGAIN and (s & _CALL_WORDS or s & _COME) and (q or s & _Q_VERBS):
        return "future_call"
    if s & _SAFETY or (q and s & (_PURPOSE | _langs.scoped_now("purpose"))) or ("what" in s and s & {"about", "for", "purpose"}):
        return "purpose"
    if s & _HOW_MUCH and s & _TIME:
        return "how_long"
    if s & _WAIT and len(toks) <= 6:
        return "wait"
    if q:
        return "question"
    return None


# ---------------------------------------------------------------- Marathi, Bengali, Gujarati, Malayalam, Punjabi, Odia
# Each language in server/langs/ brings its own word lists; they are merged into the
# shared sets above. Words that mean something else in another language are not
# merged: they sit in the module's SCOPED lists and count only on a call in that language.
_HINTS = {"kn": _KN_HINTS, "hi": _HI_HINTS, "ta": _TA_HINTS, "te": _TE_HINTS}
_MR_DEVA_MARKERS: set = set()
_BUSY_WORDS: set = set()
_NO_SUFFIX_ML: tuple = ()
_W = _langs.with_variants
for _m in _langs.MODULES:
    _w = _m.WORDS
    YES |= _W(_w.get("yes", ()))
    NO |= _W(_w.get("no", ()))
    HUMAN |= _W(_w.get("human", ()))
    _HUMAN_KN_PREFIX += tuple(_w.get("human_prefix", ()))
    _REPEAT |= _W(_w.get("repeat", ()))
    _LANG_WORDS[_m.CODE] = _W(_w.get("lang_name", ()))
    _LANG_PREFIX[_m.CODE] = _w["lang_prefix"]
    _HINTS[_m.CODE] = set(_w.get("hints", ()))
    for _k, _v in _w.get("loans", {}).items():
        LOANS.setdefault(_k, _v)
        LOANS.setdefault(_langs.strip_marks(_k), _v)
    _STOP |= _W(_w.get("stop", ()))
    _STOP_OK |= _W(_w.get("stop", ())) | _W(_w.get("stop_ok", ()))
    _LATER |= _W(_w.get("later", ()))
    _CALL_WORDS |= _W(_w.get("call_words", ()))
    _BUSY_WORDS |= _W(_w.get("busy_word", ()))
    _HELPER |= _W(_w.get("helper", ()))
    BACKCHANNEL |= _W(_w.get("backchannel", ()))
    _CONTINUE |= _W(_w.get("continue", ()))
    _Q_ANY |= _W(_w.get("q_any", ()))
    _Q_VERBS |= _W(_w.get("q_verbs", ()))
    _BOT |= _W(_w.get("bot", ()))
    _WHO |= _W(_w.get("who", ()))
    _PURPOSE |= _W(_w.get("purpose", ()))
    _SAFETY |= _W(_w.get("safety", ()))
    _AGAIN |= _W(_w.get("again", ()))
    _COME |= _W(_w.get("come", ()))
    _TIME |= _W(_w.get("time", ()))
    _HOW_MUCH |= _W(_w.get("how_much", ()))
    _WAIT |= _W(_w.get("wait", ()))
    _YOU |= _W(_w.get("you", ()))
    _SLOW |= _W(_w.get("slow", ()))
    _LEAD_FILLERS |= _W(_w.get("lead_fillers", ())) | _W(_w.get("yes", ())) | _W(_w.get("no", ()))
    _TRAIL_FILLERS |= _W(_w.get("trail_fillers", ()))
    _MR_DEVA_MARKERS |= set(_w.get("devanagari_markers", ()))
    for _suf in _w.get("q_suffix", ()):
        if _suf not in _Q_SUFFIX:
            _Q_SUFFIX += (_suf,)
    if _m.CODE == "ml":
        _NO_SUFFIX_ML = tuple(_w.get("no_suffix", ()))
    for _i, _name in enumerate(_m.MONTHS, start=1):
        for _n in _W([_name]):
            _MONTH_WORDS.setdefault(_n, _i)


# ---------------------------------------------------------------- data minimisation (DPDP)
_AADHAAR = re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)")
_FULL_PAN = re.compile(r"\b([A-Za-z]{5})(\d{4})([A-Za-z])\b")
_LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[\s-]?\d){8,}(?!\d)")
_SECRET_CODE = re.compile(r"\b(otp|one[- ]time password|cvv|upi pin|atm pin|mpin|pin(?!\s*code)|password|passcode)\b"
                          r"(\D{0,15}?)\d(?:[\s-]?\d){2,9}(?!\d)", re.I)


def redact(text: str) -> tuple[str, list[str]]:
    """Mask Aadhaar numbers and full PANs before anything is stored.

    Returns (safe_text, what_was_redacted). Spoken-word Aadhaar numbers (twelve
    digits said one by one) are caught too.
    """
    found: list[str] = []
    t = (text or "").translate(_INDIC_DIGITS)

    def _a(m):
        found.append("aadhaar")
        return f"XXXX XXXX {m.group(3)}"

    def _p(m):
        found.append("pan")
        return f"XXXXX{m.group(2)}X"

    def _long(m):   # card, bank account, phone: any 9+ digit number
        found.append("long number")
        d = re.sub(r"\D", "", m.group(0))
        return f"[number redacted, ends {d[-4:]}]"

    def _secret(m):   # a bank OTP, CVV, PIN or password said aloud ("pin code" is a postal code, kept)
        found.append("secret code")
        return f"{m.group(1)} [redacted]"

    t = _AADHAAR.sub(_a, t)
    t = _FULL_PAN.sub(_p, t)
    t = _LONG_NUMBER.sub(_long, t)
    t = _SECRET_CODE.sub(_secret, t)
    if "aadhaar" not in found:
        digits = digit_string(t)
        if len(digits) >= 12 and len(re.sub(r"\D", "", t)) < 12:
            found.append("aadhaar")
            t = f"[number redacted: 12+ digits spoken, ends {digits[-4:]}]"
    return (t if found else text), found
