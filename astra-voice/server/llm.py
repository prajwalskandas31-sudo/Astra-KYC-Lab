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

import base64
import hashlib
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
    "astra_id": "asking for the 4-digit Astra ID the bank branch gave the customer in person",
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

    def __init__(self, business: str, api_key: str | None = None, model: str = MODEL):
        import anthropic

        self._anthropic = anthropic
        self.business = business
        # A live call can't wait: one attempt with a short timeout, then the offline answers.
        # (Retries multiply the wait: timeout x (retries + 1) seconds of dead air.)
        self.client = anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT, max_retries=0) if api_key \
            else anthropic.Anthropic(timeout=TIMEOUT, max_retries=0)
        self.model = model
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
                model=self.model,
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


# One budget per API key and model, shared by every organisation and call that uses the key. A budget per conversation
# object (one per organisation / business name) let them together go over Google's per-minute limit: 429 errors.
_SHARED_BUDGETS: dict[tuple[str, str], _Budget] = {}
_BUDGET_LOCK = threading.Lock()


def _shared_budget(api_key: str, model: str) -> _Budget:
    k = (hashlib.sha256((api_key or "").encode()).hexdigest()[:16], model)
    with _BUDGET_LOCK:
        if k not in _SHARED_BUDGETS:
            _SHARED_BUDGETS[k] = _Budget(GEMINI_RPM, GEMINI_RPD)
        return _SHARED_BUDGETS[k]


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
        self.api_key = api_key
        self.budgets = {m: _shared_budget(api_key, m) for m in self.models}
        self.no_thinking: set[str] = set()   # models that refused the thinking setting (HTTP 400)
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
        """Pick the first model with budget left and count the call against it (budgets are shared per key)."""
        with _BUDGET_LOCK:
            now = time.monotonic()
            for m in self.models:
                b = self.budgets[m]
                if m not in tried and b.available(now):
                    b.spend(now)
                    return m
        if not tried:
            with self._lock:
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
        if model in self.no_thinking:
            body = {**body, "generationConfig": {k: v for k, v in body["generationConfig"].items() if k != "thinkingConfig"}}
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
        if r.status_code in (400, 404) and model in self.models:
            msg = r.text[:300]
            with self._lock:
                self.stats["failed"] += 1
            if r.status_code == 400 and "thinking" in msg.lower() and model not in self.no_thinking:
                self.no_thinking.add(model)   # this model does not take the thinking setting: ask it again without
                log.warning("Gemini %s refused the thinking setting; asking it without from now on.", model)
                return None, True
            # an unknown or retired model name: never ask it again for an hour, go on to the next model now
            log.error("Gemini %s cannot be used (HTTP %s): %s. Trying the next model; check ASTRA_GEMINI_MODEL.",
                      model, r.status_code, msg)
            b.cool_down(3600)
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


class OpenAIBrain:
    """Same job as ClaudeBrain, through any OpenAI-compatible chat API: your own model behind the LLM
    monitor's gateway (ASTRA_LLM=local, LOCAL_LLM_URL / LOCAL_LLM_KEY / LOCAL_LLM_MODEL) or OpenAI itself
    (ASTRA_LLM=openai) or Groq (ASTRA_LLM=groq, GROQ_API_KEY / GROQ_MODEL). Same data rules: only the redacted payload leaves the server, and the reply passes
    _safe_reply before Astra speaks it. Slow or failing: offline answers for that turn."""

    def __init__(self, business: str, base_url: str, api_key: str, model: str, timeout: float,
                 extra: dict | None = None):
        import httpx

        self._httpx = httpx
        self.business = business
        self.system = SYSTEM.format(business=business)
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.timeout = timeout
        self.stats = {"calls": 0, "failed": 0, "prompt_tokens": 0, "completion_tokens": 0}
        self._lock = threading.Lock()
        self.http = httpx.Client(timeout=timeout, headers={"Authorization": f"Bearer {api_key}"} if api_key else {},
                                 follow_redirects=False)
        self.base_url = base_url
        self.recheck = False
        self.extra = extra or {}   # provider-specific request fields (Groq: reasoning effort)

    def converse(self, ctx: dict) -> dict | None:
        if self.recheck:
            from . import settings
            if (bad := settings.endpoint_problem("LOCAL_LLM_URL", self.base_url)):
                log.warning("Own model URL refused at call time: %s", bad)
                return self._fail()
        payload = {
            "call_language": LANG_NAMES.get(ctx.get("lang"), "English"),
            "situation": ("in a side conversation; the KYC is paused" if ctx.get("mode") == "side"
                          else "the customer just answered off-script during the KYC"),
            "pending_kyc_step": STEP_DESCRIPTIONS.get(ctx.get("step"), ctx.get("step")),
            "pending_kyc_question_was": ctx.get("pending_question", ""),
            "recent_turns": ctx.get("history", [])[-6:],
            "customer_just_said": scrub(ctx.get("said", "")),
            "mood_guess": ctx.get("mood") or "unknown",
            "time_in_india_now": ctx.get("now", ""),
            "reply_field_script": SCRIPTS.get(ctx.get("lang"), "Latin (English)"),
        }
        system = self.system
        if ctx.get("form"):
            payload, system = _form_payload(ctx), FORM_SYSTEM.format(business=self.business)
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system + "\n\nAnswer with one JSON object only."},
                         {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "astra_reply", "strict": True, "schema": SCHEMA}},
            "max_tokens": 600,
            "temperature": 0.4,
        } | self.extra
        with self._lock:
            self.stats["calls"] += 1
        try:
            r = self.http.post(self.url, json=body)
        except self._httpx.HTTPError as e:
            log.warning("Own/OpenAI model unreachable or too slow (%s); offline answers for this turn.", type(e).__name__)
            return self._fail()
        if r.status_code != 200:
            log.warning("Own/OpenAI model error %s: %s", r.status_code, r.text[:300])
            return self._fail()
        try:
            out = r.json()
            usage = out.get("usage") or {}
            with self._lock:
                self.stats["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
                self.stats["completion_tokens"] += int(usage.get("completion_tokens") or 0)
            text = out["choices"][0]["message"]["content"] or ""
            text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(text)
        except (ValueError, KeyError, IndexError, TypeError):
            return self._fail()
        if not isinstance(data, dict) or data.get("intent") not in INTENTS:
            return self._fail()
        data.setdefault("mood", "calm")
        data.setdefault("asks_to_continue", False)
        for k in ("reply", "reply_roman", "reply_en"):
            data[k] = str(data.get(k) or "")
        if not _safe_reply(data):
            return self._fail()
        return data

    def _fail(self) -> None:
        with self._lock:
            self.stats["failed"] += 1
        return None

    def usage(self) -> dict:
        with self._lock:
            return {**self.stats, "model": self.model}


LOCAL_TIMEOUT = float(os.getenv("ASTRA_LOCAL_LLM_TIMEOUT", "8"))   # a self-hosted model may need a little longer


GROQ_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = "openai/gpt-oss-120b"


def _setting(name: str, default: str = "") -> str:
    from . import settings
    return settings.get(name, default).strip()


# "auto" (or ASTRA_LLM left blank): the first model whose key is saved. A Groq key on the server with ASTRA_LLM
# still at the example's "off" used to mean the model was never called, with nothing on screen saying why.
_AUTO_ORDER = (("GROQ_API_KEY", "groq"), ("GEMINI_API_KEY", "gemini"), ("OPENAI_API_KEY", "openai"),
               ("ANTHROPIC_API_KEY", "claude"))


def _requested() -> str:
    return _setting("ASTRA_LLM", "auto").lower() or "auto"


def _provider() -> str:
    requested = _requested()
    if requested == "auto":
        return next((p for key, p in _AUTO_ORDER if _setting(key)), "off")
    if requested in ("claude", "anthropic", "on"):
        return "claude"
    if requested in ("gemini", "google"):
        return "gemini"
    if requested in ("local", "own", "ollama", "self"):
        return "local"
    if requested == "openai":
        return "openai"
    if requested == "groq":
        return "groq"
    return "off"


def status() -> dict:
    """The conversation model for the current organisation (settings.use_org), from the Secrets screen or .env."""
    requested = _requested()
    provider = _provider()
    warnings = []
    if provider == "off":
        saved = [p for key, p in _AUTO_ORDER if _setting(key)]
        if requested == "off" and saved:
            warnings.append(f"ASTRA_LLM=off, so the {saved[0]} key that is saved is never used. "
                            f"Set ASTRA_LLM to {saved[0]} (or auto) to let the model answer off-script talk.")
        return {"requested": requested, "provider": "off", "active": False, "model": None, "warnings": warnings}
    if provider == "gemini":
        ok = bool(_setting("GEMINI_API_KEY"))
        if not ok:
            warnings.append("ASTRA_LLM=gemini but GEMINI_API_KEY is empty; Astra uses offline answers only.")
        return {"requested": requested, "provider": provider, "active": ok,
                "model": (_setting("ASTRA_GEMINI_MODEL") or GEMINI_MODEL) if ok else None, "warnings": warnings}
    if provider == "local":
        ok = bool(_setting("LOCAL_LLM_URL"))
        if not ok:
            warnings.append("ASTRA_LLM=local but LOCAL_LLM_URL is empty; Astra uses offline answers only.")
        return {"requested": requested, "provider": provider, "active": ok,
                "model": (_setting("LOCAL_LLM_MODEL") or "default") if ok else None, "warnings": warnings}
    if provider == "openai":
        ok = bool(_setting("OPENAI_API_KEY"))
        if not ok:
            warnings.append("ASTRA_LLM=openai but OPENAI_API_KEY is empty; Astra uses offline answers only.")
        return {"requested": requested, "provider": provider, "active": ok,
                "model": (_setting("OPENAI_MODEL") or "gpt-5-mini") if ok else None, "warnings": warnings}
    if provider == "groq":
        ok = bool(_setting("GROQ_API_KEY"))
        if not ok:
            warnings.append("ASTRA_LLM=groq but GROQ_API_KEY is empty; Astra uses offline answers only.")
        return {"requested": requested, "provider": provider, "active": ok,
                "model": (_setting("GROQ_MODEL") or GROQ_MODEL) if ok else None, "warnings": warnings}
    on = provider == "claude"
    try:
        import anthropic  # noqa: F401
        installed = True
    except ImportError:
        installed = False
    if on and not installed:
        warnings.append("ASTRA_LLM=claude but the 'anthropic' package is not installed; Astra uses offline answers only.")
    model = _setting("ASTRA_LLM_MODEL") or MODEL
    return {"requested": requested, "provider": provider, "active": on and installed,
            "model": model if on and installed else None, "warnings": warnings}


def _build(business: str):
    p = _provider()
    if p == "gemini":
        brain = GeminiBrain(business, _setting("GEMINI_API_KEY"))
        model = _setting("ASTRA_GEMINI_MODEL")
        if model and model not in brain.budgets:
            brain.model, brain.models = model, [model] + [m for m in brain.models if m != model]
            brain.budgets[model] = _shared_budget(brain.api_key, model)
        return brain
    if p == "local":
        brain = OpenAIBrain(business, _setting("LOCAL_LLM_URL"), _setting("LOCAL_LLM_KEY"),
                            _setting("LOCAL_LLM_MODEL") or "default", LOCAL_TIMEOUT)
        from . import settings
        if settings.source("LOCAL_LLM_URL", settings.current_org())[1] == "org":
            brain.recheck = True   # an organisation's endpoint: re-check where it points before every request
        return brain
    if p == "openai":
        return OpenAIBrain(business, "https://api.openai.com/v1", _setting("OPENAI_API_KEY"),
                           _setting("OPENAI_MODEL") or "gpt-5-mini", TIMEOUT)
    if p == "groq":
        model = _setting("GROQ_MODEL") or GROQ_MODEL
        # gpt-oss models think before answering: keep that short (a caller is waiting) and leave room for it
        extra = {"reasoning_effort": "low", "max_tokens": 1500} if model.startswith("openai/gpt-oss") else {}
        return OpenAIBrain(business, GROQ_URL, _setting("GROQ_API_KEY"), model, TIMEOUT, extra)
    return ClaudeBrain(business, _setting("ANTHROPIC_API_KEY") or None, _setting("ASTRA_LLM_MODEL") or MODEL)


_BRAINS: dict[tuple, object] = {}
_BRAINS_LOCK = threading.Lock()
_FINGERPRINT_KEYS = ("ASTRA_LLM", "GEMINI_API_KEY", "ASTRA_GEMINI_MODEL", "ANTHROPIC_API_KEY", "ASTRA_LLM_MODEL",
                     "LOCAL_LLM_URL", "LOCAL_LLM_KEY", "LOCAL_LLM_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL",
                     "GROQ_API_KEY", "GROQ_MODEL")


def current(business: str):
    """The conversation model for the current organisation, or None (offline answers).
    Built once per distinct set of settings, so a change on the Secrets screen applies to the next turn."""
    if not status()["active"]:
        return None
    key = (business,) + tuple(_setting(k) for k in _FINGERPRINT_KEYS)
    with _BRAINS_LOCK:
        brain = _BRAINS.get(key)
        if brain is None:
            try:
                brain = _build(business)
            except Exception as e:  # missing credentials etc. must never stop a call
                log.error("Conversation model disabled: %s", e)
                return None
            _BRAINS[key] = brain
        return brain


def from_env(business: str):
    """Platform-level model at startup (kept for callers and tests that use it)."""
    return current(business)


# ------------------------------------------------------------------ backup speech recognition (Gemini hears the audio)
# When Sarvam returns no words for a real stretch of speech, Gemini is asked to write down what was said. It uses the
# same shared per-key budget as the conversation model, so it never pushes the key over Google's limits. Never used
# at the steps where the customer speaks a secret or an ID number (SECRET_STEPS): that audio never leaves for Google.
SECRET_STEPS = ("otp", "astra_id", "pan", "ask_detail")
STT_BACKUP_TIMEOUT = float(os.getenv("ASTRA_STT_BACKUP_TIMEOUT", "6"))
_STT_PROMPT = ("Write down exactly what the person in this phone audio says, in {lang} using {script} (numbers as "
               "digits). Only the words, nothing else. If there is no speech, answer with nothing.")


def stt_backup_on(step: str | None = None) -> bool:
    mode = _setting("STT_BACKUP", "auto").lower() or "auto"
    return mode != "off" and bool(_setting("GEMINI_API_KEY")) and (step or "") not in SECRET_STEPS


def gemini_transcribe(audio: bytes, mime: str, lang: str | None) -> str:
    """Backup speech-to-text with Gemini. '' when it can't (no budget, no key, error): never raises."""
    import httpx
    key = _setting("GEMINI_API_KEY")
    if not key or not audio or len(audio) > 4 * 1024 * 1024:
        return ""
    models = [_setting("ASTRA_GEMINI_MODEL") or GEMINI_MODEL] + GEMINI_FALLBACKS
    body = {"contents": [{"role": "user", "parts": [
        {"inlineData": {"mimeType": (mime or "audio/wav").split(";")[0], "data": base64.b64encode(audio).decode()}},
        {"text": _STT_PROMPT.format(lang=LANG_NAMES.get(lang or "", "the language spoken"),
                                    script=SCRIPTS.get(lang or "", "its own script"))}]}],
        "generationConfig": {"maxOutputTokens": 256, "temperature": 0}}
    for model in dict.fromkeys(models):
        b = _shared_budget(key, model)
        with _BUDGET_LOCK:
            now = time.monotonic()
            if not b.available(now):
                continue
            b.spend(now)
        try:
            r = httpx.post(GEMINI_URL.format(model=model), json=body, headers={"x-goog-api-key": key},
                           timeout=STT_BACKUP_TIMEOUT)
        except httpx.HTTPError as e:
            log.warning("Gemini backup speech recognition unreachable (%s)", type(e).__name__)
            return ""
        if r.status_code in (429, 503):
            try:
                err = r.json()
            except ValueError:
                err = {}
            b.cool_down(_retry_delay(err) or 60)
            continue
        if r.status_code in (400, 404):
            b.cool_down(3600)
            continue
        if r.status_code != 200:
            log.warning("Gemini backup speech recognition error %s", r.status_code)
            return ""
        try:
            cand = (r.json().get("candidates") or [{}])[0]
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
        except (ValueError, AttributeError, IndexError):
            return ""
        return text.strip()[:1000]
    return ""
