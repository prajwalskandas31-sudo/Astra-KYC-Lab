"""The form helper: the customer has a numbered paper form and Astra explains it by voice.

Every incoming call starts here. Flow: greeting -> "how can I help you?" -> option 1,
fill a form, or option 2, KYC (handed to dialogue.py, with its own notice, consent and
identity checks). For a form: which form? -> "tell me a number, or say start" -> for each box: what it means, what to write, the choices, an example ->
next ... -> closing. The customer can ask by number ("number 12"), by name ("where
do I sign?"), or go through in order ("next").

Astra never collects the answers. The customer writes them on paper; an account,
card, Aadhaar or OTP number said aloud is refused, not stored and not sent to the
conversation model.

Built on dialogue.Call, so interruptions, resume, mood, "stop", "slowly", "talk to a
person" and language switching work as they do on KYC calls. One difference: silence is
normal here, because the customer is busy writing.
"""

import re
from datetime import datetime
from difflib import SequenceMatcher

from . import brain, dialogue, nlu
from . import form_prompts as fp
from .dialogue import (FALSE_BARGE_LIMIT, MAX_TEXT, STATUS_CALLBACK, STATUS_COMPLETED, STATUS_NEEDS_HUMAN,
                       STATUS_NO_ANSWER, STATUS_REFUSED, Call, _now, new_state)
from .forms import MULTI_CHOICE, rupees_in_words
from .prompts import from_clauses, free, join

MAX_WRITING_SILENCES = 6   # with the long listening window this is about two minutes
AMOUNT_KINDS = {"amount", "amount_words", "first_deposit", "income"}


def _norm(words) -> set[str]:
    return {t for w in words for t in nlu.tokens(w)}


_NEXT, _PREV, _SKIP, _START, _EXAMPLE, _LACK, _HAVE = (
    _norm(s) for s in (fp.NEXT, fp.PREV, fp.SKIP, fp.START, fp.EXAMPLE, fp.LACK, fp.HAVE))
_WANT_FORM = _norm(fp.WANT_FORM)
_WANT_KYC = {"kyc", *(w for w in fp.WANT_KYC if "_" not in w)}
_DONE_WORDS = _norm("done finished written wrote लिख लिखा likh likha".split())   # "how is it written?" is not "next"
_ALL_DONE = [{t for w in words for t in nlu.tokens(w)} for words in fp.ALL_DONE]
_KEYWORDS = [(kind, set(nlu.tokens(w.replace("_", " ")))) for kind, ws in fp.KEYWORDS.items() for w in ws]
_CALL = {"call", "phone", "कॉल", "ಕರೆ", "kare"}
_FORM_WORD = {"form", "फॉर्म", "फ़ॉर्म", "ಫಾರ್ಮ್", "ಫಾರಂ", "படிவம்", "ஃபார்ம்", "ఫారం", "ఫామ్", "ఫార్మ్"}
_LETTERS = {"ए": "a", "ಎ": "a", "ఎ": "a", "ఏ": "a", "ஏ": "a", "ay": "a", "बी": "b", "ಬಿ": "b", "బి": "b", "பி": "b", "bee": "b",
            "सी": "c", "ಸಿ": "c", "సి": "c", "சி": "c", "डी": "d", "ಡಿ": "d", "డి": "d", "டி": "d"}
_RUPEE = {"rupees", "rupee", "rs", "₹", "रुपये", "रुपए", "ರೂಪಾಯಿ", "ரூபாய்", "రూపాయలు", "rupaye", "rupayi"}
_SECRET = {"otp", "pin", "cvv", "password", "पिन", "ओटीपी", "ಒಟಿಪಿ", "ಪಿನ್"}
_FORM_TOPIC = {  # native words for what a form is about -> words in its English title
    "account": _norm("खाता ಖಾತೆ கணக்கு ఖాతా khata khaata khate kanakku".split()),
    "opening": _norm("खोलना खोलने ತೆರೆಯಲು ತೆರೆಯುವ திறக்க తెరవడానికి open new नया ಹೊಸ".split()),
    "deposit": _norm("जमा पैसे पैसा ಹಣ ಕಟ್ಟಲು ಕಟ್ಟುವ பணம் డబ్బు jama paise hana duddu panam dabbu money".split()),
    "withdrawal": _norm("निकालना निकालने ತೆಗೆಯಲು எடுக்க తీయడానికి withdraw nikalna nikalne".split()),
}

# ---------------------------------------------------------------- numbers as people say them
_HOMOPHONES = {"to": "2", "too": "2", "do": "2", "for": "4", "won": "1", "tree": "3", "free": "3", "ate": "8", "sex": "6"}
_NUMBER_FILLER = {"option", "ऑप्शन", "विकल्प", "ಆಯ್ಕೆ", "ಆಪ್ಷನ್", "விருப்பம்", "ஆப்ஷன்", "ఆప్షన్", "number", "no", "box", "field", "the", "please", "ಸಂಖ್ಯೆ", "எண்", "నంబర్", "संख्या"}
_ORDINALS = {"पहला": 1, "पहले": 1, "दूसरा": 2, "तीसरा": 3, "चौथा": 4, "pehla": 1, "doosra": 2, "dusra": 2, "teesra": 3,
             "chautha": 4, "ಮೊದಲ": 1, "ಮೊದಲನೇ": 1, "முதல்": 1, "మొదటి": 1}
_ORD_SUFFIXES = (("ನೇ", "ು"), ("ಕ್ಕೆ", "ು"), ("ாவது", "ு"), ("ో", "ు"), ("వ", "ు"), ("वां", ""), ("वाँ", ""), ("वीं", ""), ("वें", ""), ("वा", ""))
_BIG = {"thousand": 1000, "hazaar": 1000, "hazar": 1000, "हज़ार": 1000, "हजार": 1000, "ಸಾವಿರ": 1000, "ஆயிரம்": 1000, "వేలు": 1000, "వేల": 1000,
        "hundred": 100, "सौ": 100, "sau": 100, "ನೂರು": 100,
        "lakh": 100_000, "lakhs": 100_000, "लाख": 100_000, "ಲಕ್ಷ": 100_000, "லட்சம்": 100_000, "లక్ష": 100_000, "లక్షలు": 100_000,
        "laksha": 100_000}
# English number words as Indian-language speech recognisers spell them.
_ENGLISH_IN_SCRIPT = {w: str(n) for row in (
    "वन टू थ्री फोर फाइव सिक्स सेवन एट नाइन टेन", "ಒನ್ ಟೂ ತ್ರೀ ಫೋರ್ ಫೈವ್ ಸಿಕ್ಸ್ ಸೆವೆನ್ ಏಟ್ ನೈನ್ ಟೆನ್",
    "ஒன் டூ த்ரீ ஃபோர் ஃபைவ் சிக்ஸ் செவன் எய்ட் நைன் டென்", "వన్ టూ త్రీ ఫోర్ ఫైవ్ సిక్స్ సెవెన్ ఎయిట్ నైన్ టెన్",
) for n, w in enumerate(row.split(), start=1)}
_ONE_PRONOUN = {"next", "this", "that", "last", "which", "previous", "other", "another", "first"}


def _ordinal(tok: str) -> str:
    if tok in _ENGLISH_IN_SCRIPT:
        return _ENGLISH_IN_SCRIPT[tok]
    if tok in _ORDINALS:
        return str(_ORDINALS[tok])
    for suffix, vowel in _ORD_SUFFIXES:
        if tok.endswith(suffix) and len(tok) > len(suffix) + 1:
            for stem in (tok[:-len(suffix)] + vowel, tok[:-len(suffix)]):
                v = nlu._small(stem)
                if v is not None:
                    return str(v)
    return tok


def numbers(text: str) -> list[int]:
    """Numbers in what was said: '5ನೇ', 'ಐದನೇ', 'number to', '₹5,000', '2 lakh', 'twenty one'."""
    t = nlu.normalise(text).replace("₹", " ")
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    t = re.sub(r"(?<=\d)(?=[^\d\s.,])", " ", t)
    toks = [_ordinal(w) for w in nlu.tokens(t)]
    toks = [w for i, w in enumerate(toks) if not (w == "one" and i and toks[i - 1] in _ONE_PRONOUN)]
    core = [w for w in toks if w not in _NUMBER_FILLER]
    if len(core) == 1 and core[0] in _HOMOPHONES:
        return [int(_HOMOPHONES[core[0]])]
    out: list[str] = []
    for w in toks:
        size = _BIG.get(w)
        prev = out[-1] if out else ""
        if size and prev.isdigit():
            out[-1] = str(int(prev) * size)
        elif size == 100_000 and nlu._small(prev) is not None:
            out[-1] = str(nlu._small(prev) * size)
        else:
            out.append(w)
    return [int(n) for n in nlu.parse_numbers(" ".join(out)) if len(n) <= 18]


def is_private(text: str, kind: str | None = None) -> bool:
    """Was an account / Aadhaar / phone / OTP-like number said aloud? Amounts of money are fine."""
    toks = set(nlu.tokens(text))
    nums = numbers(text)
    digits = sum(len(str(n)) for n in nums) if nums else 0
    raw = len(re.sub(r"\D", "", nlu.normalise(text)))
    digits = max(digits, raw)
    if toks & _SECRET and digits >= 3:
        return True
    if digits < 6:
        return False
    money = (kind in AMOUNT_KINDS or toks & _RUPEE or toks & set(_BIG)) and len(nums) == 1 and nums[0] < 10 ** 8
    return not money


def safe_transcript(text: str, state: dict) -> tuple[str, bool]:
    """What may be stored of a customer line, given the state before the turn."""
    if is_private(text, state.get("form_kind")):
        return "[private number said aloud, not stored]", True
    return text, False


def speakable(label: str) -> str:
    """'Father / Mother name' -> 'Father or Mother name', 'Rs 500 x' -> '500 rupees'."""
    s = re.sub(r"\([^)]*\)", "", label)
    s = re.sub(r"\brs\.?\s*(\d+)\s*x?", r"\1 rupees", s, flags=re.I)
    s = re.sub(r"\bno\.?(?=\s|$)", "number", s, flags=re.I).replace("/", " or ")
    return re.sub(r"\s+", " ", s).strip(" .:") or label


def form_name(form: dict) -> str:
    """'Form 3, Account Opening': the number callers can say, then the name."""
    title = speakable(form["title"])
    if form.get("serial"):
        return f"Form {form['serial']}, {title}"
    return f"Form {form['code']}, {title}" if form.get("code") else title


_POSITION = {"first": 1, "second": 2, "third": 3, "fourth": 4, "last": -1, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4,
             **{k: v for k, v in _ORDINALS.items()}, "दूसरे": 2, "दूसरी": 2, "तीसरी": 3, "आखिरी": -1, "आख़िरी": -1,
             "ಮೊದಲ": 1, "ಮೊದಲನೇ": 1, "ಮೊದಲನೆಯ": 1, "ಮೊದಲನೆಯದು": 1, "ಮೊದಲನೇದು": 1, "ಮೊದಲನೆದು": 1,
             "ಎರಡನೆಯದು": 2, "ಎರಡನೇದು": 2, "ಎರಡನೆದು": 2, "पहला": 1, "पहली": 1, "पहले": 1, "पहलेवाला": 1,
             "दूसरा": 2, "दूसरावाला": 2, "முதல்": 1, "முதலாவது": 1, "మొదటి": 1, "మొదటిది": 1, "రెండోది": 2, "రెండవది": 2,
             "ಎರಡನೇ": 2, "ಎರಡನೆಯ": 2, "ಮೂರನೇ": 3, "ಕೊನೆಯ": -1, "இரண்டாவது": 2, "மூன்றாவது": 3, "கடைசி": -1,
             "రెండవ": 2, "రెండో": 2, "మూడవ": 3, "చివరి": -1,
             # "the second one" said as one word, and "the first"
             "ಮೊದಲ": 1, "ಮೊದಲನೇ": 1, "ಮೊದಲನೆಯ": 1, "ಮೊದಲನೇದು": 1, "ಮೊದಲನೆಯದು": 1, "ಎರಡನೇದು": 2, "ಎರಡನೆಯದು": 2,
             "ಮೂರನೇದು": 3, "ಮೂರನೆಯದು": 3, "ಕೊನೆಯದು": -1, "पहली": 1, "पहले": 1, "दूसरा": 2, "तीसरा": 3,
             "முதல்": 1, "முதலாவது": 1, "முதலாவதை": 1, "இரண்டாவதை": 2, "మొదటి": 1, "మొదటిది": 1, "రెండోది": 2,
             "రెండవది": 2, "మూడోది": 3}
LIST_ALL_UP_TO = 4   # more forms than this: ask for the number instead of reading every name
# Words in a form's name that say nothing about which form it is.
_TITLE_FILLER = {"form", "the", "of", "for", "and", "or", "a", "an", "to", "in", "application", "request", "slip", "no", "number"}


def _title_words(form: dict) -> set[str]:
    words = {w for w in nlu.tokens(speakable(form["title"])) if w not in _TITLE_FILLER and len(w) > 1}
    return words or set(nlu.tokens(form["title"]))


_SOUND = (("aa", "a"), ("ee", "i"), ("oo", "u"), ("ph", "f"), ("kh", "k"), ("gh", "k"), ("ch", "s"), ("sh", "s"),
          ("th", "t"), ("dh", "t"), ("bh", "p"), ("ck", "k"), ("x", "ks"), ("c", "k"), ("q", "k"), ("d", "t"),
          ("g", "k"), ("b", "p"), ("j", "s"), ("z", "s"), ("w", "v"), ("y", ""), ("h", ""))


def _sound(word: str) -> str:
    """A rough sound key, so an English word and the same word written in an Indian script meet:
    'deposit' and 'ಡೆಪಾಸಿಟ್' (depaasit) and 'டெபாசிட்' (tepaachit) all become 'teposit'/'tepasit'."""
    w = word.lower()
    for a, b in _SOUND:
        w = w.replace(a, b)
    out = []
    for ch in w:
        if not out or out[-1] != ch:
            out.append(ch)
    return "".join(out)


def _consonants(word: str) -> str:
    return "".join(ch for ch in _sound(word) if ch not in "aeiou")


def _close(word: str, said: set[str]) -> bool:
    """'acount' ~ 'account', 'withdrawl' ~ 'withdrawal': speech recognisers and callers misspell names.
    English loanwords transcribed in an Indian script (ಡೆಪಾಸಿಟ್, डिपॉज़िट) arrive romanised and match by sound."""
    if word in said:
        return True
    if len(word) < 4:
        return False
    if any(len(s) >= 3 and SequenceMatcher(None, word, s).ratio() >= 0.8 for s in said):
        return True
    key, bones = _sound(word), _consonants(word)
    return any(len(s) >= 3 and ((len(bones) >= 3 and _consonants(s) == bones) or
                                (len(key) >= 3 and SequenceMatcher(None, key, _sound(s)).ratio() >= 0.8)) for s in said)


def _loanwords(said: set[str]) -> set[str]:
    """Indian-script words, romanised: Sarvam writes 'cash deposit' said in Kannada as ಕ್ಯಾಶ್ ಡೆಪಾಸಿಟ್."""
    return {fp.romanise(t) for t in said if not t.isascii()}


def match_forms(forms: list[dict], text: str, need_word: bool = False, whole_name: bool = False) -> list[dict]:
    """The forms a caller means: [one] when clear, [several] when more than one fits, [] when none.

    By number ("form 3", "number 3", "ಮೂರನೇ ಫಾರ್ಮ್"; a bare "3" only when not `need_word`), by the code printed
    on the paper ("form B"), or by name ("the account opening form", also misspelt or in the caller's words).
    `need_word`: only when the caller says "form" (in the middle of a form, "3" is a box, not a form).
    `whole_name`: a name counts only if every word of it was said (switching forms mid-call)."""
    toks = [_LETTERS.get(t, t) for t in nlu.tokens(text)]
    said = set(toks)
    has_word = bool(said & _FORM_WORD)
    if need_word and not has_word:
        return []
    if has_word:   # the number must sit next to "form": "form 3", "form number 3", "3rd form"; not "box 3 of this form"
        near = []
        for i, t in enumerate(toks):
            if t in _FORM_WORD:
                near += [w for w in toks[i + 1:i + 3] if w not in ("number", "no")][:1] + toks[max(0, i - 1):i]
        # "form to fill" is not form 2: sound-alikes count only in a short reply ("form to")
        nums = numbers(" ".join(w for w in near if w not in _HOMOPHONES or len(toks) <= 3))
    else:
        nums = [] if need_word else numbers(text)
    if nums:
        hit = [f for f in forms if f.get("serial") in nums]
        if len(hit) == 1 or (hit and len(nums) == 1):
            return hit[:1]
    for i, t in enumerate(toks):   # "form B", "B form"
        if t in _FORM_WORD:
            before = [w for w in toks[max(0, i - 1):i] if w != "a"]   # "I have a form" is not form A
            for near in toks[i + 1:i + 2] + before:
                hit = [f for f in forms if f.get("code") and near == f["code"].lower()]
                if hit:
                    return hit[:1]
    if not need_word:
        coded = [f for f in forms if f.get("code") and f["code"].lower() in said and not f["code"].isdigit()]
        if len(coded) > 1:   # "a" is also an English word
            coded = [f for f in coded if f["code"] != "A"]
        if len(coded) == 1:
            return coded
    words = said | {eng for eng, native in _FORM_TOPIC.items() if said & native} | _loanwords(said)
    scored = []
    for f in forms:
        title = _title_words(f)
        hits = sum(_close(w, words) for w in title)
        if hits:
            scored.append((hits / len(title), hits, f))
    if not scored:
        return []
    scored.sort(key=lambda x: (-x[0], -x[1]))
    best = scored[0]
    if whole_name and best[0] < 1:
        return []
    return [f for sc, h, f in scored if sc >= best[0] - 0.01 and h >= best[1]]


class FormCall(Call):
    """One turn of a form-help call. `forms`: [{id, code, title, fields}] the caller may ask about."""

    def __init__(self, state, customer, business, forms, model=None):
        super().__init__(state, customer, business, None, model)
        self.forms = forms
        self.cfg_source = business
        self._private = False

    # ------------------------------------------------------------ helpers
    def F(self, key: str, value: str = "", **kw) -> dict:
        return fp.say(key, self.s["lang"], value, name=self.c["name"], business=self.business, **kw)

    @property
    def form(self) -> dict | None:
        return next((f for f in self.forms if f["id"] == self.s.get("form_id")), None)

    @property
    def field(self) -> dict | None:
        n = self.s.get("cur")
        return self.form["fields"][n - 1] if self.form and n else None

    def ask(self) -> dict:
        step = self.s["step"]
        if step == "lang_pick":
            return fp.lang_pick(self.business)
        if step == "menu":
            return self.F("menu" if self.s.get("awaiting") == "option" else "how_help")
        if step == "form_select":
            choices = [f for f in self.forms if f["id"] in (self.s.get("form_choices") or [])]
            if choices:
                return self.F("form_which", ", ".join(form_name(f) for f in choices))
            if len(self.forms) > LIST_ALL_UP_TO:
                return self.F("choose_form_many", form_name(self.forms[0]))
            return self.F("choose_form", ", ".join(form_name(f) for f in self.forms))
        if self.s.get("awaiting") == "more":
            return self.F("last_done")
        return self._describe(self.field) if self.field else self.F("how_start")

    def _replay(self, frame: dict) -> dict:
        if frame["lang"] != self.s["lang"]:
            return self.ask()
        return from_clauses(frame["clauses"][frame["cut"]:], frame["src"])

    def _log_history(self, text: str, utt: dict) -> None:
        super()._log_history("" if self._private else text, utt)

    def _finish_status(self) -> str:
        return STATUS_COMPLETED if self.s["explained"] else STATUS_NO_ANSWER

    def _unclear(self, hint: dict) -> dict:
        self.s["fails"] += 1
        if self.s["fails"] >= 3 and self.s["step"] == "form_fill":
            self.s["fails"] = 0
            return join(self.F("ask_staff"), hint)
        return join(self.L("unclear"), hint)

    # ------------------------------------------------------------ explaining a box
    def _example(self, f: dict) -> dict | None:
        if f["kind"] == "date":
            return self.F("write_this", datetime.now(brain.IST).strftime("%d %m %Y"))
        ex = fp.EXAMPLES.get(f["kind"])
        return self.F("example", ex) if ex else None

    def _describe(self, f: dict) -> dict:
        parts = [self.F("field_is", speakable(f["label"]), n=f["n"])]
        own = f.get("help") or {}      # help written for this box in the form designer, per language
        own = own.get(self.s["lang"]) or own.get("en")
        if own:
            parts.append(free(own))
        elif not (f["kind"] == "generic" and f["options"]):
            m = re.search(r"\d+", f["label"])
            parts.append(self.F(f"h_{f['kind']}", m.group() if m else ""))
        if f["options"]:
            parts += [fp.say_option(o["letter"], o["label"], self.s["lang"]) for o in f["options"]]
            parts.append(self.F("tick_many" if f["kind"] in MULTI_CHOICE else "tick_one"))
        ex = self._example(f)
        if ex:
            parts.append(ex)
        if len(self.s["explained"]) <= 4:   # after a few boxes the customer knows to say "next"
            parts.append(self.F("say_next"))
        return join(*parts)

    def _explain(self, n: int) -> tuple[dict, str]:
        s, f = self.s, self.form["fields"][n - 1]
        s.update(cur=n, awaiting=None, fails=0, form_kind=f["kind"])
        if n not in s["explained"]:
            s["explained"].append(n)
        return self._describe(f), f"Explained box {n}: {f['label']}"

    def _next(self) -> tuple[dict, str]:
        n = (self.s.get("cur") or 0) + 1
        if n > len(self.form["fields"]):
            self.s["awaiting"] = "more"
            return self.F("last_done"), "Reached the last box"
        return self._explain(n)

    def _skip(self, f: dict | None) -> tuple[dict, str]:
        if not f:
            return self._next()
        if f["n"] not in self.s["skipped"]:
            self.s["skipped"].append(f["n"])
        if f["n"] != self.s.get("cur"):
            return join(self.F("skip_ok"), self.F("take_time")), f"Box {f['n']} left blank"
        utt, note = self._next()
        return join(self.F("skip_ok"), utt), f"Box {f['n']} left blank. {note}"

    def _close(self, note: str) -> tuple[dict, str]:
        return self.end(STATUS_COMPLETED, self.F("closing"), "Form help finished"), note

    # ------------------------------------------------------------ choosing the form
    def _select(self, form: dict) -> tuple[dict, str]:
        self.s.update(form_id=form["id"], cur=None, awaiting=None, explained=[], skipped=[], form_kind=None,
                      form_choices=None, fails=0)
        self.goto("form_fill")
        return (join(self.F("form_ready", form_name(form), count=len(form["fields"])), self.F("how_start")),
                f"Customer has {form_name(form)}")

    # ------------------------------------------------------------ the opening menu
    def _options(self) -> dict:
        self.s["awaiting"] = "option"
        return self.F("menu")

    def _no_forms(self) -> tuple[dict, str]:
        """No form is uploaded for this organisation, so option 1 cannot be given: say so once and go straight on
        to what can be done (the KYC call for a known customer, else a person calls back)."""
        if self.c.get("date_of_birth"):
            utt, note = self._start_kyc()
            return join(self.F("no_forms"), utt), f"No form uploaded: went on to the KYC call. {note}"
        return (self.end(STATUS_NEEDS_HUMAN, join(self.F("no_forms"), self.L("handoff")),
                         "No form uploaded and the caller is not a known customer"),
                "No form uploaded: handed to staff")

    def _how_help(self) -> tuple[dict, str]:
        """The opening offer: the form-or-KYC menu, or straight on when there is no form to help with."""
        if self.forms:
            return self.F("how_help"), "Offered the options"
        return self._no_forms()

    def _on_menu(self, text: str, ts: set[str], cut: int | None) -> tuple[dict, str]:
        """Option 1 = form, option 2 = KYC, by number or in the customer's own words."""
        s = self.s
        form, kyc = bool(ts & _WANT_FORM), bool(ts & _WANT_KYC)
        named = self._find_form(text, need_word=True)
        if not form and not kyc:
            nums = numbers(text)
            if not nums:   # "the first one" / "ಮೊದಲನೆಯದು"
                pos = next((_POSITION[t] for t in nlu.tokens(text) if t in _POSITION), None)
                nums = [pos] if pos in (1, 2) else []
            form, kyc = nums[:1] == [1], nums[:1] == [2]
        if kyc and not form:
            return self._start_kyc()
        if form and not kyc:
            if not self.forms:   # never offer the same menu again: that sounds as if the answer was not heard
                utt, note = self._no_forms()
                return utt, f"Option 1 chosen, but no form is uploaded yet. {note}"
            # Going on after hearing that the call is recorded is the consent to form help.
            heard_notice = cut is None or cut >= self._q_from()
            s.update(consent_at=_now(), awaiting=None)
            chosen = named or (self.forms[0] if len(self.forms) == 1 else None)
            if chosen:
                utt, note = self._select(chosen)
            else:
                self.goto("form_select")
                utt, note = self.ask(), "Asked which form"
            parts = [self.F("paper_only"), utt]
            return join(*(parts if heard_notice else [self.F("recorded"), *parts])), f"Option 1: form filling. {note}"
        if s.get("awaiting") != "option":
            return self._options(), "Offered the options"
        return join(self.L("unclear"), self._options()), "Option not recognised"

    def _start_kyc(self) -> tuple[dict, str]:
        """Hand this call to the KYC flow. Its full notice, consent and identity checks all still apply."""
        if not self.c.get("date_of_birth"):
            return join(self.F("not_registered"), self._options()), "KYC not possible: caller is not a known customer"
        old = self.s
        own = old.get("own_lang")   # a Marathi customer hears the menu in Hindi but KYC in Marathi
        new = new_state(own if own and fp.form_lang(own) == old["lang"] else old["lang"])
        new.update({k: old[k] for k in ("last_say", "slow", "barge_ins", "barge_in_ok", "redactions", "lang_source") if k in old})
        self.s = new
        opening = dialogue.Call(new, self.c, self.cfg_source)
        return (join(opening.L("safety_notice"), opening.L("privacy_notice"), opening.L("consent_ask")),
                "Option 2: KYC call")

    def _find_form(self, text: str, need_word: bool = False, whole_name: bool = False) -> dict | None:
        """The one form the caller means, or None (none fits, or several do)."""
        found = match_forms(self.forms, text, need_word, whole_name)
        return found[0] if len(found) == 1 else None

    # ------------------------------------------------------------ finding a box by name
    def _find_field(self, text: str) -> dict | None:
        toks = set(nlu.tokens(text))
        best, score = None, 0
        for f in self.form["fields"]:
            label = set(nlu.tokens(speakable(f["label"])))
            sc = len(label) * 2 + 1 if label and label <= toks else 0
            for kind, words in _KEYWORDS:
                if kind == f["kind"] and words <= toks:
                    sc = max(sc, len(words) * 2)
            if sc > score:
                best, score = f, sc
        return best

    def _find_option(self, text: str) -> dict | None:
        f = self.field
        if not f or not f["options"]:
            return None
        toks = [_LETTERS.get(t, t) for t in nlu.tokens(text)]
        s = set(toks)
        for o in f["options"]:
            if set(nlu.tokens(o["label"])) <= s:
                return o
        for o in f["options"]:
            if o["letter"] in s and (len(toks) == 1 or "option" in s or (o["letter"] != "a" and len(toks) <= 5)):
                return o
        return None

    # ------------------------------------------------------------ conversation model (optional)
    def _model(self, text: str) -> tuple[dict, str] | None:
        if not self.model:
            return None
        f, form = self.field, self.form
        try:
            data = self.model.converse({
                "lang": self.s["lang"], "mode": "form",
                "step": f"form:{form['id']}:{f['n'] if f else 0}",
                "form": {"form": form_name(form), "boxes": [f"{x['n']}. {x['label']}" for x in form["fields"]],
                         "current_box": f"{f['n']}. {f['label']}" if f else None,
                         "choices": [o["label"] for o in f["options"]] if f else []},
                "history": self.s["history"], "said": text, "mood": self.s["mood"], "now": brain.now_ist(),
            })
        except Exception:   # the call carries on without the model
            data = None
        if not data or not dialogue.model_reply_allowed(self.s, data, form=True):
            self.s["model_fallbacks"] = self.s.get("model_fallbacks", 0) + 1   # for the issue archive
            return None
        self.s["model_turns"] += 1
        self._model_used = True
        intent = data["intent"]
        if intent == "continue":
            return self._next()
        if intent == "human":
            return self.end(STATUS_NEEDS_HUMAN, self.L("handoff"), "Customer asked for a person"), "Asked for a human (model)"
        if intent == "callback":
            return self._callback()
        if intent == "stop":
            return self._stop()
        if not data.get("reply"):
            return None
        self.s["fails"] = 0
        return (free(data["reply"], data.get("reply_roman") or None, data.get("reply_en") or None),
                "Answered by the conversation model")

    # ------------------------------------------------------------ ending
    def _stop(self) -> tuple[dict, str]:
        if self.s["explained"]:
            return self._close("Customer ended the call after getting help")
        return self.end(STATUS_REFUSED, self.L("stopped"), "Customer stopped the call"), "Customer said stop"

    def _callback(self) -> tuple[dict, str]:
        self.s["callback"] = True
        return self.end(STATUS_CALLBACK, self.L("callback_ok"), "Customer asked to be called later"), "Asked for a callback"

    def _silence(self, cut: int | None) -> tuple[dict, str]:
        s = self.s
        if cut is not None:
            s["turn_kind"] = "noise"
            s["false_barge_ins"] += 1
            if s["false_barge_ins"] >= FALSE_BARGE_LIMIT:
                s["barge_in_ok"] = False
            return self._again(cut), "Background noise interrupted Astra; continued"
        s["silences"] += 1
        writing = s["step"] == "form_fill" and s.get("cur")
        if s["silences"] >= (MAX_WRITING_SILENCES if writing else 3):
            return self.end(self._finish_status(), self.L("no_answer_end"), "The line went quiet"), "Silence"
        if s["silences"] % 2 == 0:
            return self.L("still_there"), "Silence; asked if the customer is still there"
        if writing:
            return self.F("take_time"), "Quiet: the customer is probably writing"
        return join(self.L("sorry_hear"), self.ask()), "Silence"

    # ------------------------------------------------------------ turn
    def _turn(self, text: str, confidence: float | None, silence: bool, cut: int | None) -> tuple[dict, str]:
        s = self.s
        s["turn_kind"] = "form"
        text = (text or "")[:MAX_TEXT]
        if s["ended"]:
            return self.L("thanks"), "Call already ended"
        if cut is not None:
            s["barge_ins"] += 1
        if s["step"] == "lang_pick":
            return self._on_lang_pick(text, silence)
        if silence or not text.strip():
            return self._silence(cut)
        s["silences"] = s["false_barge_ins"] = 0

        if is_private(text, s.get("form_kind")):
            self._private = True
            return join(self.F("private"), self.F("take_time") if s.get("cur") else self.ask()), "Private number said aloud; refused"

        toks = nlu.tokens(text)
        ts = set(toks)
        side = nlu.side_intent(text)
        self._note_mood(brain.mood(text))
        job_title = s.get("form_kind") == "occupation" and not ts & nlu._HUMAN_VERBS   # "I am a manager"
        if nlu.wants_human(text) and side != "identity" and not job_title:
            return self.end(STATUS_NEEDS_HUMAN, self.L("handoff"), "Customer asked for a person"), "Asked for a human"
        if nlu.wants_stop(text):
            return self._stop()
        if s.get("consent_on_reply") and not s.get("consent_at"):
            # a call staff started for form help: answering after "this call is recorded" is the consent to go on
            s.update(consent_at=_now(), consent_on_reply=False)
        go_next = self._says_next(text, ts)
        if nlu.wants_callback(text) and not go_next:
            return self._callback()
        if nlu.wants_slower(text):
            s["slow"] = True
            return join(self.L("slower_ok"), self._again(cut)), "Asked to speak slowly"
        req = nlu.requested_lang(text)
        if req:
            s["lang"] = fp.form_lang(req)
            return join(self.L("lang_switched"), self._again(cut)), f"Asked to switch to {req}"

        prefix = None
        heard = nlu.detect_lang(text, s["lang"])
        # The form is in English, so English words are not a request to switch to English.
        if heard and heard != "en" and fp.form_lang(heard) != s["lang"] and fp.form_lang(heard) != "en":
            s["lang"] = fp.form_lang(heard)
            prefix = self.L("lang_switched")

        if cut is not None and nlu.is_backchannel(text):
            s["turn_kind"] = "backchannel"
            utt, note = self._again(cut), "Backchannel while Astra was speaking; continued"
        elif s["step"] != "menu" and ts & _WANT_KYC and not (s["step"] == "form_select" and self._find_form(text)):
            utt, note = self._start_kyc() if self.c.get("date_of_birth") else (
                join(self.F("not_registered"), self._short_prompt()), "KYC not possible: caller is not a known customer")
        else:
            utt, note = self._common(text, ts, side, cut) or (
                self._on_menu(text, ts, cut) if s["step"] == "menu" else
                self._on_select(text) if s["step"] == "form_select" else self._on_fill(text, toks, ts, side, go_next))
        return (join(prefix, utt) if prefix else utt), note

    def _on_lang_pick(self, text: str, silence: bool) -> tuple[dict, str]:
        """First turn of an incoming call: the caller names a language, or simply talks in one.
        Two silences or two unclear answers: go on in the call's starting language (the menu says how to switch)."""
        s = self.s
        if silence or not text.strip():
            s["silences"] += 1
            if s["silences"] >= 2:
                return self._picked(s["lang"], text, "No language chosen")
            return fp.lang_pick(self.business), "Silence; asked again which language"
        if is_private(text):
            self._private = True
        if nlu.wants_stop(text):
            return self._stop()
        if nlu.wants_human(text):
            return self.end(STATUS_NEEDS_HUMAN, self.L("handoff"), "Customer asked for a person"), "Asked for a human"
        lang = nlu.requested_lang(text) or nlu.detect_lang(text, None)
        if lang:
            return self._picked(fp.form_lang(lang), text, f"Caller chose {lang}")
        s["fails"] += 1
        if s["fails"] >= 2:
            return self._picked(s["lang"], text, "Language not recognised")
        return fp.lang_pick(self.business), "Language not recognised; asked again"

    def _picked(self, lang: str, text: str, note: str) -> tuple[dict, str]:
        s = self.s
        s.update(lang=lang, step="menu", fails=0, silences=0, lang_source=f"{note}; call went on in {lang}")
        ts = set(nlu.tokens(text))
        if ts & _WANT_FORM or ts & _WANT_KYC:   # "Hindi, form bharna hai": the language and the request together
            utt, more = self._on_menu(text, ts, None)
            return join(self.F("recorded"), utt), f"{note}. {more}"
        utt, more = self._how_help()
        return join(self.F("recorded"), utt), note if more == "Offered the options" else f"{note}. {more}"

    def _says_next(self, text: str, ts: set[str]) -> bool:
        if ts & _CALL or nlu.yes_no(text) == "no":
            return False
        if {"ho", "gaya"} <= ts or {"हो", "गया"} <= ts:
            return True
        hit = ts & _NEXT
        return bool(hit) and not (hit <= _DONE_WORDS and nlu.is_question(text))

    def _common(self, text: str, ts: set[str], side: str | None, cut: int | None) -> tuple[dict, str] | None:
        """Things people say at any point. None = it is about the form."""
        if side == "identity":
            return join(self.L("side_identity"), self._short_prompt()), "Asked who is calling"
        if ts & nlu._SAFETY or self._mood == "worried":
            return join(self.F("safe"), self._short_prompt()), "Worried about safety"
        if brain.topic(text) == "how_are_you":
            return join(self.L("kb_how_are_you"), self._short_prompt()), "Pleasantry"
        return None

    def _short_prompt(self) -> dict:
        return self.F("take_time") if self.s.get("cur") else self.ask()

    def _on_select(self, text: str) -> tuple[dict, str]:
        s = self.s
        choices = [f for f in self.forms if f["id"] in (s.get("form_choices") or [])]
        if not choices and 1 < len(self.forms) <= LIST_ALL_UP_TO:
            choices = list(self.forms)   # Astra read out every form: "the second one" means the second she said
        if choices:   # Astra asked "Form 2, Cash Deposit, or Form 5, Cash Withdrawal?"
            pos = next((_POSITION[t] for t in nlu.tokens(text) if t in _POSITION), None)   # "the second one"
            picked = [choices[pos if pos < 0 else pos - 1]] if pos and abs(pos) <= len(choices) else match_forms(choices, text)
            if len(picked) != 1:
                nums = numbers(text)   # "the second one"
                if len(nums) == 1 and 1 <= nums[0] <= len(choices) and not any(f.get("serial") == nums[0] for f in self.forms):
                    picked = [choices[nums[0] - 1]]
            if len(picked) == 1:
                return self._select(picked[0])
        found = match_forms(self.forms, text)
        if len(found) == 1:
            return self._select(found[0])
        if len(found) > 1:
            s["form_choices"] = [f["id"] for f in found[:4]]
            return self.ask(), f"{len(found)} forms fit; asked which: {', '.join(form_name(f) for f in found[:4])}"
        s["fails"] += 1
        s["form_choices"] = None
        if s["fails"] >= 2:
            return join(self.F("form_not_found"), self.ask()), "Form not recognised"
        return join(self.L("unclear"), self.ask()), "Form not recognised"

    def _on_fill(self, text: str, toks: list[str], ts: set[str], side: str | None, go_next: bool) -> tuple[dict, str]:
        s, count = self.s, len(self.form["fields"])
        other = self._find_form(text, need_word=True, whole_name=True)
        if other and other["id"] != s["form_id"]:
            return self._select(other)
        if any(words <= ts for words in _ALL_DONE) and nlu.yes_no(text) != "no":
            return self._close("Customer finished the form")
        waiting = side == "wait" and "second one" not in " ".join(toks) and ts - {"second", "number", "box", "the"}   # "one second" waits, "second" is box 2
        if waiting:
            return self.F("take_time"), "Customer asked Astra to wait"
        if self._mood == "confused":
            if s.get("cur"):
                return self._describe(self.field), f"Confused; explained box {s['cur']} again"
            return self.F("how_start"), "Confused; explained how to ask"

        nums = numbers(text)
        in_range = [n for n in nums if 1 <= n <= count]
        money = bool(nums) and (ts & _RUPEE or (s.get("form_kind") in AMOUNT_KINDS and nums[-1] > count))
        if money and len(nums) == 1 and 0 < nums[0] < 10 ** 9:
            digits = str(nums[0]) if s.get("form_kind") in AMOUNT_KINDS - {"amount_words"} else None
            return self.F("write_this", digits or rupees_in_words(nums[0])), "Told how to write the amount"
        if in_range:
            # "no, not 5, 6" -> the last one; "5 and 6" -> the first one, then "next"
            return self._explain(in_range[-1] if nlu.yes_no(text) == "no" else in_range[0])
        if nums:
            return self.F("not_on_form", count=count), f"No box {nums[0]} on this form"

        found = self._find_field(text)
        negative = bool(ts & _LACK) or nlu.yes_no(text) == "no"
        if ts & _SKIP or (negative and (ts & _HAVE or found) and len(toks) > 1):
            return self._skip(found or self.field)
        if ts & _PREV:
            return self._explain(max(1, (s.get("cur") or 1) - 1))
        if go_next:
            return self._next()
        option = self._find_option(text)
        if option:
            utt = fp.say_option(option["letter"], option["label"], s["lang"])
            return join(utt, self.F("take_time")), f"Explained choice {option['letter']}: {option['label']}"
        if ts & _START:
            return self._explain(1)
        if ts & _EXAMPLE and self.field:
            ex = self._example(self.field)
            return (ex or self._describe(self.field)), "Gave an example"
        if found:
            return self._explain(found["n"])

        yn = nlu.yes_no(text)
        if s.get("awaiting") == "more" and (yn == "no" or brain.topic(text) == "thanks"):
            return self._close("No more help needed")
        if yn == "no" or (yn == "yes" and s.get("awaiting") == "more"):
            return self.F("which_number"), "Asked for a box number"
        if yn == "yes" or nlu.is_backchannel(text) or brain.topic(text) == "thanks":
            if not s.get("cur"):
                return self._explain(1)
            return self.F("take_time"), "Acknowledged"
        if nlu.wants_repeat(text) and s["repeats"] < 3:
            s["repeats"] += 1
            return self.ask(), "Asked to repeat"
        s["repeats"] = 0
        answer = self._model(text) if len(toks) >= 2 else None
        if answer:
            return answer
        if side:
            s["fails"] = 0
            return self.F("ask_staff"), "Question outside the form"
        return self._unclear(self.F("which_number")), "Unclear"


def start(customer: dict, business, forms: list[dict], ask_lang: bool = False,
          pick_form: bool = False) -> tuple[dict, dict]:
    """`ask_lang`: open with "which language?" (incoming phone calls, where nobody chose a language beforehand).
    `pick_form`: staff called this customer *for* form help, so skip the "form or KYC?" menu and go straight to
    "which form do you have?" (or, with a single form, straight into it)."""
    state = new_state(fp.form_lang(customer.get("language")))
    state.update(flow="form", step="lang_pick" if ask_lang else "menu", own_lang=customer.get("language"), form_id=None,
                 cur=None, explained=[], skipped=[], awaiting=None, form_kind=None, turn_kind="form")
    if customer.get("lang_source"):
        state["lang_source"] = customer["lang_source"]
    call = FormCall(state, customer, business, forms)
    if ask_lang:
        utt = fp.lang_pick(call.business)
    elif pick_form and forms:
        state["consent_on_reply"] = True
        if len(forms) == 1:
            first, _ = call._select(forms[0])
        else:
            call.goto("form_select")
            first = call.ask()
        utt = join(call.F("greeting" if customer.get("name") else "greeting_guest"), call.F("recorded"),
                   call.F("call_for_form"), first)
    else:
        offer, _ = call._how_help()
        utt = join(call.F("greeting" if customer.get("name") else "greeting_guest"), call.F("recorded"), offer)
        state = call.s   # with no form to help with, the call may already have moved on to the KYC flow
    call.remember(utt)
    return state, utt


def handle(state: dict, customer: dict, business, forms: list[dict], text: str, confidence: float | None = None,
           silence: bool = False, interrupted_at: int | None = None, model=None) -> tuple[dict, dict, str]:
    call = FormCall(state, customer, business, forms, model)
    utt, note = call.handle(text, confidence, silence, interrupted_at)
    return call.s, utt, note


def progress(state: dict) -> dict:
    """What the call screen and the record show about the form."""
    return {k: state.get(k) for k in ("form_id", "cur", "explained", "skipped")}
