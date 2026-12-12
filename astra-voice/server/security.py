"""Encryption at rest, staff passwords, sessions and roles.

Keys
----
ASTRA_DATA_KEY   base64 32-byte key. Encrypts personal data in the database
                 (AES-256-GCM) and derives the session / lookup keys. In
                 production, load it from a secrets manager or KMS; it must not
                 sit next to the database. If it is not set (local dev), a key is
                 generated once into data/.astra-data.key with a loud warning.

Roles
-----
admin      platform admin: everything, incl. organisations, retention, forms, demo reset
org_admin  runs one organisation: its customers, calls, workflows, reviews, team and invites
reviewer   review queue (approve/reject corrections), records, metrics
agent      customers, start/run calls, records
auditor    read-only: records, metrics, audit verification

Organisations
-------------
Staff with an organisation see only that organisation's customers, calls and workflows. The platform admin
switches features on or off per organisation (FEATURES); a feature that is off removes its permissions from
everyone in that organisation, whatever their role. Staff with no organisation are platform staff.
"""

import base64
import unicodedata
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

log = logging.getLogger("astra.security")

ROLES = ("admin", "org_admin", "reviewer", "agent", "auditor")
ORG_ROLES = ("org_admin", "reviewer", "agent", "auditor")   # roles an organisation's staff can have
ROLE_LABEL = {"admin": "Platform admin", "org_admin": "Organisation admin", "reviewer": "Reviewer",
              "agent": "Agent", "auditor": "Auditor"}
ROLE_ABOUT = {
    "admin": "Everything, across all organisations: organisations, forms, retention, every team.",
    "org_admin": "Runs the organisation: customers, calls, workflows, review queue, metrics, its team, invites and secrets.",
    "reviewer": "Approves or rejects corrections customers asked for; reads records and metrics.",
    "agent": "Adds single customers, starts and runs calls with them; reads call records.",
    "auditor": "Read-only: call records, metrics and the audit trail.",
}
_ORG_RUN = {"customers", "calls", "records", "review", "metrics", "audit", "workflows", "workflows_edit",
            "upload", "erase", "forms", "team", "customer_add", "secrets", "test_call", "org_profile"}
PERMS = {
    "admin": _ORG_RUN | {"users", "admin", "orgs"},
    "org_admin": set(_ORG_RUN),
    "reviewer": {"customers", "records", "review", "metrics", "audit", "workflows", "forms", "test_call"},
    "agent": {"customers", "customer_add", "calls", "records", "workflows", "forms", "test_call"},
    "auditor": {"records", "metrics", "audit"},
}
# Features an organisation can have switched on, and the permissions each one carries.
FEATURES = {
    "customers": ("Customers", {"customers", "upload", "erase", "customer_add"}),
    "calls": ("Calls", {"calls", "test_call"}),
    "workflows": ("Workflows", {"workflows", "workflows_edit"}),
    "forms": ("Forms", {"forms"}),
    "review": ("Review queue", {"review"}),
    "metrics": ("Metrics", {"metrics"}),
}


def perms_for(role: str, features: list[str] | None = None) -> set[str]:
    """A role's permissions, less those of features its organisation has switched off (None = platform staff)."""
    have = set(PERMS.get(role, set()))
    if features is not None:
        for key, (_, perms) in FEATURES.items():
            if key not in features:
                have -= perms
    return have

ENC_PREFIX = "enc:v1:"
PBKDF2_ITERATIONS = int(os.getenv("PBKDF2_ITERATIONS", "310000"))
SESSION_TTL = int(os.getenv("SESSION_TTL_SECONDS") or str(8 * 3600))


def _data_dir() -> Path:
    db = os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parent.parent / "data" / "astra.db"))
    return Path(db).parent


def _load_master_key() -> tuple[bytes, bool]:
    """Returns (key, is_dev_key)."""
    env = os.getenv("ASTRA_DATA_KEY", "").strip()
    if env:
        key = base64.b64decode(env)
        if len(key) != 32:
            raise RuntimeError("ASTRA_DATA_KEY must be base64 of exactly 32 bytes")
        return key, False
    path = _data_dir() / ".astra-data.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return base64.b64decode(path.read_text().strip()), True
    key = AESGCM.generate_key(bit_length=256)
    path.write_text(base64.b64encode(key).decode())
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key, True


MASTER_KEY, DEV_KEY = _load_master_key()


def _derive(label: bytes) -> bytes:
    return HKDF(algorithm=SHA256(), length=32, salt=b"astra-voice", info=label).derive(MASTER_KEY)


_FIELD_KEY = _derive(b"field-encryption")
_SESSION_KEY = _derive(b"staff-sessions")
_LOOKUP_KEY = _derive(b"blind-index")
_aead = AESGCM(_FIELD_KEY)


def key_warnings() -> list[str]:
    if DEV_KEY:
        return [f"ASTRA_DATA_KEY is not set: using a generated development key in {_data_dir() / '.astra-data.key'}. "
                "Set ASTRA_DATA_KEY from a secrets manager before storing real customer data."]
    return []


# ------------------------------------------------------------------ field encryption
def encrypt(value: str | None) -> str | None:
    if value is None or value.startswith(ENC_PREFIX):
        return value
    nonce = os.urandom(12)
    ct = _aead.encrypt(nonce, value.encode("utf-8"), None)
    return ENC_PREFIX + base64.b64encode(nonce + ct).decode()


def decrypt(value: str | None) -> str | None:
    if value is None or not value.startswith(ENC_PREFIX):
        return value  # plaintext from a database created before encryption
    raw = base64.b64decode(value[len(ENC_PREFIX):])
    return _aead.decrypt(raw[:12], raw[12:], None).decode("utf-8")


def _ascii_digits(phone: str) -> str:
    """Digits in any script (९८८६..., ೯೮೮೬...) as plain 0-9; everything else dropped."""
    return "".join(str(unicodedata.digit(ch)) for ch in (phone or "") if unicodedata.digit(ch, None) is not None)


def normalise_phone(phone: str) -> str:
    return _ascii_digits(phone)[-10:]  # Indian mobile numbers: last 10 digits identify the line


def indian_mobile(phone: str) -> str | None:
    """'+91 98860 12121' for a dialable Indian mobile number (with or without +91 / 0), else None.
    A withheld caller ID ('anonymous', 'Restricted') or a junk cell is None, so it never matches a customer."""
    d = _ascii_digits(phone)
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    elif len(d) == 11 and d.startswith("0"):
        d = d[1:]
    if len(d) != 10 or d[0] not in "6789":
        return None
    return f"+91 {d[:5]} {d[5:]}"


def phone_index(phone: str) -> str:
    """Keyed hash, so an encrypted phone number can still be looked up (missed-call callbacks)."""
    return hmac.new(_LOOKUP_KEY, normalise_phone(phone).encode(), hashlib.sha256).hexdigest()


def mask_phone(phone: str) -> str:
    d = normalise_phone(phone)
    return f"+91 XXXXX X{d[-4:]}" if len(d) >= 4 else "XXXX"


# ------------------------------------------------------------------ passwords
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt, dk = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(iters))
        return hmac.compare_digest(got, base64.b64decode(dk))
    except Exception:
        return False


def password_problems(password: str) -> str | None:
    if len(password) < 10:
        return "Password must be at least 10 characters"
    if password.lower() in {"password123", "admin12345", "astra12345", "1234567890", "astra-demo"}:
        return "Password is too common"
    return None


# ------------------------------------------------------------------ sessions
def make_session(user_id: str, role: str, session_version: int) -> str:
    body = {"u": user_id, "r": role, "v": session_version, "exp": int(time.time()) + SESSION_TTL,
            "n": secrets.token_hex(8)}
    raw = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode()).decode().rstrip("=")
    sig = hmac.new(_SESSION_KEY, raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def read_session(token: str) -> dict | None:
    try:
        raw, sig = token.rsplit(".", 1)
        want = hmac.new(_SESSION_KEY, raw.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, want):
            return None
        body = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        if body.get("exp", 0) < time.time():
            return None
        return body
    except Exception:
        return None


def csrf_token(session_token: str) -> str:
    return hmac.new(_SESSION_KEY, b"csrf:" + session_token.encode(), hashlib.sha256).hexdigest()[:32]


def can(role: str, perm: str) -> bool:
    return perm in PERMS.get(role, set())


# ------------------------------------------------------------------ invite links
def new_invite_token() -> tuple[str, str]:
    """(token for the link, keyed hash to store). Only the hash is kept, so a database copy cannot be used to join."""
    token = secrets.token_urlsafe(32)
    return token, invite_hash(token)


def invite_hash(token: str) -> str:
    return hmac.new(_LOOKUP_KEY, b"invite:" + (token or "").encode(), hashlib.sha256).hexdigest()
