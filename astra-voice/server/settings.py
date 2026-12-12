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
    "ASTRA_LLM": ("Conversation model", "llm", False, "Which model answers off-script talk. off = offline answers only.",
                  ("off", "local", "gemini", "claude", "openai", "groq")),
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
    # phone calls
    "TELEPHONY_PROVIDER": ("Phone call provider", "phone", False, "none = browser calls only.", ("none", "twilio", "plivo", "exotel")),
    "TELEPHONY_FROM": ("Calling number", "phone", False, "Your provider number in +E.164 form, e.g. +17372508034.", ()),
    "TWILIO_ACCOUNT_SID": ("Twilio Account SID", "phone", False, "Starts with AC.", ()),
    "TWILIO_AUTH_TOKEN": ("Twilio Auth Token", "phone", True, "Twilio Console > Account > API keys & tokens.", ()),
    "RECORD_CALLS": ("Record phone calls", "phone", False, "Twilio records the call audio; staff can play it on the call record.", ("on", "off")),
    "PLIVO_AUTH_ID": ("Plivo Auth ID", "phone", False, "", ()),
    "PLIVO_AUTH_TOKEN": ("Plivo Auth Token", "phone", True, "", ()),
    "EXOTEL_SID": ("Exotel SID", "phone", False, "", ()),
    "EXOTEL_API_KEY": ("Exotel API key", "phone", True, "", ()),
    "EXOTEL_API_TOKEN": ("Exotel API token", "phone", True, "", ()),
    "EXOTEL_SUBDOMAIN": ("Exotel API host", "phone", False, "e.g. api.exotel.com", ()),
    "EXOTEL_FLOW_URL": ("Exotel flow URL", "phone", False, "", ()),
    # SMS
    "SMS_PROVIDER": ("SMS provider", "sms", False, "demo = shown on screen only.", ("demo", "twilio", "exotel", "plivo")),
    "SMS_FROM": ("SMS sender", "sms", False, "Number or DLT sender ID.", ()),
    "DLT_ENTITY_ID": ("DLT entity ID", "sms", False, "India DLT registration (Exotel/Plivo).", ()),
    "DLT_TEMPLATE_ID": ("DLT template ID", "sms", False, "", ()),
}
GROUPS = {"llm": "Conversation model (LLM)", "voice": "Voice", "phone": "Phone calls", "sms": "SMS"}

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
