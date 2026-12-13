"""Secrets and provider settings that admins set on the Secrets screen.

Lookup order for a setting, for the organisation the current request or call belongs to:
  1. that organisation's saved value,
  2. the platform's saved value (set by the platform admin, applies to every organisation),
  3. the server's environment (.env), so what was already set up on the server keeps working.

Values are stored encrypted (db.Encrypted) and never sent back to the browser: the screen shows only
whether a value is set, where it comes from, and its last 4 characters. Non-secret settings (provider
choices, model names, phone numbers) are shown in full.

The organisation is carried in a context variable (`use_org`), set where a request or a call starts
(staff requests, telephony webhooks, the callback worker). Code that used os.getenv("TWILIO_...") calls
settings.get("TWILIO_...") instead and gets the right organisation's value.
"""

import contextvars
import os
import threading
import time
from contextlib import contextmanager

_ORG: contextvars.ContextVar[str | None] = contextvars.ContextVar("astra_org", default=None)

# key: (label, group, secret?, help, choices)
FIELDS: dict[str, tuple[str, str, bool, str, tuple[str, ...]]] = {
    # conversation model
    "ASTRA_LLM": ("Conversation model", "llm", False, "Which model answers off-script talk. auto (or blank) = the first "
                  "model whose key is saved (Groq, Gemini, OpenAI, Claude); off = offline answers only.",
                  ("auto", "off", "local", "gemini", "claude", "openai", "groq")),
    "LOCAL_LLM_URL": ("Own model URL", "llm", False,
                      "OpenAI-compatible base URL of your own model gateway, e.g. https://llm.astraconsultants.in/v1", ()),
    "LOCAL_LLM_KEY": ("Own model API key", "llm", True, "The account key from the LLM monitor (Accounts).", ()),
    "LOCAL_LLM_MODEL": ("Own model name", "llm", False, "Model to ask, e.g. qwen2.5:7b-instruct, or 'default' for the scheduled one.", ()),
    "GEMINI_API_KEY": ("Gemini API key", "llm", True, "Google AI Studio key.", ()),
    "ASTRA_GEMINI_MODEL": ("Gemini model", "llm", False, "Leave blank for the built-in default.", ()),
    "ANTHROPIC_API_KEY": ("Anthropic API key", "llm", True, "For ASTRA_LLM=claude.", ()),
    "ASTRA_LLM_MODEL": ("Claude model", "llm", False, "Leave blank for the built-in default.", ()),
    "OPENAI_API_KEY": ("OpenAI API key", "llm", True, "For ASTRA_LLM=openai.", ()),
    "OPENAI_MODEL": ("OpenAI model", "llm", False, "e.g. gpt-5-mini", ()),
    "GROQ_API_KEY": ("Groq API key", "llm", True, "For ASTRA_LLM=groq. console.groq.com > API Keys.", ()),
    "GROQ_MODEL": ("Groq model", "llm", False, "Leave blank for openai/gpt-oss-120b.", ()),
    # voice
    "VOICE_PROVIDER": ("Voice (speech) provider", "voice", False, "demo = browser voice; sarvam = Sarvam AI.", ("demo", "sarvam")),
    "SARVAM_API_KEY": ("Sarvam API key", "voice", True, "Indic speech-to-text and text-to-speech.", ()),
    "STT_BACKUP": ("Backup speech recognition", "voice", False,
                   "auto: when Sarvam hears no words in what the customer said, Gemini (GEMINI_API_KEY) listens to the "
                   "same audio. Never at the PAN, SMS-code, Astra-ID or account-number steps. off: Sarvam only.",
                   ("auto", "off")),
    # phone calls
    "TELEPHONY_PROVIDER": ("Phone call provider", "phone", False, "none = browser calls only.", ("none", "twilio", "plivo", "exotel")),
    "PUBLIC_BASE_URL": ("Public URL of this app", "phone", False,
                        "https address the phone provider can reach, e.g. https://kyc.example.com or your ngrok URL. "
                        "Platform setting only.", ()),
    "TELEPHONY_FROM": ("Calling number", "phone", False, "Your provider number in +E.164 form, e.g. +17372508034.", ()),
    "TWILIO_ACCOUNT_SID": ("Twilio Account SID", "phone", False, "Starts with AC (34 characters).", ()),
    "TWILIO_AUTH_TOKEN": ("Twilio Auth Token", "phone", True,
                          "Twilio Console home > Account Info > Auth Token (32 characters). Not an API key (SK...).", ()),
    "RECORD_CALLS": ("Record phone calls", "phone", False, "Twilio records the call audio; staff can play it on the call record.", ("on", "off")),
    "TWILIO_LIVE_AUDIO": ("Live audio on Twilio calls", "phone", False,
                          "on (default): Astra hears the caller live, stops as soon as they talk over her, and speaks and "
                          "listens with Sarvam's Indian voices (needs the Sarvam API key). off: Twilio's own voice and "
                          "turn-by-turn listening.", ("on", "off")),
    "PLIVO_AUTH_ID": ("Plivo Auth ID", "phone", False, "", ()),
    "PLIVO_AUTH_TOKEN": ("Plivo Auth Token", "phone", True, "", ()),
    "EXOTEL_SID": ("Exotel SID", "phone", False, "", ()),
    "EXOTEL_API_KEY": ("Exotel API key", "phone", True, "", ()),
    "EXOTEL_API_TOKEN": ("Exotel API token", "phone", True, "", ()),
    "EXOTEL_SUBDOMAIN": ("Exotel API host", "phone", False, "e.g. api.exotel.com", ()),
    "EXOTEL_FLOW_URL": ("Exotel flow URL", "phone", False, "", ()),
    # identity checks
    "ASTRA_ID_CHECK": ("Branch-issued Astra ID", "checks", False,
                       "A 4-digit number the branch gives each customer in person (slip or passbook stamp), never by SMS. "
                       "off: never asked. mismatch: asked when the date of birth does not match (instead of the PAN). "
                       "always: asked on every KYC call, after the date of birth. Customers without an Astra ID on "
                       "record are not asked. Workflows use their own 'Check Astra ID' step.",
                       ("off", "mismatch", "always")),
    # SMS
    "SMS_PROVIDER": ("SMS provider", "sms", False, "demo = shown on screen only.", ("demo", "twilio", "exotel", "plivo")),
    "SMS_FROM": ("SMS sender", "sms", False, "Number or DLT sender ID.", ()),
    "DLT_ENTITY_ID": ("DLT entity ID", "sms", False, "India DLT registration (Exotel/Plivo).", ()),
    "DLT_TEMPLATE_ID": ("DLT template ID", "sms", False, "", ()),
}
GROUPS = {"llm": "Conversation model (LLM)", "voice": "Voice", "phone": "Phone calls", "checks": "Identity checks",
          "sms": "SMS"}

# Credentials that only make sense together. They are resolved as one unit: if an organisation sets any of
# them, all of them come from that organisation, never mixed with the platform's. Otherwise an organisation
# could point an endpoint (LOCAL_LLM_URL, EXOTEL_SUBDOMAIN) at its own server and receive the platform's key.
BUNDLES = (
    ("LOCAL_LLM_URL", "LOCAL_LLM_KEY", "LOCAL_LLM_MODEL"),
    ("GEMINI_API_KEY", "ASTRA_GEMINI_MODEL"),
    ("ANTHROPIC_API_KEY", "ASTRA_LLM_MODEL"),
    ("OPENAI_API_KEY", "OPENAI_MODEL"),
    ("GROQ_API_KEY", "GROQ_MODEL"),
    ("SARVAM_API_KEY",),
    ("TELEPHONY_FROM", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "PLIVO_AUTH_ID", "PLIVO_AUTH_TOKEN",
     "EXOTEL_SID", "EXOTEL_API_KEY", "EXOTEL_API_TOKEN", "EXOTEL_SUBDOMAIN", "EXOTEL_FLOW_URL",
     "SMS_FROM", "DLT_ENTITY_ID", "DLT_TEMPLATE_ID"),
)
_BUNDLE_OF = {name: b for b in BUNDLES for name in b}

# Settings only the platform admin sets: where the provider sends its webhooks is the server's own address.
PLATFORM_ONLY = {"PUBLIC_BASE_URL"}


def format_problem(name: str, value: str) -> str | None:
    """Catch the usual copy-paste mistakes before they turn into a call that silently never dials."""
    import re
    if name == "TWILIO_AUTH_TOKEN":
        if value.startswith("SK"):
            return ("is an API key SID (starts with SK), not the Auth Token. Copy the Auth Token from the "
                    "Twilio Console home page, under Account Info (click Show)")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", value):
            return "should be 32 letters and digits (Twilio Console home > Account Info > Auth Token)"
    if name == "TWILIO_ACCOUNT_SID" and not re.fullmatch(r"AC[0-9a-fA-F]{32}", value):
        return "should start with AC and be 34 characters long"
    if name == "TELEPHONY_FROM" and not re.fullmatch(r"\+\d{8,15}", value):
        return "should be in +E.164 form, e.g. +17372508034 (plus sign, country code, number, no spaces)"
    if name == "PUBLIC_BASE_URL":
        from urllib.parse import urlparse
        u = urlparse(value)
        if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment:
            return "must be an https:// address such as https://kyc.example.com (no login, ? or #)"
        if u.hostname in ("localhost", "127.0.0.1") or u.hostname.endswith(".local"):
            return "must be reachable from the internet; localhost is not (use ngrok or your server's address)"
    return None

_cache: dict[tuple[str | None, str], str | None] = {}
_cache_at = 0.0
_lock = threading.Lock()
CACHE_SECONDS = 5


def current_org() -> str | None:
    return _ORG.get()


@contextmanager
def use_org(org_id: str | None):
    token = _ORG.set(org_id)
    try:
        yield
    finally:
        _ORG.reset(token)


def set_org(org_id: str | None) -> None:
    """For a request handler running in its own context (FastAPI runs each request in a fresh one)."""
    _ORG.set(org_id)


def _load() -> dict[tuple[str | None, str], str | None]:
    global _cache, _cache_at
    with _lock:
        if time.monotonic() - _cache_at < CACHE_SECONDS:
            return _cache
    from .db import OrgSecret, SessionLocal   # late import: db imports security, not settings
    fresh: dict[tuple[str | None, str], str | None] = {}
    try:
        with SessionLocal() as db:
            for row in db.query(OrgSecret).all():
                fresh[(row.org_id, row.name)] = row.value
    except Exception:   # table not created yet (first start) or DB busy: fall back to env only
        return _cache
    with _lock:
        _cache, _cache_at = fresh, time.monotonic()
    return fresh


def invalidate() -> None:
    global _cache_at
    with _lock:
        _cache_at = 0.0


def source(name: str, org_id: str | None = None) -> tuple[str | None, str | None]:
    """(value, where) with where in org | platform | server | None. Bundled credentials (BUNDLES) come
    from one level only: the first level that sets any member of the bundle."""
    saved = _load()
    bundle = _BUNDLE_OF.get(name, (name,))
    if org_id is not None and any(saved.get((org_id, n)) for n in bundle):
        return (saved.get((org_id, name)) or None), ("org" if saved.get((org_id, name)) else None)
    if any(saved.get((None, n)) for n in bundle):
        return (saved.get((None, name)) or None), ("platform" if saved.get((None, name)) else None)
    env = os.getenv(name, "")
    if env.strip():
        return env, "server"
    return None, None


def bundle_owner(name: str, org_id: str | None) -> bool:
    """Does this organisation set its own value for this setting's bundle (so nothing is inherited)?"""
    saved = _load()
    return org_id is not None and any(saved.get((org_id, n)) for n in _BUNDLE_OF.get(name, (name,)))


def endpoint_problem(name: str, value: str) -> str | None:
    """Endpoints an organisation admin may set must be public https hosts (no internal addresses)."""
    import ipaddress
    import socket
    from urllib.parse import urlparse

    if name == "EXOTEL_SUBDOMAIN":
        import re
        return None if re.fullmatch(r"[a-z0-9.-]+\.exotel\.(com|in)", value.lower()) else "must be an exotel.com or exotel.in API host"
    if name not in ("LOCAL_LLM_URL", "EXOTEL_FLOW_URL"):
        return None
    u = urlparse(value)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        return "must be an https:// URL without a username or password"
    try:
        addrs = {ai[4][0] for ai in socket.getaddrinfo(u.hostname, u.port or 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        return f"cannot resolve {u.hostname}"
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if not ip.is_global:
            return f"{u.hostname} points to a private or local address"
    return None


def get(name: str, default: str = "", org_id: str | None = ...) -> str:  # type: ignore[assignment]
    org = current_org() if org_id is ... else org_id
    value, _ = source(name, org)
    return value if value is not None else default


def masked(value: str | None) -> str:
    if not value:
        return ""
    return "•" * 8 + value[-4:] if len(value) > 8 else "•" * 8
