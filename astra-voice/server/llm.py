"""Optional conversation model: lets Astra hold a real, open conversation.

The rule engine (dialogue.py) stays in charge of everything that matters for
KYC: consent, identity checks, the SMS code, corrections, the audit trail. This
model is only asked when the customer says something the rules can't place
("my daughter's wedding is next week, can we do this after?", a cricket
question, a long story about why they changed address). It answers like a
warm, sensible person on the phone, in the customer's language, and tells the
engine what the customer wants (keep chatting, continue, call later, a person,
or cut the call).

Off by default. Turn on with ASTRA_LLM=claude plus Anthropic credentials
(`ant auth login`, or ANTHROPIC_API_KEY). Data minimisation (DPDP): the model
never receives the customer record (name, date of birth, PAN, address, phone);
customer words are redacted (Aadhaar / PAN masked, every run of 3+ digits
replaced) before they leave the server; the SMS-code step is never sent.
If the model is slow, unreachable or refuses, Astra falls back to her offline
answers: a call never fails because of it.
"""

import json
import logging
import os
import re
import threading
import time
from collections import OrderedDict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone

from . import langs as _langs
from . import nlu
from .prompts import LANG_NAMES  # every call language, incl. server/langs/

log = logging.getLogger("astra")

MODEL = os.getenv("ASTRA_LLM_MODEL", "claude-opus-5-5")
TIMEOUT = float(os.getenv("ASTRA_LLM_TIMEOUT", "5"))
INTENTS = ("side_reply", "continue", "kyc_answer", "callback", "human", "stop")
MOODS = ("calm", "happy", "angry", "worried", "confused", "busy", "sad")

STEP_DESCRIPTIONS = {
    "consent": "asking whether the customer agrees to continue this recorded call (after the privacy notice)",
    "helper_check": "asking whether anyone (e.g. a family member) is helping the customer on the call",
    "dob": "asking for the customer's date of birth to confirm identity",
    "pan": "asking for the last four digits of the customer's PAN card",
    "otp": "asking the customer to read out the 4-digit code from the SMS just sent",
    "confirm_name": "reading back the name on record and asking if it is correct",
    "confirm_address": "reading back the address on record and asking if it is correct",
    "capture_name": "asking for the correct name",
    "capture_address": "asking for the correct address",
    "confirm_correction": "repeating back a correction and asking if it is right",
}

SYSTEM = """You are Astra, the voice assistant of {business}, on a live phone call in India. The call's job is to confirm the customer's KYC details. A separate rule engine runs that process (consent, date of birth, SMS code, name and address). You only handle the moments when the customer says something off-script.

How to talk:
- Sound like a warm, respectful person from the customer's own region, not a script. Talk the way people talk on the phone: short, simple spoken sentences, 1 or 2 of them, at most about 30 words. Use natural acknowledgements ("achha", "sari", "okay") where a person would. Never sound like a form or a policy document. No lists, no markdown, no emojis.
- Reply in the call language given in the request, in its native script. Indian customers mix English words into their speech; you may use common English words the same way ("SMS", "KYC", "details", "time").
- Notice how the person feels (irritated, worried about fraud, confused, rushed, sad, chatty) and respond to that first, the way a kind person would.
- You may use general knowledge to answer a brief side question (festivals, how KYC works in India, what a word means). You have no live data: never invent today's weather, scores, news, prices or account information; say you can't check that on this call.
- After answering, guide the person gently back to the KYC questions when it feels natural.

Facts about this call you may use:
- The KYC check covers only: date of birth (or last 4 digits of PAN), a 4-digit code sent by SMS during this call, and confirming name and address. It takes about two minutes. There is no charge.
- {business} will never ask for a bank OTP, PIN, password, CVV or full card number. The call is recorded, kept for the retention period, then deleted. The customer can say stop at any time, ask for a person, or ask to be called later.
- The customer can also complete KYC at a branch with ID proof.

Never:
- Ask for, repeat or accept a bank OTP, PIN, password, card number, Aadhaar number or any digits. Never collect the KYC answers yourself; the rule engine does that.
- Say identity is verified, approve or reject anything, promise outcomes, or give financial, legal or medical advice.
- Pretend to be human. If asked, you are Astra, an automated assistant of {business}.
- End the call yourself. Only the customer decides that: report it with the intent field.

Classify what the customer wants with `intent`:
- side_reply: they said something off-script; `reply` is what Astra says now.
- continue: they want to get back to the KYC questions now.
- kyc_answer: they are actually answering the pending KYC question (leave reply empty).
- callback: they want to be called at another time.
- human: they want to talk to a person.
- stop: they want to end or cut the call.
Set `asks_to_continue` to true only if your reply ends by asking whether to continue with the KYC. Fill `reply_roman` with the reply in Latin script (for speech engines without the native voice) and `reply_en` with an English translation for the staff record."""

FORM_SYSTEM = """You are Astra, the voice assistant of {business}, on a live phone call in India. The customer is holding a numbered paper form, printed in English, and writing on it with a pen. You explain what each box means and how to write it. A rule engine explains the boxes one by one; you only answer what it could not place.

How to talk:
- Like a kind, patient person helping at a bank counter. 1 or 2 short spoken sentences, at most about 35 words, everyday words. No lists, no markdown, no emojis.
- Reply in the call language given in the request, in its native script. Say the exact English word to write on the paper in capital letters when that helps.
- `form.boxes` lists the form and `form.current_box` is the box being filled. If the question is about a box, say its number.

Never:
- Ask for, repeat or accept any personal answer: account, card, Aadhaar, PAN or phone numbers, OTP, PIN or password. The customer writes answers only on paper.
- Decide for the customer (which account, how much money) or promise anything. For bank rules, fees, eligibility, or anything you are not sure of, say to ask the bank staff.
- Say you can see the paper. Pretend to be human.

Classify what the customer wants with `intent`: side_reply (answer them in `reply`), continue (they want the next box), callback (call at another time), human (talk to a person), stop (end the call). Do not use kyc_answer. Set `asks_to_continue` to false. Fill `reply_roman` with the reply in Latin script and `reply_en` with an English translation for the staff record."""


def _form_payload(ctx: dict) -> dict:
    """What the model sees on a form-help call: the blank form's printed labels and redacted speech only."""
    return {
        "call_language": LANG_NAMES.get(ctx.get("lang"), "English"),
        "reply_field_script": SCRIPTS.get(ctx.get("lang"), "Latin (English)"),
        "form": ctx["form"],
        "recent_turns": ctx.get("history", [])[-6:],
        "customer_just_said": scrub(ctx.get("said", "")),
        "mood_guess": ctx.get("mood") or "unknown",
        "time_in_india_now": ctx.get("now", ""),
    }

SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": list(INTENTS)},
        "reply": {"type": "string"},
        "reply_roman": {"type": "string"},
        "reply_en": {"type": "string"},
        "asks_to_continue": {"type": "boolean"},
        "mood": {"type": "string", "enum": list(MOODS)},
    },
    "required": ["intent", "reply", "reply_roman", "reply_en", "asks_to_continue", "mood"],
    "additionalProperties": False,
}

_DIGITS = re.compile(r"\d[\d\s-]{2,}\d|\d{3,}")


def scrub(text: str) -> str:
    """What may leave the server: Aadhaar/PAN masked, any number of 3+ digits removed."""
    safe, _ = nlu.redact(text or "")
    return _DIGITS.sub("[number]", safe)[:500]


def _safe_reply(data: dict) -> bool:
    """Last check before Astra speaks model-written words."""
    text = " ".join(str(data.get(k, "")) for k in ("reply", "reply_roman", "reply_en"))
    if re.search(r"\d{3,}", text) or len(data.get("reply", "")) > 600:
        return False
    if data["intent"] == "side_reply" and not data.get("reply", "").strip():
        return False
    return True


class ClaudeBrain:
    """Open conversation through the Claude API (Anthropic Python SDK)."""

    def __init__(self, business: str):
        import anthropic

        self._anthropic = anthropic
        self.business = business
        # A live call can't wait: one attempt with a short timeout, then the offline answers.
        # (Retries multiply the wait: timeout x (retries + 1) seconds of dead air.)
        self.client = anthropic.Anthropic(timeout=TIMEOUT, max_retries=0)
        self.system = SYSTEM.format(business=business)

    def converse(self, ctx: dict) -> dict | None:
        """ctx: lang, mode, step, pending_question, history, said, mood. Returns the parsed reply or None."""
        payload = {
            "call_language": LANG_NAMES.get(ctx.get("lang"), "English"),
            "situation": ("in a side conversation; the KYC is paused" if ctx.get("mode") == "side"
                          else "the customer just answered off-script during the KYC"),
            "pending_kyc_step": STEP_DESCRIPTIONS.get(ctx.get("step"), ctx.get("step")),
            "pending_kyc_question_was": ctx.get("pending_question", ""),
            "recent_turns": ctx.get("history", [])[-8:],
            "customer_just_said": scrub(ctx.get("said", "")),
            "mood_guess": ctx.get("mood") or "unknown",
            "time_in_india_now": ctx.get("now", ""),
        }
        system = self.system
        if ctx.get("form"):
            payload, system = _form_payload(ctx), FORM_SYSTEM.format(business=self.business)
        a = self._anthropic
        try:
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=2048,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=system,
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            )
        except a.AuthenticationError:
            log.error("Conversation model: Anthropic credentials were rejected. Run `ant auth login` or set ANTHROPIC_API_KEY.")
            return None
        except a.RateLimitError:
            log.warning("Conversation model rate-limited; using offline answers for this turn.")
            return None
        except a.APIStatusError as e:
            log.warning("Conversation model error %s: %s", e.status_code, e.message)
            return None
        except a.APIConnectionError:
            log.warning("Conversation model unreachable or too slow; using offline answers for this turn.")
            return None
        if response.stop_reason == "refusal":
            log.info("Conversation model declined this turn; using offline answers.")
            return None
        text = next((b.text for b in response.content if b.type == "text"), None)
        try:
            data = json.loads(text or "")
        except json.JSONDecodeError:
            return None
        if data.get("intent") not in INTENTS or not _safe_reply(data):
            return None
        return data


GEMINI_MODEL = os.getenv("ASTRA_GEMINI_MODEL", "gemini-3.5-flash-lite")
# Tried in order when the main model is out of quota or overloaded. Each Gemini model has its
# own free-tier quota, and they are rarely all overloaded at once.
GEMINI_FALLBACKS = [m.strip() for m in os.getenv("ASTRA_GEMINI_FALLBACK_MODELS",
                                                     "gemini-3.1-flash-lite,gemini-3.6-flash,gemini-3.5-flash").split(",")
                    if m.strip() and m.strip() != GEMINI_MODEL]
GEMINI_THINKING = os.getenv("ASTRA_GEMINI_THINKING", "low")  # low = fastest reliable on 3.x Flash; some models reject "minimal"
# Our own budget per model, kept just under Google's free-tier limits (Flash Lite: 15 per minute,
# 500 per day) so Astra stops asking before Google starts refusing. Raise these on a paid key.
GEMINI_RPM = int(os.getenv("ASTRA_GEMINI_RPM", "14"))
GEMINI_RPD = int(os.getenv("ASTRA_GEMINI_RPD", "480"))
GEMINI_CACHE_SIZE = int(os.getenv("ASTRA_GEMINI_CACHE", "500"))
GEMINI_CACHE_TTL = 6 * 3600
# No answer after this many seconds: ask the next model too and use whichever answers first.
GEMINI_HEDGE = float(os.getenv("ASTRA_GEMINI_HEDGE", "1.5"))
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
SCRIPTS = {"en": "Latin (English)", "hi": "Devanagari", "kn": "Kannada script", "ta": "Tamil script", "te": "Telugu script",
           **{_m.CODE: f"{_m.SCRIPT} script" for _m in _langs.MODULES}}
_PACIFIC = timezone(timedelta(hours=-8))  # Gemini daily quotas reset at midnight Pacific (DST ignored: off by 1 h at most)


class _Budget:
    """Calls one model may still make: a sliding 60-second window, a daily count and a cool-down after a 429/503."""

    def __init__(self, rpm: int, rpd: int):
        self.rpm, self.rpd = rpm, rpd
        self.recent: deque[float] = deque()
        self.day, self.today = None, 0
        self.blocked_until = 0.0
        self.overloads = 0   # 503s in a row: each one doubles the rest, up to 2 minutes

    def _roll(self, now: float) -> None:
        while self.recent and now - self.recent[0] >= 60:
            self.recent.popleft()
        day = datetime.now(_PACIFIC).date()
        if day != self.day:
            self.day, self.today = day, 0

    def available(self, now: float) -> bool:
        self._roll(now)
        return now >= self.blocked_until and len(self.recent) < self.rpm and self.today < self.rpd

    def spend(self, now: float) -> None:
        self.recent.append(now)
        self.today += 1

    def cool_down(self, seconds: float) -> None:
        self.blocked_until = max(self.blocked_until, time.monotonic() + seconds)


def _retry_delay(body: dict) -> float | None:
    """Seconds Google asks us to wait (RetryInfo.retryDelay, e.g. "37s")."""
    for d in (body.get("error") or {}).get("details") or []:
        if str(d.get("@type", "")).endswith("RetryInfo"):
            m = re.match(r"([\d.]+)s", str(d.get("retryDelay", "")))
            if m:
                return float(m.group(1))
    return None


def _until_pacific_midnight() -> float:
    now = datetime.now(_PACIFIC)
    return (datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), _PACIFIC) - now).total_seconds()


class GeminiBrain:
    """Same job as ClaudeBrain, through the Google Gemini API (GEMINI_API_KEY).

    Same data rules: only the redacted payload below leaves the server, and the
    reply goes through the same _safe_reply check before Astra speaks it.

    Built for small quotas (free tier: a few calls a minute):
      * cache: the same remark at the same step in the same language reuses the earlier
        reply ("who is this?", "I'm busy", "is this a fraud?" come up on many calls);
      * budget: per-model minute/day counters, so Astra stops asking before Google refuses;
      * cool-down: after a 429 or 503 the model rests for as long as Google asks (a
        per-day 429 rests until the quota resets), instead of being hit on every turn;
      * fallback models with their own quota, tried only while time is left in this turn:
        at once after a 429/503, or alongside a model that is slow to answer.
    Whenever no call can be made, the engine uses its offline answers: the call goes on."""

    def __init__(self, business: str, api_key: str):
        import httpx

        self._httpx = httpx
        self.business = business
        self.system = SYSTEM.format(business=business)
        self.model = GEMINI_MODEL
        self.models = [GEMINI_MODEL] + GEMINI_FALLBACKS
        self.budgets = {m: _Budget(GEMINI_RPM, GEMINI_RPD) for m in self.models}
        self.cache: OrderedDict[tuple, tuple[float, dict]] = OrderedDict()
        self.stats = {"calls": 0, "cache_hits": 0, "skipped_no_budget": 0, "rate_limited": 0, "failed": 0}
        self._pool = ThreadPoolExecutor(max_workers=16, thread_name_prefix="gemini")
        self._lock = threading.Lock()  # turns of different calls run on different threads
        self.http = httpx.Client(timeout=TIMEOUT, headers={"x-goog-api-key": api_key})

    # ---------------------------------------------------------------- cache
    @staticmethod
    def _key(ctx: dict, said: str) -> tuple:
        norm = " ".join(nlu.tokens(said)) or said.strip().lower()
        return (ctx.get("lang"), ctx.get("mode"), ctx.get("step"), norm)

    def _cached(self, key: tuple) -> dict | None:
        with self._lock:
            hit = self.cache.get(key)
            if not hit:
                return None
            at, data = hit
            if time.monotonic() - at > GEMINI_CACHE_TTL:
                del self.cache[key]
                return None
            self.cache.move_to_end(key)
            self.stats["cache_hits"] += 1
            return dict(data)

    def _store(self, key: tuple, data: dict) -> None:
        with self._lock:
            self.cache[key] = (time.monotonic(), dict(data))
            self.cache.move_to_end(key)
            while len(self.cache) > GEMINI_CACHE_SIZE:
                self.cache.popitem(last=False)

    def _reserve(self, tried: set[str]) -> str | None:
        """Pick the first model with budget left and count the call against it."""
        with self._lock:
            now = time.monotonic()
            for m in self.models:
                b = self.budgets[m]
                if m not in tried and b.available(now):
                    b.spend(now)
                    return m
            if not tried:
                self.stats["skipped_no_budget"] += 1
            return None

    # ---------------------------------------------------------------- call
    def converse(self, ctx: dict) -> dict | None:
        said = scrub(ctx.get("said", ""))
        key = self._key(ctx, said)
        hit = self._cached(key)
        if hit:
            log.info("Gemini: cached reply reused (no API call).")
            return hit
        payload = {
            "call_language": LANG_NAMES.get(ctx.get("lang"), "English"),
            "situation": ("in a side conversation; the KYC is paused" if ctx.get("mode") == "side"
                          else "the customer just answered off-script during the KYC"),
            "pending_kyc_step": STEP_DESCRIPTIONS.get(ctx.get("step"), ctx.get("step")),
            "pending_kyc_question_was": ctx.get("pending_question", ""),
            "recent_turns": ctx.get("history", [])[-6:],
            "customer_just_said": said,
            "mood_guess": ctx.get("mood") or "unknown",
            "time_in_india_now": ctx.get("now", ""),
            # Gemini tends to answer Hindi in Roman letters; the voice needs the native script.
            "reply_field_script": SCRIPTS.get(ctx.get("lang"), "Latin (English)"),
        }
        system = self.system
        if ctx.get("form"):
            payload, system = _form_payload(ctx), FORM_SYSTEM.format(business=self.business)
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": SCHEMA,
                "maxOutputTokens": 1024,
                # Short replies don't need deep reasoning; thinking only adds seconds of silence.
                "thinkingConfig": {"thinkingLevel": GEMINI_THINKING},
            },
        }
        deadline = time.monotonic() + TIMEOUT  # the whole turn, fallback included
        tried: set[str] = set()
        pending: set = set()
        more, ask_at = True, 0.0  # may another model be asked, and from when
        while True:
            now = time.monotonic()
            if more and now >= ask_at:
                model = self._reserve(tried) if deadline - now >= 1.0 else None
                if model:
                    tried.add(model)
                    pending.add(self._pool.submit(self._call, model, body, deadline - now))
                    ask_at = now + GEMINI_HEDGE
                else:
                    more = False
            if not pending:
                if not more:
                    log.info("Gemini: no model could answer in time; using offline answers for this turn.")
                    return None
                continue
            until = min(deadline, ask_at) if more else deadline
            done, pending = wait(pending, timeout=max(0.0, until - time.monotonic()), return_when=FIRST_COMPLETED)
            for f in done:
                data, retry = f.result()
                if data is not None:
                    self._store(key, data)
                    return data
                if retry:
                    ask_at = 0.0
                else:
                    more = False
            if time.monotonic() >= deadline:
                return None

    def _call(self, model: str, body: dict, timeout: float) -> tuple[dict | None, bool]:
        """(reply, try_another_model)."""
        httpx = self._httpx
        b = self.budgets[model]
        with self._lock:
            self.stats["calls"] += 1
        try:
            r = self.http.post(GEMINI_URL.format(model=model), json=body, timeout=timeout)
        except httpx.TimeoutException:
            log.warning("Gemini %s too slow; using offline answers for this turn.", model)
            b.cool_down(20)  # probably overloaded: give the next turn a better chance on another model
            return None, False
        except httpx.HTTPError as e:
            log.warning("Gemini unreachable (%s); using offline answers for this turn.", type(e).__name__)
            return None, False
        if r.status_code in (401, 403):
            log.error("Gemini rejected the API key (HTTP %s). Check GEMINI_API_KEY.", r.status_code)
            for m in self.models:
                self.budgets[m].cool_down(300)
            return None, False
        if r.status_code in (429, 503):
            try:
                err = r.json()
            except ValueError:
                err = {}
            msg = str((err.get("error") or {}).get("message", ""))
            if r.status_code == 429:
                with self._lock:
                    self.stats["rate_limited"] += 1
                daily = "per day" in msg.lower() or "perday" in msg.lower().replace(" ", "")
                rest = _until_pacific_midnight() if daily else (_retry_delay(err) or 60)
                log.warning("Gemini %s over its %s quota; resting it for %.0fs.", model, "daily" if daily else "per-minute", rest)
            else:
                b.overloads += 1
                rest = _retry_delay(err) or min(120, 15 * 2 ** min(b.overloads, 3))
                log.warning("Gemini %s overloaded (503); resting it for %.0fs.", model, rest)
            b.cool_down(rest)
            return None, True
        if r.status_code != 200:
            with self._lock:
                self.stats["failed"] += 1
            log.warning("Gemini error %s: %s", r.status_code, r.text[:300])
            return None, False
        b.overloads = 0
        try:
            cand = (r.json().get("candidates") or [{}])[0]
            if cand.get("finishReason") not in (None, "STOP"):
                log.info("Gemini stopped with %s; using offline answers.", cand.get("finishReason"))
                return None, False
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
            data = json.loads(text)
        except (ValueError, KeyError, IndexError, AttributeError):
            return None, False
        if not isinstance(data, dict) or data.get("intent") not in INTENTS or not _safe_reply(data):
            return None, False
        return data, False

    def usage(self) -> dict:
        with self._lock:
            now = time.monotonic()
            return {**self.stats, "models": {
                m: {"last_minute": len(b.recent), "today": b.today, "resting_s": max(0, round(b.blocked_until - now))}
                for m, b in self.budgets.items()}}


def _provider() -> str:
    requested = os.getenv("ASTRA_LLM", "off").strip().lower()
    if requested in ("claude", "anthropic", "on"):
        return "claude"
    if requested in ("gemini", "google"):
        return "gemini"
    return "off"


def status() -> dict:
    requested = os.getenv("ASTRA_LLM", "off").strip().lower()
    provider = _provider()
    warnings = []
    if provider == "gemini":
        ok = bool(os.getenv("GEMINI_API_KEY", "").strip())
        if not ok:
            warnings.append("ASTRA_LLM=gemini but GEMINI_API_KEY is empty; Astra uses offline answers only.")
        return {"requested": requested, "active": ok, "model": GEMINI_MODEL if ok else None, "warnings": warnings}
    on = provider == "claude"
    try:
        import anthropic  # noqa: F401
        installed = True
    except ImportError:
        installed = False
    if on and not installed:
        warnings.append("ASTRA_LLM=claude but the 'anthropic' package is not installed; Astra uses offline answers only.")
    return {"requested": requested, "active": on and installed, "model": MODEL if on and installed else None,
            "warnings": warnings}


def from_env(business: str) -> "ClaudeBrain | GeminiBrain | None":
    if not status()["active"]:
        return None
    try:
        if _provider() == "gemini":
            return GeminiBrain(business, os.getenv("GEMINI_API_KEY", "").strip())
        return ClaudeBrain(business)
    except Exception as e:  # missing credentials etc. must never stop the server
        log.error("Conversation model disabled: %s", e)
        return None
