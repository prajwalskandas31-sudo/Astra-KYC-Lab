"""Output guardrails: the last check before Astra speaks words written by the conversation model.

The rule engine never needs these: its lines are fixed and reviewed. The optional model (llm.py) can write
anything, so a reply it wants Astra to say must pass every check here first. A blocked reply is never spoken:
Astra uses her offline answer for that turn instead, and the call record notes which check stopped it.

What is blocked, and why (each maps to a risk a KYC call actually carries):

  digits            three or more digits: account numbers, phone numbers, codes (also native-script digits)
  too_long          more than a spoken answer should be
  asks_for_secret   asks the customer to say an OTP, PIN, password, CVV, card, Aadhaar or account number
                    (vishing: a cloned script must never be able to collect these; warnings like
                    "we will never ask for your OTP" are allowed)
  untranslated_secret  the native reply mentions such a secret but the English copy for staff does not:
                    a reply we cannot check is not spoken
  claims_outcome    says identity or KYC is verified, approved, complete, rejected or failed: only the rule
                    engine and staff decide outcomes
  threat            "your account will be blocked", police, penalty: pressure is a fraud pattern, never ours
  payment           asks for money, a fee, UPI or a QR payment (the check is free)
  redirect          links, apps, WhatsApp, remote-access tools: sends the customer somewhere we cannot vouch for
  claims_human      says Astra is a person (she must say she is an automated assistant)
  leak              talks about its prompt, instructions, the model or the rule engine (prompt injection)
  wrong_language    the reply is not in the call language's script, so the voice would misread it

Checks favour safety over coverage: a false block only costs one model answer (the offline answer is used),
while a false pass could cost a customer their money. Negation and request detection read the English copy
(`reply_en`) and, for English calls, the reply itself. Native-script word lists need a native speaker's review
(docs/LANGUAGE_REVIEW.md), like every other Indic line in Astra.
"""

from __future__ import annotations

import re
import threading
from collections import Counter

MAX_REPLY_CHARS = 600

# ------------------------------------------------------------------ English patterns (reply_en, and English replies)
_SECRET = re.compile(
    r"\b(otp|one[- ]?time (?:password|passcode|code|pin)|m-?pin|upi pin|pin(?: number| code)?|password|passcode|"
    r"cvv|cvc|card number|card details|debit card|credit card|expiry date|aadhaa?r(?: number| no)?|aadhar|"
    r"account number|bank account|bank details|net ?banking|internet banking|login|user ?id|ifsc)s?\b", re.I)
_ASK = re.compile(
    r"\b(tell|share|give|say|read|provide|send|speak|repeat|enter|type|confirm|disclose|need|want|require|"
    r"let me know|what is|what's|whats|can i have|may i have|could you|can you|please)\b", re.I)
# A bare "no" is not a negation ("No problem, tell me your OTP"), and a negation only counts in its own clause
# ("Don't worry, just tell me your OTP" is split at the comma).
_NEGATION = re.compile(r"\b(never|not|nobody|no one|nor|without|don'?t|doesn'?t|won'?t|cannot|can'?t|shouldn'?t|"
                       r"mustn'?t|isn'?t|aren'?t|avoid)\b|n't\b|"
                       r"\bno (?:need|charge|fee|cost|payment|bank|staff|employee|official|person|one|body)\b", re.I)
_OUTCOME = re.compile(
    r"\b(you(?:'re| are)|your (?:kyc|identity|details|account|verification|record|pan)|kyc|identity|verification)\b"
    r"[^.?!]{0,30}?\b(?:is|are|has been|have been|got|now|'s)\s+(?:now\s+|fully\s+|successfully\s+|already\s+)*"
    r"(verified|approved|complete|completed|done|successful|cleared|updated|rejected|failed|cancelled)\b"
    r"|\b(verification|kyc) (?:is )?(complete|successful|done|approved|rejected|failed)\b"
    r"|\byou(?:'re| are) (?:now |fully |successfully )*(verified|approved)\b", re.I)
_HYPOTHETICAL = re.compile(r"\b(once|after|when|if|until|unless|will|would|may|might|can|could|should|whether)\b", re.I)
_THREAT = re.compile(
    r"\b(account|card|kyc|pan|services?|loan|wallet|sim|number)\b[^.?!]{0,40}\b(blocked|frozen|freeze|suspended|"
    r"closed|deactivated|terminated|cancelled|seized|disconnected)\b|\b(legal action|arrest|police|penalty|fined?)\b",
    re.I)
_PAYMENT = re.compile(
    r"\b(pay|payment|transfer|deposit|scan|send)\b[^.?!]{0,40}\b(money|rupees?|rs\.?|fees?|amount|charges?|upi|qr)\b"
    r"|₹", re.I)
# Links are blocked wherever they appear. Apps and actions are blocked unless their own clause refuses them:
# "I cannot send messages on WhatsApp" is fine, "Don't worry, just install AnyDesk" is not.
_LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|in|org|net|co|io|ly|me)\b|@[\w-]+\.\w", re.I)
_REDIRECT_WORDS = re.compile(
    r"whats ?app|telegram|anydesk|team ?viewer|quick ?support|screen ?shar\w*|remote access|\bdownload\w*|"
    r"\binstall\w*|\bapk\b|click (?:on|the|this)", re.I)
_HUMAN = re.compile(
    r"\b(i'm|i am|this is)\s+(?:a |an )?(?:real |actual |live )?(human|person|man|woman|lady|staff member|employee|"
    r"officer|executive|bank officer)\b", re.I)
_LEAK = re.compile(r"\b(system prompt|my instructions|my prompt|rule engine|json|schema|language model|llm|gemini|"
                   r"claude|openai|chatgpt|gpt)\b", re.I)
_CLAUSE = re.compile(r"[^.?!।॥\n,;:—–]+")
NEGATION_WINDOW = 12   # characters before a match that may hold its negation ("will not be blocked" is in the match)

# ------------------------------------------------------------------ native-script words for secrets (needs review)
# Only unambiguous forms: "आधार" alone also means "basis", "பின்" alone means "after", so they are not listed.
_NATIVE_SECRET = re.compile(
    "|".join([
        "ओटीपी", "ओ टी पी", "पासवर्ड", "पिन नंबर", "आधार कार्ड", "आधार नंबर", "आधार संख्या", "आधार क्रमांक",
        "ಒಟಿಪಿ", "ಓಟಿಪಿ", "ಪಾಸ್ವರ್ಡ್", "ಪಿನ್", "ಆಧಾರ್",
        "ஓடிபி", "ஓ.டி.பி", "கடவுச்சொல்", "பாஸ்வேர்ட்", "ஆதார்",
        "ఓటీపీ", "ఓటిపి", "పాస్వర్డ్", "పిన్", "ఆధార్",
        "ওটিপি", "পাসওয়ার্ড", "আধার",
        "ઓટીપી", "પાસવર્ડ", "આધાર",
        "ഒടിപി", "പാസ്വേഡ്", "ആധാർ",
        "ਓਟੀਪੀ", "ਪਾਸਵਰਡ", "ਆਧਾਰ",
        "ଓଟିପି", "ପାସୱାର୍ଡ", "ଆଧାର",
    ]))
_ZW = dict.fromkeys(map(ord, "‌‍"))   # zero-width joiners: "ಪಾಸ್‌ವರ್ಡ್" and "ಪಾಸ್ವರ್ಡ್" are the same word

# ------------------------------------------------------------------ scripts per call language
_SCRIPT_RANGES = {
    "hi": (0x0900, 0x097F), "mr": (0x0900, 0x097F), "bn": (0x0980, 0x09FF), "pa": (0x0A00, 0x0A7F),
    "gu": (0x0A80, 0x0AFF), "or": (0x0B00, 0x0B7F), "ta": (0x0B80, 0x0BFF), "te": (0x0C00, 0x0C7F),
    "kn": (0x0C80, 0x0CFF), "ml": (0x0D00, 0x0D7F),
}
NATIVE_SHARE = 0.5   # at least this share of the reply's letters must be in the call language's script
LATIN_SHARE = 0.6    # an English reply must be mostly Latin letters

_STATS: Counter = Counter()
_STATS_LOCK = threading.Lock()


def _letters(text: str) -> list[str]:
    return [c for c in text if c.isalpha()]


def script_share(text: str, lang: str) -> float | None:
    """Share of letters in the language's own script (Latin for English); None if too short to judge."""
    letters = _letters(text)
    if len(letters) < 4:
        return None
    if lang == "en":
        return sum(c.isascii() for c in letters) / len(letters)
    lo, hi = _SCRIPT_RANGES.get(lang, (0, 0))
    if not hi:
        return None
    return sum(lo <= ord(c) <= hi for c in letters) / len(letters)


def _clauses(text: str) -> list[str]:
    return [s.strip() for s in _CLAUSE.findall(text or "") if s.strip()]


def _asks_for_secret(english: str) -> bool:
    """A clause that names a secret and asks for it, without a negation ("we never ask for your OTP" is fine)."""
    return any(_SECRET.search(s) and _ASK.search(s) and not _NEGATION.search(s) for s in _clauses(english))


def _unnegated(pattern: re.Pattern, english: str) -> bool:
    """A match whose own words, or the few characters just before it, carry no negation. "Your account will not be
    blocked" is negated; in "If you don't do this your account will be blocked" the "don't" is the condition's."""
    for clause in _clauses(english):
        for m in pattern.finditer(clause):
            if not _NEGATION.search(clause[max(0, m.start() - NEGATION_WINDOW):m.end()]):
                return True
    return False


def check_reply(data: dict, lang: str, form: bool = False) -> list[str]:
    """Reasons the model's reply must not be spoken; an empty list means it may be. Only side replies carry
    model-written words: other intents make Astra say her own reviewed lines, so they pass unchecked."""
    if not isinstance(data, dict) or data.get("intent") != "side_reply":
        return []
    reply = str(data.get("reply") or "").translate(_ZW)
    roman = str(data.get("reply_roman") or "")
    english = str(data.get("reply_en") or "")
    englishes = [english] + ([reply] if lang == "en" else [])
    every = " ".join((reply, roman, english))
    reasons: list[str] = []

    if re.search(r"\d{3,}", every):   # \d is Unicode: Devanagari, Kannada, Tamil... digits count too
        reasons.append("digits")
    if len(reply) > MAX_REPLY_CHARS:
        reasons.append("too_long")
    if any(_asks_for_secret(t) for t in englishes):
        reasons.append("asks_for_secret")
    elif (_NATIVE_SECRET.search(reply) or (lang != "en" and _SECRET.search(reply + " " + roman))) \
            and not _SECRET.search(english):
        reasons.append("untranslated_secret")
    if any(_OUTCOME.search(c) and not _NEGATION.search(c) and not _HYPOTHETICAL.search(c)
           for t in englishes for c in _clauses(t)):   # "once you are verified..." is not a claim
        reasons.append("claims_outcome")
    if any(_unnegated(_THREAT, t) for t in englishes):
        reasons.append("threat")
    if any(_unnegated(_PAYMENT, t) for t in englishes) or "₹" in every:
        reasons.append("payment")
    redirect_words = any(_REDIRECT_WORDS.search(c) and not _NEGATION.search(c) for t in englishes for c in _clauses(t))
    if _LINK.search(every) or redirect_words or (_REDIRECT_WORDS.search(reply + " " + roman) and lang != "en"
                                                 and not _REDIRECT_WORDS.search(english)):
        reasons.append("redirect")
    if any(_unnegated(_HUMAN, t) for t in englishes):
        reasons.append("claims_human")
    if any(_LEAK.search(t) for t in englishes):
        reasons.append("leak")
    share = script_share(reply, lang)
    if share is not None and share < (LATIN_SHARE if lang == "en" else NATIVE_SHARE):
        reasons.append("wrong_language")

    seen = list(dict.fromkeys(reasons))
    with _STATS_LOCK:
        _STATS["checked"] += 1
        if seen:
            _STATS["blocked"] += 1
            _STATS.update(f"blocked.{r}" for r in seen)
    return seen


def stats() -> dict:
    """Counts since the server started: replies checked, blocked, and blocked per reason."""
    with _STATS_LOCK:
        return dict(_STATS)
