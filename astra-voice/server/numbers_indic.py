"""Spoken number words for Hindi, Kannada, Tamil and Telugu (native script + romanised).

Why this exists: the benchmark found that "barah june unnis sau athattar"
(12 June 1978 in Hindi) failed, because Hindi numbers 32-99 are irregular words
(अठहत्तर = 78) and were missing. Hindi needs every number 1-99 listed. Kannada,
Tamil and Telugu build 21-99 from a tens word plus a unit, often fused into one
word (ಎಪ್ಪತ್ತೆಂಟು = ಎಪ್ಪತ್ತು + ಎಂಟು), so those are generated.

Exports:
  SMALL      word -> 0..99
  HUNDREDS   word -> 100..900 literal values (ಒಂಬೈನೂರು = 900, தொள்ளாயிரம் = 900)
  SCALE_100  words that multiply the preceding number by 100 (सौ, ನೂರು, వందల)
  SCALE_1000 words that mean thousand (हज़ार, ಸಾವಿರ, ஆயிரம், వెయ్యి)
  roman_key  fuzzy key so "athattar", "athhattar" and "atthattar" all match
"""

import re

# ------------------------------------------------------------------ Hindi 1-99
# number: native, romanised spellings (space separated)
_HI = """
1 एक ek|ik
2 दो |
3 तीन teen
4 चार char|chaar
5 पाँच paanch|panch|paach
6 छह chhah|chhe|che|chah
7 सात saat
8 आठ aath|aat
9 नौ nau|nao
10 दस das
11 ग्यारह gyarah|gyara|gyaarah
12 बारह barah|baarah|bara|baara
13 तेरह terah|tera
14 चौदह chaudah|chauda|chodah
15 पंद्रह pandrah|pandra|pundrah
16 सोलह solah|sola
17 सत्रह satrah|satra|sattrah
18 अठारह atharah|athara|attharah
19 उन्नीस unnis|unnees|unis|unees
20 बीस bees|bis
21 इक्कीस ikkees|ikkis|ekkis
22 बाईस baees|bais|baais
23 तेईस teis|teees|teyis
24 चौबीस chaubees|chaubis|choubis
25 पच्चीस pachees|pachchis|pachis
26 छब्बीस chhabbees|chhabbis|chabbis
27 सत्ताईस sattaees|sattais|sataees
28 अट्ठाईस atthaees|atthais|athais
29 उनतीस untees|untis
30 तीस tees
31 इकतीस iktees|iktis|ikattis
32 बत्तीस battees|battis|batis
33 तैंतीस taintees|taintis|tetis
34 चौंतीस chauntees|chauntis|chontis
35 पैंतीस paintees|paintis|pentis
36 छत्तीस chhattees|chhattis|chattis
37 सैंतीस saintees|saintis|sentis
38 अड़तीस adtees|adtis|artis|adatis
39 उनतालीस untaalees|untalis
40 चालीस chaalees|chalis
41 इकतालीस iktaalees|iktalis
42 बयालीस bayaalees|bayalis|byalis
43 तैंतालीस taintaalees|taintalis
44 चवालीस chavaalees|chavalis|chawalis
45 पैंतालीस paintaalees|paintalis
46 छियालीस chhiyaalees|chhiyalis|chiyalis
47 सैंतालीस saintaalees|saintalis
48 अड़तालीस adtaalees|adtalis|artalis
49 उनचास unchaas|unchas
50 पचास pachaas|pachas
51 इक्यावन ikyaavan|ikyavan
52 बावन baavan|bavan
53 तिरेपन tirepan|tirpan
54 चौवन chauvan|chauwan
55 पचपन pachpan
56 छप्पन chhappan|chappan
57 सत्तावन sattaavan|sattavan
58 अट्ठावन atthaavan|atthavan|athavan
59 उनसठ unsath
60 साठ saath|sath
61 इकसठ iksath
62 बासठ baasath|basath
63 तिरसठ tirsath
64 चौंसठ chaunsath|chausath
65 पैंसठ painsath
66 छियासठ chhiyaasath|chhiyasath
67 सड़सठ sadsath|sarsath
68 अड़सठ adsath|arsath
69 उनहत्तर unhattar
70 सत्तर sattar|satar
71 इकहत्तर ikhattar
72 बहत्तर bahattar
73 तिहत्तर tihattar
74 चौहत्तर chauhattar
75 पचहत्तर pachhattar|pachattar
76 छिहत्तर chhihattar|chihattar
77 सतहत्तर sathattar|satattar
78 अठहत्तर athhattar|athattar|athahattar|atthattar
79 उन्यासी unyaasi|unyasi
80 अस्सी assi
81 इक्यासी ikyaasi|ikyasi
82 बयासी bayaasi|bayasi
83 तिरासी tiraasi|tirasi
84 चौरासी chauraasi|chaurasi
85 पचासी pachaasi|pachasi
86 छियासी chhiyaasi|chhiyasi
87 सत्तासी sattaasi|sattasi
88 अट्ठासी atthaasi|atthasi
89 नवासी navaasi|navasi
90 नब्बे nabbe
91 इक्यानवे ikyaanave|ikyanve
92 बानवे baanave|banve
93 तिरानवे tiraanave|tiranve
94 चौरानवे chauraanave|chauranve
95 पचानवे pachaanave|pachanve
96 छियानवे chhiyaanave|chhiyanve
97 सत्तानवे sattaanave|sattanve
98 अट्ठानवे atthaanave|atthanve
99 निन्यानवे ninyaanave|ninyanve
"""
# Extra Hindi spellings STT engines produce.
_HI_EXTRA = {"छः": 6, "छे": 6, "पांच": 5, "पन्द्रह": 15, "शून्य": 0, "shunya": 0, "sunya": 0}

# ------------------------------------------------------------------ Kannada
_KN_UNITS = [  # value, native, roman spellings
    (0, "ಸೊನ್ನೆ", "sonne"), (1, "ಒಂದು", "ondu"), (2, "ಎರಡು", "eradu"), (3, "ಮೂರು", "mooru|muru"),
    (4, "ನಾಲ್ಕು", "naalku|nalku"), (5, "ಐದು", "aidu|ayidu"), (6, "ಆರು", "aaru|aru"),
    (7, "ಏಳು", "elu|yelu|eelu"), (8, "ಎಂಟು", "entu|yentu"), (9, "ಒಂಬತ್ತು", "ombattu|ombathu|ombhattu"),
]
_KN_TEENS = [
    (10, "ಹತ್ತು", "hattu|hathu"), (11, "ಹನ್ನೊಂದು", "hannondu"), (12, "ಹನ್ನೆರಡು", "hanneradu"),
    (13, "ಹದಿಮೂರು", "hadimooru|hadimuru"), (14, "ಹದಿನಾಲ್ಕು", "hadinaalku|hadinalku"),
    (15, "ಹದಿನೈದು", "hadinaidu"), (16, "ಹದಿನಾರು", "hadinaaru|hadinaru"), (17, "ಹದಿನೇಳು", "hadinelu"),
    (18, "ಹದಿನೆಂಟು", "hadinentu"), (19, "ಹತ್ತೊಂಬತ್ತು", "hattombattu|hattombathu"),
]
_KN_TENS = [  # every Kannada tens word ends in ತ್ತು
    (20, "ಇಪ್ಪತ್ತು", "ippattu"), (30, "ಮೂವತ್ತು", "moovattu|muvattu"), (40, "ನಲವತ್ತು", "nalavattu|nalvattu"),
    (50, "ಐವತ್ತು", "aivattu|aivathu"), (60, "ಅರವತ್ತು", "aravattu"), (70, "ಎಪ್ಪತ್ತು", "eppattu|eppathu"),
    (80, "ಎಂಬತ್ತು", "embattu|embathu"), (90, "ತೊಂಬತ್ತು", "tombattu|thombattu"),
]
_KN_HUNDREDS = {
    "ನೂರು": 100, "ನೂರ": 100, "ಇನ್ನೂರು": 200, "ಮುನ್ನೂರು": 300, "ನಾನೂರು": 400, "ಐನೂರು": 500,
    "ಆರುನೂರು": 600, "ಏಳುನೂರು": 700, "ಎಂಟುನೂರು": 800, "ಒಂಬೈನೂರು": 900, "ಒಂಬೈನೂರ": 900,
    "ಒಂಬತ್ತುನೂರು": 900, "nooru": 100, "ombainooru": 900, "ombainoora": 900, "ombhainooru": 900,
    "ennooru": 200, "innooru": 200, "ainooru": 500, "entunooru": 800,
}
_KN_THOUSAND = {"ಸಾವಿರ", "ಸಾವಿರದ", "ಸಾವಿರದ", "saavira", "saavirada", "savira", "savirada"}

# ------------------------------------------------------------------ Tamil
_TA_UNITS = [
    (0, "பூஜ்ஜியம்", "poojyam|pujyam"), (1, "ஒன்று", "onru|ondru|onnu"), (2, "இரண்டு", "irandu|rendu"),
    (3, "மூன்று", "moonru|mundru|moonu"), (4, "நான்கு", "naangu|nangu|naalu"),
    (5, "ஐந்து", "ainthu|aindhu|anju"), (6, "ஆறு", "aaru"), (7, "ஏழு", "ezhu|elu"),
    (8, "எட்டு", "ettu"), (9, "ஒன்பது", "onbathu|onbadhu|ombodhu"),
]
_TA_TEENS = [
    (10, "பத்து", "pathu|paththu"), (11, "பதினொன்று", "pathinonru|padhinonnu"),
    (12, "பன்னிரண்டு", "panniranndu|pannirendu|pannendu"), (13, "பதிமூன்று", "pathimoonru|padhimoonu"),
    (14, "பதினான்கு", "pathinaangu|padhinaalu"), (15, "பதினைந்து", "pathinainthu|padhinanju"),
    (16, "பதினாறு", "pathinaaru|padhinaaru"), (17, "பதினேழு", "pathinezhu|padhinezhu"),
    (18, "பதினெட்டு", "pathinettu|padhinettu"), (19, "பத்தொன்பது", "patthonbathu|pathonbathu"),
]
_TA_TENS = [  # combining stem (ends in த்), full word, roman stem
    (20, "இருபத்", "இருபது", "irubath"), (30, "முப்பத்", "முப்பது", "muppath"),
    (40, "நாற்பத்", "நாற்பது", "naarpath"), (50, "ஐம்பத்", "ஐம்பது", "aimbath"),
    (60, "அறுபத்", "அறுபது", "arubath"), (70, "எழுபத்", "எழுபது", "ezhubath"),
    (80, "எண்பத்", "எண்பது", "enbath"),
]
_TA_HUNDREDS = {
    "நூறு": 100, "நூற்று": 100, "இருநூறு": 200, "முந்நூறு": 300, "நானூறு": 400, "ஐநூறு": 500,
    "அறுநூறு": 600, "எழுநூறு": 700, "எண்ணூறு": 800, "தொள்ளாயிரம்": 900, "தொள்ளாயிரத்து": 900,
    "nooru": 100, "thollaayiram": 900, "thollayiram": 900, "thollaayirathu": 900, "thollayirathu": 900,
    "தொண்ணூறு": 90, "thonnooru": 90, "thonnuru": 90,
}
_TA_THOUSAND = {"ஆயிரம்", "ஆயிரத்து", "aayiram", "ayiram", "aayirathu", "ayirathu"}

# ------------------------------------------------------------------ Telugu
_TE_UNITS = [
    (0, "సున్నా", "sunna"), (1, "ఒకటి", "okati|okti"), (2, "రెండు", "rendu"), (3, "మూడు", "moodu|mudu"),
    (4, "నాలుగు", "naalugu|nalugu"), (5, "ఐదు", "aidu|ayidu"), (6, "ఆరు", "aaru"), (7, "ఏడు", "edu|yedu"),
    (8, "ఎనిమిది", "enimidi|yenimidi"), (9, "తొమ్మిది", "tommidi|thommidi"),
]
_TE_TEENS = [
    (10, "పది", "padi"), (11, "పదకొండు", "padakondu"), (12, "పన్నెండు", "pannendu"),
    (13, "పదమూడు", "padamoodu"), (14, "పద్నాలుగు", "padnaalugu|padhnalugu"), (15, "పదిహేను", "padihenu"),
    (16, "పదహారు", "padahaaru"), (17, "పదిహేడు", "padihedu"), (18, "పద్దెనిమిది", "paddenimidi"),
    (19, "పందొమ్మిది", "pandommidi"),
]
_TE_TENS = [
    (20, "ఇరవై", "iravai|iravay"), (30, "ముప్పై", "muppai|muppay"), (40, "నలభై", "nalabhai|nalabai"),
    (50, "యాభై", "yaabhai|yabai"), (60, "అరవై", "aravai"), (70, "డెబ్బై", "debbai|debbay"),
    (80, "ఎనభై", "enabhai|enabai"), (90, "తొంభై", "tombhai|thombai"),
]
_TE_HUNDREDS = {"వంద": 100, "వందా": 100, "నూరు": 100, "vanda": 100, "tommidivandalu": 900}
_TE_SCALE_100 = {"వందల", "వందలు", "vandala", "vandalu"}
_TE_THOUSAND = {"వెయ్యి", "వేల", "వేలు", "veyyi", "vela", "velu"}

# ------------------------------------------------------------------ build tables
_VOWEL_SIGN = {  # independent vowel -> vowel sign, per script
    "kn": {"ಅ": "", "ಆ": "ಾ", "ಇ": "ಿ", "ಈ": "ೀ", "ಉ": "ು", "ಎ": "ೆ", "ಏ": "ೇ", "ಐ": "ೈ", "ಒ": "ೊ", "ಓ": "ೋ"},
    "ta": {"அ": "", "ஆ": "ா", "இ": "ி", "ஈ": "ீ", "உ": "ு", "எ": "ெ", "ஏ": "ே", "ஐ": "ை", "ஒ": "ொ", "ஓ": "ோ"},
}
_VIRAMA = {"kn": "್", "ta": "்"}


def _fuse(stem_consonant: str, unit: str, script: str) -> list[str]:
    """Join a tens stem ending in a bare consonant (ಎಪ್ಪತ್ತ / இருபத) with a unit word.

    Vowel-initial units fuse into a vowel sign: ಎಪ್ಪತ್ತ + ಎಂಟು -> ಎಪ್ಪತ್ತೆಂಟು.
    Consonant-initial units are joined with and without the virama.
    """
    signs = _VOWEL_SIGN[script]
    first = unit[0]
    if first in signs:
        return [stem_consonant + signs[first] + unit[1:]]
    return [stem_consonant + unit, stem_consonant + _VIRAMA[script] + unit]


SMALL: dict[str, int] = {}
HUNDREDS: dict[str, int] = {}
SCALE_100: set[str] = {"सौ", "sau", "sou"} | _TE_SCALE_100
SCALE_1000: set[str] = {"हज़ार", "हजार", "hazaar", "hazar", "hajar", "hajaar"} | _KN_THOUSAND | _TA_THOUSAND | _TE_THOUSAND


def _add(word: str, value: int) -> None:
    if word:
        SMALL[word] = value


for _row in _HI.strip().splitlines():
    _num, _native, *_rest = _row.split(" ")
    _add(_native, int(_num))
    for _r in (" ".join(_rest)).split("|"):
        _add(_r.strip(), int(_num))
for _w, _v in _HI_EXTRA.items():
    _add(_w, _v)

for _units, _teens in ((_KN_UNITS, _KN_TEENS), (_TA_UNITS, _TA_TEENS), (_TE_UNITS, _TE_TEENS)):
    for _v, _native, _roman in _units + _teens:
        _add(_native, _v)
        for _r in _roman.split("|"):
            _add(_r, _v)

# Kannada tens and fused 21-99
for _t, _native, _roman in _KN_TENS:
    _add(_native, _t)
    for _r in _roman.split("|"):
        _add(_r, _t)
    _stem = _native[:-1]                       # ಎಪ್ಪತ್ತು -> ಎಪ್ಪತ್ತ
    _short = _native[:-2]                      # ಇಪ್ಪತ್ತು -> ಇಪ್ಪತ್  (ಇಪ್ಪತ್ಮೂರು style)
    _rstem = _roman.split("|")[0][:-1]         # eppattu -> eppatt
    for _u, _unative, _uroman in _KN_UNITS[1:]:
        for _w in _fuse(_stem, _unative, "kn"):
            _add(_w, _t + _u)
        _add(_short + _unative, _t + _u)
        for _ur in _uroman.split("|"):
            _add(_rstem + _ur, _t + _u)       # eppattentu
            _add(_rstem + "a" + _ur, _t + _u)  # ippattamooru
HUNDREDS.update(_KN_HUNDREDS)

# Tamil tens and fused 21-89 (90 is தொண்ணூறு, listed in _TA_HUNDREDS as 90)
for _t, _stem, _full, _rstem in _TA_TENS:
    _add(_full, _t)
    _add(_rstem + "u", _t)
    _add(_stem + "து", _t)                     # combining form "இருபத்து" (spoken before a unit)
    _add(_rstem + "thu", _t)
    _cons = _stem + "த"                        # இருபத் -> இருபத்த (+ ொன்று = இருபத்தொன்று)
    for _u, _unative, _uroman in _TA_UNITS[1:]:
        for _w in _fuse(_cons, _unative, "ta"):
            _add(_w, _t + _u)
        _add(_stem + "து" + _unative, _t + _u)
        for _ur in _uroman.split("|"):
            _add(_rstem + _ur, _t + _u)       # ezhubathettu
            _add(_rstem + "u" + _ur, _t + _u)
for _w, _v in _TA_HUNDREDS.items():
    (SMALL if _v < 100 else HUNDREDS)[_w] = _v

# Telugu: tens are separate words ("డెబ్బై ఎనిమిది"), handled by the tens+unit rule
TENS_EXTRA: dict[str, int] = {}
for _t, _native, _roman in _TE_TENS:
    TENS_EXTRA[_native] = _t
    for _r in _roman.split("|"):
        TENS_EXTRA[_r] = _t
HUNDREDS.update({k: v for k, v in _TE_HUNDREDS.items()})


# ------------------------------------------------------------------ fuzzy romanised lookup
def roman_key(tok: str) -> str:
    """Collapse common romanisation differences: athattar == athhattar == atthattar."""
    s = tok.lower().replace("ee", "i").replace("oo", "u").replace("w", "v").replace("h", "")
    return re.sub(r"(.)\1+", r"\1", s)


def _build_fuzzy() -> tuple[dict[str, int], set[str]]:
    table: dict[str, int] = {}
    clash: set[str] = set()
    for w, v in SMALL.items():
        if not w.isascii():
            continue
        k = roman_key(w)
        if len(k) < 3:
            continue  # too short to match fuzzily ("ek", "do")
        if k in table and table[k] != v:
            clash.add(k)
        table[k] = v
    for k in clash:
        table.pop(k, None)
    return table, clash


FUZZY_SMALL, FUZZY_CLASHES = _build_fuzzy()

# English words whose fuzzy key would otherwise look like an Indic number.
_FUZZY_STOP = {"no", "so", "is", "the", "this", "that", "tis", "tin", "nau", "panch", "sat", "edu", "padi"}


# ------------------------------------------------------------------ Marathi, Bengali, Gujarati, Malayalam, Punjabi, Odia
# Added after the fuzzy table is built, and never overriding an existing word, so the
# Hindi / Kannada / Tamil / Telugu behaviour is unchanged.
from . import langs as _langs  # noqa: E402

for _m in _langs.MODULES:
    for _w, _v in _m.NUMBERS.items():
        SMALL.setdefault(_w, _v)
    for _w, _v in _m.HUNDREDS.items():
        HUNDREDS.setdefault(_w, _v)
        HUNDREDS.setdefault(_langs.strip_marks(_w), _v)
    SCALE_100 |= _langs.with_variants(_m.SCALE_100)
    SCALE_1000 |= _langs.with_variants(_m.SCALE_1000)


def lookup_small(tok: str) -> int | None:
    scoped = _langs.scoped_now("numbers")   # e.g. Marathi "don" = 2 only on a Marathi call
    if tok in scoped:
        return scoped[tok]
    if tok in SMALL:
        return SMALL[tok]
    if tok.isascii() and tok.isalpha() and tok not in _FUZZY_STOP and len(tok) >= 4:
        return FUZZY_SMALL.get(roman_key(tok))
    return None
