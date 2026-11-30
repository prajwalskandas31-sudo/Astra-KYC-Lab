"""Rule-based understanding for Kannada, Hindi, Tamil, Telugu, English and code-mixed speech.

No model and no key needed. Everything works on the text the speech recogniser
gives back, which may be native script (ಹೌದು, हाँ), romanised (houdu, haan) or a
mix ("haan, 21 MG Road").
"""

import re

from . import numbers_indic as _ni

KN_RANGE = ("ಀ", "೿")
DEVA_RANGE = ("ऀ", "ॿ")
TA_RANGE = ("஀", "௿")
TE_RANGE = ("ఀ", "౿")
_INDIC_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯०१२३४५६७८९௦௧௨௩௪௫௬௭௮௯౦౧౨౩౪౫౬౭౮౯",
                              "0123456789012345678901234567890123456789")
_SPLIT = re.compile(r"[\s,.;:!?।|\"'()\[\]/\\\-–—]+")


def normalise(text: str) -> str:
    text = (text or "").translate(_INDIC_DIGITS).replace("‌", "").replace("‍", "")
    return text.strip().lower()


def tokens(text: str) -> list[str]:
    t = normalise(text).replace("’", "'")
    return [w.strip("'") for w in _SPLIT.split(t) if w.strip("'")]


def _in(tok: str, rng: tuple[str, str]) -> bool:
    return any(rng[0] <= c <= rng[1] for c in tok)


def _is_kn(tok: str) -> bool:
    return _in(tok, KN_RANGE)


def _is_indic(tok: str) -> bool:
    return any(_in(tok, r) for r in (KN_RANGE, DEVA_RANGE, TA_RANGE, TE_RANGE))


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
    return _in(tok, TA_RANGE) and tok.endswith(("ில்லை", "ில்ல"))


def yes_no(text: str) -> str | None:
    """'yes', 'no' or None. A negation anywhere wins ('sahi nahi', 'ಸರಿ ಇಲ್ಲ')."""
    toks = tokens(text)
    if any(_is_no(t) for t in toks):
        return "no"
    if any(t in YES for t in toks):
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
    "en": {"english", "इंग्लिश", "अंग्रेज़ी", "अंग्रेजी", "ಇಂಗ್ಲಿಷ್", "ಇಂಗ್ಲೀಷ್", "angrezi"},
    "hi": {"hindi", "हिंदी", "हिन्दी", "ಹಿಂದಿ", "ಹಿಂದಿಯಲ್ಲಿ"},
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


def detect_lang(text: str) -> str | None:
    """Best guess of the language a reply is in, or None if unsure."""
    t = normalise(text)
    counts = {
        "kn": sum(KN_RANGE[0] <= c <= KN_RANGE[1] for c in t),
        "hi": sum(DEVA_RANGE[0] <= c <= DEVA_RANGE[1] for c in t),
        "ta": sum(TA_RANGE[0] <= c <= TA_RANGE[1] for c in t),
        "te": sum(TE_RANGE[0] <= c <= TE_RANGE[1] for c in t),
    }
    best = max(counts, key=counts.get)
    if counts[best] >= 2:
        return best
    toks = tokens(t)
    hints = {"kn": _KN_HINTS, "hi": _HI_HINTS, "ta": _TA_HINTS, "te": _TE_HINTS}
    scores = {lang: sum(tok in words for tok in toks) for lang, words in hints.items()}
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
}
_STOP_OK = _STOP | {
    "call", "this", "it", "please", "now", "up", "the", "just", "i", "want", "to", "you", "can", "ji", "jee",
    "karo", "kijiye", "kar", "do", "कीजिए", "करो", "करें", "कर", "दो", "यह", "ये", "कॉल", "yeh", "ye",
    "ಕರೆ", "ಮಾಡಿ", "ಈ", "kare", "ee", "கால்", "இந்த", "inda", "ఈ", "కాల్", "చేయండి",
}


def wants_stop(text: str) -> bool:
    """'Stop the call / band karo / ನಿಲ್ಲಿಸಿ': the customer can end the call at any time.

    Every word must be a stop word or call-control filler, so an address like
    'near the bus stop' or 'don't stop' is never treated as a stop request.
    """
    toks = tokens(text)
    if not toks or len(toks) > 6 or not any(t in _STOP for t in toks):
        return False
    if toks[0] in ("end", "hang", "band") and len(toks) == 1:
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
    if "busy" in toks or "व्यस्त" in toks:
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


# ---------------------------------------------------------------- data minimisation (DPDP)
_AADHAAR = re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)")
_FULL_PAN = re.compile(r"\b([A-Za-z]{5})(\d{4})([A-Za-z])\b")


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

    t = _AADHAAR.sub(_a, t)
    t = _FULL_PAN.sub(_p, t)
    if "aadhaar" not in found:
        digits = digit_string(t)
        if len(digits) >= 12 and len(re.sub(r"\D", "", t)) < 12:
            found.append("aadhaar")
            t = f"[number redacted: 12+ digits spoken, ends {digits[-4:]}]"
    return (t if found else text), found
