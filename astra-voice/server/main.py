"""Astra Voice: FastAPI app serving the API (/api/*) and the web UI (/)."""

import asyncio
import csv
import io
import json
import logging
import os
import re
import secrets
import ipaddress
import threading
import time
import weakref
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import (anchors, audit, dialogue, form_agent, forms, jobs, llm, locality, metrics, nlu, providers, review, security, sms,
               telephony, workflows)
from .db import _id as _new_id
from .db import (GUEST_ID, Call, Callback, Customer, Form as FormDoc, SessionLocal, guest, SmsLog, StaffEvent, Turn, User,
                 RevokedSession, Workflow, WorkflowCard, init_db, log_event, reset)
from .prompts import LANG_NAMES, LANGS, REVIEW, SPEECH_LOCALES, join, line, review_sheet

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("astra")

BUSINESS_NAME = os.getenv("BUSINESS_NAME", "Astra Finance")
BUSINESS = {
    "name": BUSINESS_NAME,
    "retention_days": jobs.RETENTION_DAYS,
    "grievance": os.getenv("GRIEVANCE_CONTACT", "the number in our SMS"),
    "otp": os.getenv("SMS_CALL_CODE", "on").lower() not in ("off", "0", "false", "no"),
    "helper_check": os.getenv("HELPER_CHECK", "on").lower() not in ("off", "0", "false", "no"),
}
# Optional conversation model (ASTRA_LLM=claude): free, human replies to off-script talk. None = offline only.
BRAIN = llm.from_env(BUSINESS_NAME)
DEMO_MODE = (os.getenv("DEMO_MODE") or "true").strip().lower() in ("1", "true", "yes", "on")
# DEMO-ONLY login, used only when DEMO_MODE is on and no ADMIN_PASSWORD is configured. Shown on the login screen.
DEMO_USER, DEMO_PASSWORD = "demo", "astra-demo"
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
COOKIE = "astra_session"
SECURE_COOKIE = os.getenv("COOKIE_SECURE", "auto")   # auto = Secure when PUBLIC_BASE_URL is https
STATUS_OK_FOR_CALLBACK = {dialogue.STATUS_NO_ANSWER: "no_answer", dialogue.STATUS_CALLBACK: "customer_request"}

COSTS = {k: float(os.getenv(env, "0") or 0) for k, env in {
    "human_call": "COST_PER_HUMAN_CALL", "telephony_per_min": "COST_TELEPHONY_PER_MIN",
    "stt_per_min": "COST_STT_PER_MIN", "tts_per_min": "COST_TTS_PER_MIN", "sms": "COST_PER_SMS",
}.items()}

MAX_CSV_BYTES = 1024 * 1024
MAX_CSV_ROWS = 1000
FORBIDDEN_CSV = {"aadhaar", "aadhar", "aadhaar_number", "uid", "uidai", "full_pan", "pan", "pan_number"}


def demo_login_active() -> bool:
    return DEMO_MODE and not os.getenv("ADMIN_PASSWORD")


def _set_admin(db: Session, username: str, password: str, event: str) -> None:
    """Make sure `username` is an active, unlocked admin with this password."""
    u = db.query(User).filter(User.username == username).first()
    if u is None:
        db.add(User(username=username, password_hash=security.hash_password(password), role="admin"))
        log_event(db, "system", "user.bootstrap", username)
    elif not security.verify_password(password, u.password_hash) or not u.active or u.role != "admin" or u.locked_until:
        u.password_hash = security.hash_password(password)
        u.role, u.active, u.failed_logins, u.locked_until = "admin", True, 0, None
        u.session_version += 1
        log_event(db, "system", event, username)


def bootstrap_admin(db: Session) -> None:
    """Set up the login at every start.

    * ADMIN_PASSWORD set: that is the admin login (ADMIN_USERNAME, default "admin").
    * DEMO_MODE on and no ADMIN_PASSWORD: the demo-only login demo / astra-demo.
    * DEMO_MODE off: ADMIN_PASSWORD is required and the demo login is disabled.
    """
    username = os.getenv("ADMIN_USERNAME", "").strip() or "admin"
    password = os.getenv("ADMIN_PASSWORD", "")
    if not DEMO_MODE:
        if not password:
            raise RuntimeError("DEMO_MODE=false needs real credentials: set ADMIN_PASSWORD (and ADMIN_USERNAME).")
        if password == DEMO_PASSWORD or security.password_problems(password):
            raise RuntimeError("DEMO_MODE=false: ADMIN_PASSWORD must be at least 10 characters and not the demo password.")
    if demo_login_active():
        _set_admin(db, DEMO_USER, DEMO_PASSWORD, "user.demo_login_reset")
        log.warning("DEMO MODE (not for production): login with %s / %s", DEMO_USER, DEMO_PASSWORD)
    else:
        # switch off any demo account left over from an earlier demo run
        for u in db.query(User).filter(User.active.is_(True)).all():
            if security.verify_password(DEMO_PASSWORD, u.password_hash):
                u.active = False
                u.session_version += 1
                log_event(db, "system", "user.demo_login_disabled", u.username)
    if password:
        db.flush()
        _set_admin(db, username, password, "user.admin_password_from_env")
    db.commit()


def system_warnings() -> list[str]:
    mixed = []
    if telephony.status()["ready"] and sms.provider() == "demo" and BUSINESS["otp"]:
        mixed.append("Real phone calls are on but SMS is in demo mode: phone customers get no SMS code, so those calls "
                     "skip the code and are flagged for staff. Set SMS_PROVIDER (with its keys) or SMS_CALL_CODE=off.")
    return (mixed + providers.status()["warnings"] + security.key_warnings() + anchors.warnings()
            + sms.status()["warnings"] + telephony.status()["warnings"] + llm.status()["warnings"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with SessionLocal() as db:
        bootstrap_admin(db)
    st = providers.status()
    log.info("Astra Voice ready. Voice: %s | SMS: %s | Telephony: %s", st["active"], sms.provider(), telephony.provider())
    for w in system_warnings():
        log.warning(w)
    task = None
    if os.getenv("BACKGROUND_JOBS", "on").lower() not in ("off", "0", "false"):
        task = asyncio.create_task(jobs.run_forever(new_call, tick=workflow_schedules))
    yield
    if task:
        task.cancel()


app = FastAPI(title="Astra Voice", version="2.0.0", lifespan=lifespan)

# Every page and API answer carries these. The app loads nothing from other sites, so the policy is strict:
# no inline or third-party scripts, no framing (clickjacking), no plugins; the microphone only for this site.
SECURITY_HEADERS = {
    "Content-Security-Policy": ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data: blob:; media-src 'self' data: blob:; font-src 'self' data:; "
                                "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
                                "frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


MAX_JSON_BODY = 2 * 1024 * 1024        # the largest real form is a designed form with help in 11 languages
MAX_UPLOAD_BODY = 6 * 1024 * 1024      # a 5 MB PDF or recording, plus the multipart wrapping


class BodyLimit:
    """Refuse an oversized request before reading it: a few 40 MB bodies at once would exhaust the server's memory.
    A body sent without a length (chunked) is refused too; browsers and the phone networks always send one."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] in ("POST", "PUT", "PATCH", "DELETE"):
            h = dict(scope["headers"])
            limit = MAX_UPLOAD_BODY if h.get(b"content-type", b"").startswith(b"multipart/") else MAX_JSON_BODY
            length = h.get(b"content-length")
            problem = None
            if length is None and b"chunked" in h.get(b"transfer-encoding", b""):
                problem = (411, "Send the request with a Content-Length")
            elif length is not None and (not length.isdigit() or int(length) > limit):
                problem = (413, f"The request is larger than {limit // (1024 * 1024)} MB")
            if problem:
                return await JSONResponse({"detail": problem[1]}, status_code=problem[0],
                                          headers=SECURITY_HEADERS)(scope, receive, send)
        await self.app(scope, receive, send)


app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def bad_request_body(request: Request, exc: RequestValidationError):
    """FastAPI's default echoes the whole rejected body back; a hostile body (nested thousands deep, megabytes long)
    then crashes the error page itself, and the echo reflects attacker data. Answer with where and what, never the input."""
    parts = []
    for e in exc.errors()[:5]:
        where = ".".join(str(x) for x in e.get("loc", ()) if x != "body")[:60]
        parts.append(f"{where}: {str(e.get('msg', 'invalid'))[:120]}" if where else str(e.get("msg", "invalid"))[:120])
    return JSONResponse({"detail": "; ".join(parts) or "The request was not valid"}, status_code=422)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")   # records and personal data are never cached
    return response


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ------------------------------------------------------------------ auth
class Staff:
    def __init__(self, user: User):
        self.id, self.username, self.role = user.id, user.username, user.role


def current_staff(request: Request, db: Session = Depends(get_db)) -> Staff:
    token = request.cookies.get(COOKIE, "")
    body = security.read_session(token) if token else None
    if not body:
        raise HTTPException(401, "Please log in")
    user = db.get(User, body["u"])
    if not user or not user.active or user.session_version != body.get("v"):
        raise HTTPException(401, "Session expired, please log in again")
    if body.get("n") and db.get(RevokedSession, body["n"]):
        raise HTTPException(401, "You logged out of this session, please log in again")
    # Cookies are SameSite=Strict; state-changing requests must also carry a custom header,
    # which a cross-site form or image cannot send (CSRF defence in depth).
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    return Staff(user)


def require(perm: str):
    def dep(staff: Staff = Depends(current_staff)) -> Staff:
        if not security.can(staff.role, perm):
            raise HTTPException(403, f"Your role ({staff.role}) cannot do this")
        return staff
    return dep


def _secure_cookie(request: Request) -> bool:
    if SECURE_COOKIE == "auto":
        return request.url.scheme == "https" or os.getenv("PUBLIC_BASE_URL", "").startswith("https")
    return SECURE_COOKIE.lower() in ("1", "true", "yes", "on")


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat(timespec="seconds")


class LoginIn(BaseModel):
    username: str
    password: str


class _Recent:
    """Attempts in the last 15 minutes, by key. In memory, with a hard size cap (oldest keys go first), so a flood of
    made-up names or addresses costs constant time and memory. A restart forgets them, which only helps the user."""

    def __init__(self, window: int = 900, max_keys: int = 100_000):
        self.window, self.max_keys, self.lock = window, max_keys, threading.Lock()
        self.hits: "OrderedDict[tuple, list[float]]" = OrderedDict()

    def _fresh(self, key, now) -> list[float]:
        times = [t for t in self.hits.get(key, ()) if now - t < self.window]
        if times:
            self.hits[key] = times
        else:
            self.hits.pop(key, None)
        return times

    def reserve(self, limits: dict) -> bool:
        """Count one attempt against every key, unless any key is already at its limit. Done under one lock, so a
        burst of parallel guesses cannot all slip past the check before any of them is counted."""
        now = time.monotonic()
        with self.lock:
            if any(len(self._fresh(k, now)) >= n for k, n in limits.items()):
                return False
            for k in limits:
                self.hits.setdefault(k, []).append(now)
                self.hits.move_to_end(k)
            while len(self.hits) > self.max_keys:
                self.hits.popitem(last=False)
            return True

    def count(self, key) -> int:
        with self.lock:
            return len(self._fresh(key, time.monotonic()))

    def forget_one(self, key) -> None:
        with self.lock:
            if self.hits.get(key):
                self.hits[key].pop()

    def clear(self, key) -> None:
        with self.lock:
            self.hits.pop(key, None)


_LOGIN_FAILS = _Recent()   # per address and per (address, account): capped, oldest evicted first
# Per account, kept apart and never evicted: only real accounts are counted here, so it stays small, and a flood
# of made-up names from many addresses cannot push an account's count out and so dodge the last-resort lock.
_ACCOUNT_FAILS = _Recent(max_keys=10 ** 9)
LOGIN_FAILS_PER_ACCOUNT_AND_ADDRESS = int(os.getenv("LOGIN_FAILS_PER_ACCOUNT_AND_ADDRESS") or "5")
LOGIN_FAILS_PER_ADDRESS = int(os.getenv("LOGIN_FAILS_PER_ADDRESS") or "20")
LOGIN_FAILS_PER_ACCOUNT = int(os.getenv("LOGIN_FAILS_PER_ACCOUNT") or "50")


# Only these may tell us the visitor's address. The app listens on the server's loopback only (127.0.0.1:3005),
# reached through Caddy; inside Docker that arrives from the bridge gateway (172.16.0.0/12).
TRUSTED_PROXIES = [ipaddress.ip_network(n.strip()) for n in
                   (os.getenv("TRUSTED_PROXIES") or "127.0.0.0/8,::1/128,172.16.0.0/12").split(",") if n.strip()]


def _limit_key(addr: str) -> str:
    """IPv6 visitors are counted per /64: one connection is handed a whole /64 and could rotate through it."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return addr[:64]
    if ip.version == 6:
        if ip.ipv4_mapped:   # ::ffff:1.2.3.4 is the IPv4 visitor 1.2.3.4
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def _client_ip(request: Request) -> str:
    """The visitor's address. From a trusted proxy it is the last X-Forwarded-For entry, which Caddy itself appends;
    anything earlier in that header could be typed by the visitor."""
    peer = request.client.host if request.client else ""
    try:
        trusted = any(ipaddress.ip_address(peer) in net for net in TRUSTED_PROXIES)
    except ValueError:
        trusted = False
    fwd = request.headers.get("x-forwarded-for", "")
    addr = (fwd.split(",")[-1].strip() or peer) if trusted and fwd else peer
    return _limit_key(addr or "unknown")


_NO_USER_HASH = security.hash_password(secrets.token_urlsafe(16))   # matches nothing; costs the same as a real check


@app.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    name = body.username.strip()
    user = db.query(User).filter(User.username == name).first()
    now = datetime.now(timezone.utc)
    ip = _client_ip(request)
    demo = demo_login_active() and name == DEMO_USER   # the shared demo account: a typo must not lock the demo
    too_many = HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
    # Limits are per network address, so a stranger guessing cannot lock the real person out:
    # 5 wrong tries at one account from one address, or 20 at any accounts from one address.
    # The attempt is counted before the password is checked, so parallel guesses cannot overshoot; a success undoes it.
    if not demo and not _LOGIN_FAILS.reserve({("pair", ip, name): LOGIN_FAILS_PER_ACCOUNT_AND_ADDRESS,
                                              ("address", ip): LOGIN_FAILS_PER_ADDRESS}):
        raise too_many
    # An account under attack from many addresses at once (a botnet) is locked for everyone, as a last resort.
    if user and user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > now:
        raise too_many
    demo_refused = not DEMO_MODE and body.password == DEMO_PASSWORD
    # always do the (slow) hash, even for an unknown name: answering faster would tell an attacker who has an account
    good = security.verify_password(body.password, user.password_hash if user else _NO_USER_HASH)
    if demo_refused or not user or not user.active or not good:
        # (unknown names were counted too: same answers, no hints about which accounts exist)
        if not demo and user:
            _ACCOUNT_FAILS.reserve({name: 10 ** 9})
            if _ACCOUNT_FAILS.count(name) >= LOGIN_FAILS_PER_ACCOUNT:
                user.locked_until = now + timedelta(minutes=15)
        if user:
            log_event(db, user.username, "auth.failed", None, f"from {ip}")
            db.commit()
        raise HTTPException(401, "Wrong username or password")
    if not demo:
        _LOGIN_FAILS.clear(("pair", ip, name))
        _LOGIN_FAILS.forget_one(("address", ip))
    user.failed_logins, user.locked_until, user.last_login = 0, None, now
    log_event(db, user.username, "auth.login")
    db.commit()
    token = security.make_session(user.id, user.role, user.session_version)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=_secure_cookie(request),
                        max_age=security.SESSION_TTL, path="/")
    return {"username": user.username, "role": user.role}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """Ends this session on the server too, so a copied cookie stops working at once."""
    body = security.read_session(request.cookies.get(COOKIE, ""))
    if body and body.get("n") and not db.get(RevokedSession, body["n"]):
        now = datetime.now(timezone.utc)
        db.query(RevokedSession).filter(RevokedSession.expires_at < now).delete(synchronize_session=False)
        db.add(RevokedSession(nonce=body["n"], expires_at=datetime.fromtimestamp(body["exp"], timezone.utc)))
        db.commit()
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(staff: Staff = Depends(current_staff)):
    return {"username": staff.username, "role": staff.role,
            "permissions": sorted(security.PERMS[staff.role]), "demo_mode": DEMO_MODE}


class PasswordIn(BaseModel):
    current: str
    new: str


@app.post("/api/auth/password")
def change_password(body: PasswordIn, staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    user = db.get(User, staff.id)
    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > now:
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
    if not security.verify_password(body.current, user.password_hash):
        # someone guessing with a stolen session: same limit as the login page, then that session is ended
        user.failed_logins += 1
        if user.failed_logins >= 5:
            user.locked_until, user.failed_logins = now + timedelta(minutes=15), 0
            user.session_version += 1
            log_event(db, staff.username, "auth.password_guessing_locked")
            db.commit()
            raise HTTPException(429, "Too many wrong passwords. Log in again in 15 minutes.")
        log_event(db, staff.username, "auth.password_change_failed")
        db.commit()
        raise HTTPException(400, "Current password is wrong")
    if (p := security.password_problems(body.new)):
        raise HTTPException(400, p)
    user.password_hash = security.hash_password(body.new)
    user.session_version += 1
    log_event(db, staff.username, "auth.password_changed")
    db.commit()
    return {"ok": True, "relogin": True}


# ------------------------------------------------------------------ users (admin)
class UserIn(BaseModel):
    username: str
    password: str
    role: str = "agent"


class UserPatch(BaseModel):
    role: str | None = None
    active: bool | None = None
    password: str | None = None


def _user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "role": u.role, "active": u.active,
            "created_at": _iso(u.created_at), "last_login": _iso(u.last_login)}


@app.get("/api/users")
def list_users(staff: Staff = Depends(require("users")), db: Session = Depends(get_db)):
    return [_user_out(u) for u in db.query(User).order_by(User.created_at).all()]


@app.post("/api/users")
def create_user(body: UserIn, staff: Staff = Depends(require("users")), db: Session = Depends(get_db)):
    if body.role not in security.ROLES:
        raise HTTPException(400, f"role must be one of {', '.join(security.ROLES)}")
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,40}", body.username):
        raise HTTPException(400, "username: 3-40 letters, digits, dot, dash or underscore")
    taken = HTTPException(409, "username already exists (names differing only in capital letters count as the same)")
    if db.query(User).filter(func.lower(User.username) == body.username.lower()).first():
        raise taken
    if (p := security.password_problems(body.password)):
        raise HTTPException(400, p)
    u = User(username=body.username, password_hash=security.hash_password(body.password), role=body.role)
    db.add(u)
    log_event(db, staff.username, "user.create", body.username, body.role)
    try:
        db.commit()
    except IntegrityError:   # another admin created the same name a moment ago
        db.rollback()
        raise taken
    return _user_out(u)


@app.patch("/api/users/{user_id}")
def update_user(user_id: str, body: UserPatch, staff: Staff = Depends(require("users")), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == staff.id and (body.active is False or (body.role and body.role != "admin")):
        raise HTTPException(400, "You cannot deactivate or demote yourself")
    if body.role:
        if body.role not in security.ROLES:
            raise HTTPException(400, "unknown role")
        u.role = body.role
    if body.active is not None:
        u.active = body.active
    if body.password:
        if (p := security.password_problems(body.password)):
            raise HTTPException(400, p)
        u.password_hash = security.hash_password(body.password)
    u.session_version += 1   # any change logs the user out everywhere
    log_event(db, staff.username, "user.update", u.username,
              json.dumps({k: v for k, v in body.model_dump().items() if v is not None and k != "password"}))
    db.commit()
    return _user_out(u)


# ------------------------------------------------------------------ system
@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def config(request: Request):
    public = {"business_name": BUSINESS_NAME, "demo_mode": DEMO_MODE,
              "demo_login": {"username": DEMO_USER, "password": DEMO_PASSWORD} if demo_login_active() else None}
    if not _signed_in(request):   # the login page needs only this; providers and settings are for staff
        return public
    return {
        "business_name": BUSINESS_NAME,
        "demo_mode": DEMO_MODE,
        "demo_login": {"username": DEMO_USER, "password": DEMO_PASSWORD} if demo_login_active() else None,
        "provider": providers.status(),
        "sms": sms.status(),
        "telephony": telephony.status(),
        "conversation_model": {**{k: v for k, v in llm.status().items() if k != "warnings"},
                               "usage": BRAIN.usage() if hasattr(BRAIN, "usage") else None},
        "retention_days": jobs.RETENTION_DAYS,
        "languages": [{"code": c, "name": LANG_NAMES[c], "locale": SPEECH_LOCALES[c], "review": REVIEW[c]} for c in LANGS],
    }


def _signed_in(request: Request) -> bool:
    body = security.read_session(request.cookies.get(COOKIE, ""))
    if not body:
        return False
    with SessionLocal() as db:
        u = db.get(User, body.get("u"))
        return bool(u and u.active and u.session_version == body.get("v") and not db.get(RevokedSession, body.get("n") or ""))


@app.get("/api/system/warnings")
def warnings(staff: Staff = Depends(current_staff)):
    return {"warnings": system_warnings()}


# ------------------------------------------------------------------ customers
def _customer_out(c: Customer) -> dict:
    kyc = [x for x in c.calls if (x.flow or "kyc") != "form"]
    last = kyc[0] if kyc else None
    corrections = len(last.state.get("corrections", [])) if last else 0
    pending_cb = next((cb for cb in c.callbacks if cb.status == "scheduled"), None)
    sensitive = DEMO_MODE  # outside demo mode, staff screens never show DOB / PAN / full phone
    return {
        "id": c.id, "name": c.name, "phone": c.phone if sensitive else security.mask_phone(c.phone),
        "language": c.language,
        "date_of_birth": c.date_of_birth if sensitive else "hidden",
        "pan_last4": c.pan_last4 if sensitive else "hidden",
        "address": c.address, "purpose": c.purpose, "status": c.status,
        "last_call": {"id": last.id, "status": last.status, "started_at": _iso(last.started_at),
                      "corrections": corrections, "workflow": (last.state.get("wf") or {}).get("name")} if last else None,
        "callback_due": _iso(pending_cb.due_at) if pending_cb else None,
        "call_count": len(kyc),
    }


@app.get("/api/customers")
def list_customers(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return [_customer_out(c) for c in db.query(Customer).filter(Customer.id != GUEST_ID).order_by(Customer.created_at).all()]


@app.get("/api/customers/{customer_id}")
def get_customer(customer_id: str, staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    cust = db.get(Customer, customer_id)
    if not cust:
        raise HTTPException(404, "Customer not found")
    return _customer_out(cust)


@app.delete("/api/customers/{customer_id}")
def erase_customer(customer_id: str, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    """DPDP right to erasure: delete the customer, their calls, transcripts and callbacks."""
    cust = db.get(Customer, customer_id)
    if not cust:
        raise HTTPException(404, "Customer not found")
    n = len(cust.calls)
    call_ids = [c.id for c in cust.calls]
    if call_ids:
        db.query(SmsLog).filter(SmsLog.call_id.in_(call_ids)).delete(synchronize_session=False)
    db.delete(cust)
    log_event(db, staff.username, "customer.erased", customer_id, f"{n} call(s) deleted")
    db.commit()
    return {"ok": True, "calls_deleted": n}


AUTO = "auto"   # customer language "auto" = pick by location (server/locality.py)
_LANG_ALIASES = {"kannada": "kn", "hindi": "hi", "english": "en", "tamil": "ta", "telugu": "te", "marathi": "mr",
                 "bengali": "bn", "bangla": "bn", "gujarati": "gu", "malayalam": "ml", "punjabi": "pa", "panjabi": "pa",
                 "odia": "or", "oriya": "or", "od": "or", "auto": "auto", "location": "auto", **{c: c for c in LANGS}}


# invisible characters pasted from spreadsheets, and direction overrides that make "Ravi Kumar" display as "RaviramuK"
_CONTROL = re.compile(r"[\x00-\x1f\x7f\u200e\u200f\u202a-\u202e\u2066-\u2069\ufffe\uffff]")
CSV_CELL_CAPS = {"name": 120, "address": 500, "purpose": 200}


def _parse_dob(value: str) -> str | None:
    value = value.strip()
    for pat, order in ((r"^(\d{4})-(\d{1,2})-(\d{1,2})$", "ymd"), (r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$", "dmy")):
        m = re.match(pat, value)
        if m:
            a, b, c = m.groups()
            y, mo, d = (a, b, c) if order == "ymd" else (c, b, a)
            try:
                born = datetime(int(y), int(mo), int(d))
            except ValueError:
                return None
            # a customer is born after 1900 and is not from the future
            return born.strftime("%Y-%m-%d") if 1900 <= born.year and born <= datetime.now() else None
    return None


@app.post("/api/customers/upload")
async def upload_customers(file: UploadFile = File(...), staff: Staff = Depends(require("admin")),
                           db: Session = Depends(get_db)):
    data = await file.read(MAX_CSV_BYTES + 1)
    if len(data) > MAX_CSV_BYTES:
        raise HTTPException(413, "CSV is larger than 1 MB")
    raw = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    required = {"name", "phone", "language", "date_of_birth", "pan_last4", "address"}
    headers = {h.strip().lower() for h in (reader.fieldnames or [])}
    if headers & FORBIDDEN_CSV:
        raise HTTPException(400, "Remove the Aadhaar / full PAN column. Astra stores only PAN last 4 and never Aadhaar.")
    if not required <= headers:
        raise HTTPException(400, f"CSV must have columns: {', '.join(sorted(required))}")
    added, errors, new = 0, [], []
    known = {h for (h,) in db.query(Customer.phone_hash).filter(Customer.id != GUEST_ID)}
    for i, row in enumerate(reader, start=2):
        if added >= MAX_CSV_ROWS:
            errors.append(f"Stopped after {MAX_CSV_ROWS} rows")
            break
        row = {k.strip().lower(): _CONTROL.sub(" ", v if isinstance(v, str) else "").strip() for k, v in row.items() if k}
        lang = _LANG_ALIASES.get(row["language"].lower())
        dob = _parse_dob(row["date_of_birth"])
        pan = re.sub(r"\D", "", row["pan_last4"])[-4:]
        if not row["name"] or not lang or not dob or len(pan) != 4 or not row["address"]:
            errors.append(f"Row {i}: check name, language (en/hi/kn/ta/te/mr/bn/gu/ml/pa/or or auto), date_of_birth (YYYY-MM-DD) and 4-digit pan_last4")
            continue
        phone = security.indian_mobile(row["phone"])
        if not phone:
            errors.append(f"Row {i}: phone must be a 10-digit Indian mobile number")
            continue
        if security.phone_index(phone) in known:
            errors.append(f"Row {i}: {security.mask_phone(phone)} is already on the list; not added again")
            continue
        too_long = [k for k, cap in CSV_CELL_CAPS.items() if len(row.get(k) or "") > cap]
        if too_long:
            errors.append(f"Row {i}: {', '.join(too_long)} too long (name up to {CSV_CELL_CAPS['name']} characters, "
                          f"address up to {CSV_CELL_CAPS['address']})")
            continue
        known.add(security.phone_index(phone))
        address, red = nlu.redact(row["address"])
        if red:
            errors.append(f"Row {i}: an Aadhaar/PAN number in the address was masked")
        c = Customer(name=row["name"], language=lang, date_of_birth=dob, pan_last4=pan, address=address,
                     purpose=row.get("purpose") or "KYC confirmation")
        c.set_phone(phone)
        db.add(c)
        new.append(c)
        added += 1
    queued = 0
    wf = _armed("trigger.csv_upload", db)
    if wf and new:
        db.flush()
        for c in new:
            queued += bool(jobs.schedule_callback(db, c, "workflow", flow=workflows.FLOW_PREFIX + wf.id, minutes=0))
    log_event(db, staff.username, "customers.upload", None, f"{added} added" + (f", {queued} queued for {wf.name}" if wf else ""))
    db.commit()
    return {"added": added, "errors": errors[:20], "queued": queued, "workflow": wf.name if wf else None}


@app.post("/api/demo/reset")
def demo_reset(staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    if not DEMO_MODE:
        raise HTTPException(403, "Reset is only available in DEMO_MODE")
    reset(db)
    log_event(db, staff.username, "demo.reset")
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ paper forms (form-filling help)
def _form_out(f: FormDoc) -> dict:
    return {**f.as_engine_dict(), "filename": f.filename, "active": f.active, "uploaded_by": f.uploaded_by,
            "created_at": _iso(f.created_at), "source": f.source or "pdf", "updated_by": f.updated_by}


@app.get("/api/forms")
def list_forms(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return [_form_out(f) for f in db.query(FormDoc).filter(FormDoc.active.is_(True)).order_by(FormDoc.code, FormDoc.created_at).all()]


@app.post("/api/forms/upload")
def upload_form(file: UploadFile = File(...), staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    data = file.file.read(forms.MAX_PDF_BYTES + 1)
    if len(data) > forms.MAX_PDF_BYTES:
        raise HTTPException(413, "The PDF is larger than 5 MB")
    try:
        parsed = forms.parse_pdf(data)
    except forms.FormError as e:
        raise HTTPException(400, str(e))
    used = {f.code: f for f in db.query(FormDoc).filter(FormDoc.active.is_(True)).all()}
    replaced = False
    if parsed["code"] and parsed["code"] in used:   # a new version of Form A replaces the old one
        used[parsed["code"]].active = False
        replaced = True
    f = FormDoc(code=parsed["code"], title=parsed["title"], filename=Path(file.filename or "form.pdf").name[:120], pdf=data,
                fields_json=json.dumps(parsed["fields"], ensure_ascii=False), uploaded_by=staff.username)
    db.add(f)
    db.flush()
    log_event(db, staff.username, "form.upload", f.id, f"{f.code} {f.title}, {len(parsed['fields'])} boxes")
    db.commit()
    return {**_form_out(f), "replaced": replaced}


@app.delete("/api/forms/{form_id}")
def remove_form(form_id: str, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    f = db.get(FormDoc, form_id)
    if not f:
        raise HTTPException(404, "Form not found")
    f.active = False
    log_event(db, staff.username, "form.remove", form_id, f.title)
    db.commit()
    return {"ok": True}


@app.get("/api/forms/{form_id}/pdf")
def form_pdf(form_id: str, staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    f = db.get(FormDoc, form_id)
    if not f:
        raise HTTPException(404, "Form not found")
    return Response(f.pdf, media_type="application/pdf",
                    headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"})


# ------------------------------------------------------------------ calls
class StartCall(BaseModel):
    customer_id: str = GUEST_ID
    language: str | None = None
    channel: str = "browser"   # browser | phone
    flow: str = "kyc"          # kyc = we call the customer | form = the customer calls us (menu: form help or KYC)


class TurnIn(BaseModel):
    text: str = ""
    confidence: float | None = None
    silence: bool = False
    # Barge-in: index of the clause (say.clauses) Astra was speaking when the customer
    # talked over it. None = Astra finished speaking before the customer answered.
    interrupted_at: int | None = Field(default=None, ge=0, le=500)


def _reply(call: Call, utt: dict, note: str | None = None) -> dict:
    s = call.state
    return {
        "note": note,
        "call_id": call.id,
        "say": _say_out(utt),
        "lang": s["lang"],
        "locale": SPEECH_LOCALES[s["lang"]],
        "step": s["step"],
        "ended": s["ended"],
        "status": s["status"],
        "slow": bool(s.get("slow")),
        "assisted": bool(s.get("assisted")),
        "digression": bool((s.get("digression") or {}).get("active")),
        "barge_in": bool(s.get("barge_in_ok", True)),
        "lang_source": s.get("lang_source"),
        "form": form_agent.progress(s) if s.get("flow") == "form" else None,
        "private": bool(note and note.startswith("Private number")),   # the call screen hides what was said
    }


def _say_out(utt: dict) -> dict:
    """What the client needs to speak a line: the text versions plus clause boundaries."""
    return {"text": utt["text"], "roman": utt["roman"], "en": utt["en"],
            "clauses": [{k: c[k] for k in ("text", "roman", "en")} for c in utt.get("clauses", [])]}


def _add_turn(call: Call, speaker: str, text: str, text_en: str | None,
              lang: str, step: str | None, confidence: float | None = None, kind: str = "kyc") -> None:
    seq = len(call.turns) + 1
    prev = call.turns[-1].hash if call.turns and call.turns[-1].hash else audit.GENESIS
    at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    h = audit.turn_hash(prev, call.id, seq, speaker, text, at)
    call.turns.append(Turn(seq=seq, speaker=speaker, text=text, text_en=text_en, lang=lang, step=step,
                           confidence=None if confidence is None else f"{confidence:.2f}",
                           at_iso=at, prev_hash=prev, hash=h, kind=kind))


def _chain(call: Call) -> dict:
    turns = [{"seq": t.seq, "speaker": t.speaker, "text": t.text, "at": t.at_iso,
              "prev_hash": t.prev_hash, "hash": t.hash} for t in call.turns]
    if any(t["hash"] is None for t in turns):
        return {"valid": None, "reason": "record predates audit chain"}
    return audit.verify_chain(call.id, turns)


def _on_ended(db: Session, call: Call) -> None:
    """Call just ended: anchor the audit head, schedule a callback, notify the CRM."""
    chain = _chain(call)
    if chain.get("valid") and not call.anchored:
        try:
            anchors.anchor(call.id, chain["head"], chain["turns"])
            call.anchored = True
        except Exception as e:
            log.error("Could not anchor call %s: %s", call.id, e)
    source = STATUS_OK_FOR_CALLBACK.get(call.status)
    st = call.state
    wf = st.get("wf")
    if wf:   # a workflow call: its 'When the call ends' actions decide; without one, retry like a KYC call
        workflows.ended_outside(st)
        call.state = st
        _run_effects(db, call)
        has_event = any(n["type"] == "event.call_ended" for n in wf["graph"]["nodes"])
        if source and not has_event and call.customer_id != GUEST_ID:
            jobs.schedule_callback(db, call.customer, source, flow=workflows.FLOW_PREFIX + wf["id"])
    elif call.flow == "form":   # the customer called us: ring back only if they asked, and only a known number
        if call.status == dialogue.STATUS_CALLBACK and call.customer_id != GUEST_ID:
            jobs.schedule_callback(db, call.customer, source, flow="form")
    elif source:
        jobs.schedule_callback(db, call.customer, source)
    payload = jobs.crm_payload(call, f"{os.getenv('PUBLIC_BASE_URL', '')}/record.html?id={call.id}")
    if os.getenv("CRM_WEBHOOK_URL"):
        threading.Thread(target=jobs.send_crm, args=(payload,), daemon=True).start()


def _finish(db: Session, call: Call) -> None:
    s = call.state
    call.status = s["status"]
    if s["ended"] and not call.ended_at:
        call.ended_at = datetime.now(timezone.utc)
        if call.flow != "form" and call.customer_id != GUEST_ID:
            call.customer.status = (s.get("wf") or {}).get("customer_status") or s["status"]
        db.flush()
        _on_ended(db, call)


def _get_call(db: Session, call_id: str) -> Call:
    call = db.get(Call, call_id)
    if not call:
        raise HTTPException(404, "Call not found")
    return call


def new_call(db: Session, cust: Customer, channel: str, by: str, language: str | None = None, flow: str = "kyc") -> Call:
    return _start(db, cust, channel, by, language, flow)[0]


def _engine_customer(call: Call) -> dict:
    info = call.customer.as_engine_dict()
    if call.customer_id == GUEST_ID:
        info["name"] = ""   # greeted without a name
    return info


def _call_forms(db: Session, state: dict) -> list[dict]:
    """Active forms, plus the one this call is about if an admin replaced it meanwhile."""
    rows = db.query(FormDoc).filter((FormDoc.active.is_(True)) | (FormDoc.id == state.get("form_id"))).order_by(FormDoc.code, FormDoc.created_at).all()
    return [f.as_engine_dict() for f in rows]


def _start(db: Session, cust: Customer, channel: str, by: str, language: str | None = None,
           flow: str = "kyc") -> tuple[Call, dict]:
    info = cust.as_engine_dict()
    want = language if (language in LANGS or language == AUTO) else cust.language
    if want == AUTO:   # "Auto (by location)": the language of the customer's area
        info["language"], why = locality.guess(cust.address, cust.phone)
        info.update(lang_auto=True, lang_source=f"{LANG_NAMES[info['language']]}, chosen automatically {why}")
    else:
        info["language"] = want if want in LANGS else "en"
    # id must exist before the first turn is hashed (the default is only applied on flush)
    call = Call(id=_new_id(), customer=cust, provider=providers.status()["active"], channel=channel, started_by=by,
                flow=flow)
    if flow.startswith(workflows.FLOW_PREFIX):
        wf = db.get(Workflow, flow[len(workflows.FLOW_PREFIX):])
        if not wf:
            raise HTTPException(404, "Workflow not found")
        if workflows.validate(wf.graph):
            raise HTTPException(400, f"Workflow '{wf.name}' has problems: open it in the builder and fix them first")
        db.add(call)
        state, utt = workflows.start(wf.as_engine_dict(), info, BUSINESS, otp_sender=_otp_sender(db, call),
                                     inbound=by == "inbound")
        state, utt = _handover(db, call, state, utt, info)
    elif flow == "form":
        if cust.id == GUEST_ID:
            info["name"] = ""
        state, utt = form_agent.start(info, BUSINESS, _call_forms(db, {}))
    else:
        state, utt = dialogue.start(info, BUSINESS)
    call.state = state
    db.add(call)
    _add_turn(call, "agent", utt["text"], utt["en"], state["lang"], state["step"], kind="form" if call.flow == "form" else "kyc")
    _run_effects(db, call)
    if state.get("ended"):
        _finish(db, call)
    db.flush()
    return call, utt


def _handover(db: Session, call: Call, state: dict, utt: dict, info: dict) -> tuple[dict, dict]:
    """A workflow reached 'Full KYC script' or 'Form-filling help': the built-in conversation takes the call."""
    wf = state.get("wf") or {}
    to = wf.get("handover")
    if not to:
        return state, utt
    info = {**info, "language": state["lang"]}
    if to == "form":
        new_state, first = form_agent.start(info, BUSINESS, _call_forms(db, {}))
    else:
        new_state, first = dialogue.start(info, BUSINESS)
    wf.pop("handover", None)
    wf.pop("handover_intro", None)
    new_state["wf"] = wf          # keeps the workflow's after-call actions
    for k in ("consent_at", "verification", "dob_heard", "pan_heard"):
        if state.get(k) and k in new_state:
            new_state[k] = state[k]
    call.flow = to
    return new_state, (join(utt, first) if utt.get("text") else first)


SMS_CODES_PER_HOUR = int(os.getenv("SMS_CODES_PER_HOUR") or "5")


def _codes_sent_lately(db: Session, customer_id: str) -> int:
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    return (db.query(SmsLog).join(Call, SmsLog.call_id == Call.id)
            .filter(Call.customer_id == customer_id, SmsLog.status == "sent", SmsLog.at >= since.replace(tzinfo=None)).count())


def _otp_sender(db: Session, call: Call):
    """Generate a one-time code, keep only its hash in the call state, and SMS it."""
    def send(state: dict) -> bool:
        if not sms.status()["ready"]:
            return False
        if sms.provider() == "demo" and call.channel != "browser":
            # a real phone customer cannot read the demo outbox: say the code could not be sent (staff double-check)
            db.add(SmsLog(call_id=call.id, to_masked=security.mask_phone(call.customer.phone),
                          body="Not sent: SMS is in demo mode, so a phone customer cannot receive a code",
                          provider="demo", status="failed"))
            return False
        if call.customer_id != GUEST_ID and _codes_sent_lately(db, call.customer_id) >= SMS_CODES_PER_HOUR:
            # restarted calls must not text one person again and again; the call goes on without a code and is flagged
            db.add(SmsLog(call_id=call.id, to_masked=security.mask_phone(call.customer.phone),
                          body=f"Not sent: {SMS_CODES_PER_HOUR} codes already sent to this person in the last hour",
                          provider="limit", status="limit"))
            state["otp_limited"] = True   # the conversation ends the call for staff instead of skipping the code
            return False
        code = f"{secrets.randbelow(10000):04d}"
        salt = secrets.token_hex(8)
        state.update(otp_salt=salt, otp_hash=dialogue.otp_hash(salt, code), otp_expires=dialogue.otp_expiry())
        text = sms.body(code, BUSINESS_NAME)
        ok, info = sms.send(call.customer.phone, text)
        stored = text if sms.provider() == "demo" else text.replace(code, "****")
        db.add(SmsLog(call_id=call.id, to_masked=security.mask_phone(call.customer.phone), body=stored,
                      provider=info, status="sent" if ok else "failed"))
        return ok
    return send


@app.post("/api/calls")
def start_call(body: StartCall, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    if body.flow not in ("kyc", "form") and not body.flow.startswith(workflows.FLOW_PREFIX):
        raise HTTPException(400, "flow must be kyc, form or flow:<workflow id>")
    if body.customer_id == GUEST_ID:
        if body.flow != "form" or body.channel == "phone":   # workflows need a customer record too
            raise HTTPException(400, "Choose a customer for this call")
        cust = guest(db)
    else:
        cust = db.get(Customer, body.customer_id)
    if not cust:
        raise HTTPException(404, "Customer not found")
    if body.channel == "phone":
        tst = telephony.status()
        if not tst["ready"]:
            raise HTTPException(400, "Phone calls are not configured (TELEPHONY_PROVIDER). Use the browser call.")
        call = new_call(db, cust, tst["provider"], staff.username, body.language, body.flow)
        ok, ref = telephony.place_call(cust.phone, call.id)
        if not ok:
            st = call.state
            st.update(ended=True, status=dialogue.STATUS_NO_ANSWER, step="ended", ended_reason=f"Dial failed: {ref}")
            call.state = st
            _finish(db, call)
            db.commit()
            raise HTTPException(502, f"Could not place the call: {ref}")
        call.channel_ref = ref
        log_event(db, staff.username, "call.phone_started", call.id)
        db.commit()
        return {"call_id": call.id, "channel": call.channel, "status": call.status}
    call, first = _start(db, cust, "browser", staff.username, body.language, body.flow)
    log_event(db, staff.username, "call.started", call.id)
    db.commit()
    return _reply(call, first)


def _process_turn(db: Session, call: Call, text: str, confidence: float | None, silence: bool,
                  interrupted_at: int | None = None) -> tuple[dict, str]:
    state = call.state
    if state.get("ended"):
        raise HTTPException(409, "Call has already ended")
    lang_before, step_before = state["lang"], state["step"]
    raw = (text or "").strip()
    if call.flow == "form":
        heard, private = form_agent.safe_transcript(raw, state) if raw and not silence else ("(silence)", False)
        state, utt, note = form_agent.handle(state, _engine_customer(call), BUSINESS, _call_forms(db, state), raw,
                                             confidence, silence, interrupted_at, BRAIN)
        if private:
            state.setdefault("redactions", []).append("private")
        _add_turn(call, "customer", heard, note, lang_before, step_before, confidence, kind=state["turn_kind"])
        if state.get("flow") != "form":   # the customer chose option 2: from here on this is a KYC call
            call.flow = "kyc"
        _add_turn(call, "agent", utt["text"], utt["en"], state["lang"], state["step"], kind=call.flow)
        call.state = state
        _finish(db, call)
        return utt, note
    is_wf = (call.flow or "").startswith(workflows.FLOW_PREFIX)
    if is_wf:
        state, utt, note = workflows.handle(state, call.customer.as_engine_dict(), BUSINESS, raw, confidence, silence,
                                            otp_sender=_otp_sender(db, call))
    else:
        state, utt, note = dialogue.handle(state, call.customer.as_engine_dict(), BUSINESS, raw, confidence, silence,
                                           otp_sender=_otp_sender(db, call), interrupted_at=interrupted_at,
                                           model=BRAIN)
    if silence or not raw:
        heard = "(silence)"
    elif step_before == "otp":
        heard = "[call code spoken: 4 digits, not stored]" if len(nlu.digit_string(raw)) == 4 else "[call code attempt, not stored]"
    else:
        heard, red = nlu.redact(raw)
        if red:
            state.setdefault("redactions", []).extend(red)
            note = f"{note} (redacted {', '.join(sorted(set(red)))})"
    # Side-conversation turns are tagged so reviewers can tell them from the KYC flow.
    _add_turn(call, "customer", heard, note, lang_before, step_before, confidence, kind=state.get("turn_kind", "kyc"))
    if is_wf:
        state, utt = _handover(db, call, state, utt, _engine_customer(call))
    if not state.get("ended") and sum(t.speaker == "customer" for t in call.turns) >= MAX_CALL_TURNS:
        # "never hang up on someone still talking" needs a ceiling: hand the call to staff instead of going on forever
        utt = line("handoff", state["lang"], business=BUSINESS_NAME)
        state.update(ended=True, status=dialogue.STATUS_NEEDS_HUMAN, step="ended",
                     ended_reason=f"Call reached {MAX_CALL_TURNS} customer turns without finishing")
        note = f"{note}; turn limit reached, handed to staff"
    agent_kind = "digression" if (state.get("digression") or {}).get("active") else ("form" if call.flow == "form" else "kyc")
    _add_turn(call, "agent", utt["text"], utt["en"], state["lang"], state["step"], kind=agent_kind)
    call.state = state
    _run_effects(db, call)
    _finish(db, call)
    return utt, note


MAX_CALL_TURNS = int(os.getenv("MAX_CALL_TURNS") or "60")

_CALL_LOCKS: "weakref.WeakValueDictionary[str, threading.Lock]" = weakref.WeakValueDictionary()
_CALL_LOCKS_GUARD = threading.Lock()


def _call_lock(call_id: str) -> threading.Lock:
    """One turn at a time per call. A double-click or a retried webhook would otherwise read the same state twice
    and write two audit lines with the same sequence number, breaking the record's hash chain."""
    with _CALL_LOCKS_GUARD:
        lock = _CALL_LOCKS.get(call_id)
        if lock is None:
            lock = _CALL_LOCKS[call_id] = threading.Lock()
        return lock


@app.post("/api/calls/{call_id}/turn")
def call_turn(call_id: str, body: TurnIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    with _call_lock(call_id):
        call = _get_call(db, call_id)
        utt, note = _process_turn(db, call, body.text, body.confidence, body.silence, body.interrupted_at)
        db.commit()
        return _reply(call, utt, note)


def _hangup(db: Session, call: Call, reason: str = "Call ended before completion; retry later") -> None:
    state = call.state
    if not state.get("ended"):
        if call.flow == "form" and state.get("explained"):   # they got help and hung up: normal
            state.update(ended=True, status=dialogue.STATUS_COMPLETED, step="ended", ended_reason="Customer hung up after getting form help")
            call.state = state
            return _finish(db, call)
        state.update(ended=True, status=dialogue.STATUS_NO_ANSWER, step="ended", ended_reason=reason)
        call.state = state
        _finish(db, call)


@app.post("/api/calls/{call_id}/hangup")
def hangup(call_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    with _call_lock(call_id):
        call = _get_call(db, call_id)
        _hangup(db, call)
        db.commit()
        return {"status": call.status}


@app.get("/api/calls/{call_id}/sms")
def call_sms(call_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Demo only: the SMS 'received' by the customer's phone, shown in the call simulator."""
    _get_call(db, call_id)   # 404 for a call that does not exist
    if sms.provider() != "demo":
        return []
    return [{"to": m.to_masked, "body": m.body, "at": _iso(m.at), "status": m.status}
            for m in db.query(SmsLog).filter(SmsLog.call_id == call_id).order_by(SmsLog.id).all()]


def _record(db: Session, call: Call) -> dict:
    s, c = call.state, call.customer
    dur = None
    if call.ended_at and call.started_at:
        dur = round((call.ended_at.replace(tzinfo=None) - call.started_at.replace(tzinfo=None)).total_seconds())

    def field(name: str) -> dict:
        corr = next((x for x in s.get("corrections", []) if x["field"] == name), None)
        return {"on_record": getattr(c, name), "result": s.get("fields", {}).get(name),
                "corrected_to": corr["new"] if corr else None}

    chain = _chain(call)
    anchor = anchors.check(call.id, chain.get("head")) if chain.get("valid") else {"anchored": False, "matches": None}
    if chain.get("valid") is False:
        integrity = "tampered"
    elif chain.get("valid") is None:
        integrity = "legacy (no hash chain)"
    elif anchor["anchored"] and anchor["matches"]:
        integrity = "intact and anchored"
    elif anchor["anchored"]:
        integrity = "head does not match anchor"
    elif call.ended_at:
        integrity = "intact, not anchored"
    else:
        integrity = "in progress"

    form = None
    if call.flow == "form":
        doc = db.get(FormDoc, s.get("form_id") or "")
        form = {**form_agent.progress(s), **({k: v for k, v in doc.as_engine_dict().items() if k != "id"} if doc else {})}
    return {
        "call_id": call.id,
        "flow": call.flow or "kyc",
        "form": form,
        "workflow": {"id": s["wf"]["id"], "name": s["wf"]["name"], "answers": s["wf"].get("vars", {}),
                     "steps": [workflows.BLOCKS[n["type"]]["label"] for i in s["wf"].get("path", [])
                               for n in s["wf"]["graph"]["nodes"] if n["id"] == i]} if s.get("wf") else None,
        "business": BUSINESS_NAME,
        "customer": {"id": c.id, "name": c.name, "phone": security.mask_phone(c.phone), "language": c.language,
                     "purpose": "Form help" if call.flow == "form" else c.purpose},
        "status": call.status,
        "ended_reason": s.get("ended_reason"),
        "started_at": _iso(call.started_at),
        "ended_at": _iso(call.ended_at),
        "duration_seconds": dur,
        "voice_provider": call.provider,
        "channel": call.channel,
        "started_by": call.started_by,
        "final_language": s.get("lang"),
        "language_source": s.get("lang_source"),
        "consent": {"given": bool(s.get("consent_at")), "at": s.get("consent_at"),
                    "notice": "purpose, retention, grievance contact and right to stop were read out"},
        "verification": {"result": s.get("verification"), "dob_heard": s.get("dob_heard"),
                         "pan_heard": s.get("pan_heard"), "sms_code": (s.get("otp") or {}).get("status")},
        "assisted": s.get("assisted"),
        "accessibility": {"slow_speech": bool(s.get("slow")), "callback_requested": bool(s.get("callback"))},
        "redactions": s.get("redactions", []),
        "fields": {"name": field("name"), "address": field("address")},
        "corrections": s.get("corrections", []),
        "transcript": [{"seq": t.seq, "at": _iso(t.at), "speaker": t.speaker, "lang": t.lang, "step": t.step,
                        "kind": t.kind or "kyc",
                        "text": t.text, "english": t.text_en, "confidence": t.confidence} for t in call.turns],
        "turn_taking": {"barge_ins": s.get("barge_ins", 0), "side_conversations": s.get("side_turns_total", 0),
                        "model_turns": s.get("model_turns", 0)},
        "moods": s.get("moods", []),
        "audit": {**chain, "anchor": anchor, "integrity": integrity},
        "disclaimer": "Form-filling help. Astra explains the boxes; the customer writes the answers on paper and they are not collected."
        if call.flow == "form" else "Recorded confirmation and follow-up layer. Does not replace SEBI in-person verification (IPV) or official KYC.",
    }


@app.get("/api/calls/{call_id}")
def get_call(call_id: str, staff: Staff = Depends(require("records")), db: Session = Depends(get_db)):
    return _record(db, _get_call(db, call_id))


@app.get("/api/calls/{call_id}/download")
def download_call(call_id: str, format: str = "json", staff: Staff = Depends(require("records")),
                  db: Session = Depends(get_db)):
    rec = _record(db, _get_call(db, call_id))
    log_event(db, staff.username, "record.download", call_id, format)
    db.commit()
    name = f"astra-call-{call_id}"
    if format == "txt":
        lines = [
            f"Astra Voice call record: {rec['business']}",
            f"Call ID: {rec['call_id']}  Channel: {rec['channel']}  Started by: {rec['started_by']}",
            f"Customer: {rec['customer']['name']} ({rec['customer']['phone']}), language {rec['customer']['language']}",
            f"Started: {rec['started_at']}   Ended: {rec['ended_at']}   Duration: {rec['duration_seconds']} s",
            f"Final status: {rec['status']} ({rec['ended_reason']})",
            f"Consent: {'given at ' + rec['consent']['at'] if rec['consent']['given'] else 'not given'}",
            f"Verification: {rec['verification']['result']}  SMS code: {rec['verification']['sms_code']}",
            f"Assisted call: {rec['assisted']['helper'] if rec['assisted'] else 'no'}",
            f"Name: {rec['fields']['name']['result']}" + (f" -> {rec['fields']['name']['corrected_to']}" if rec['fields']['name']['corrected_to'] else ""),
            f"Address: {rec['fields']['address']['result']}" + (f" -> {rec['fields']['address']['corrected_to']}" if rec['fields']['address']['corrected_to'] else ""),
            f"Audit: {rec['audit']['integrity']} (head {rec['audit'].get('head')})",
            "", "Transcript:",
        ]
        if rec["form"]:   # a form-help call has no identity check or KYC fields
            f = rec["form"]
            lines = lines[:6] + [f"Form: {f.get('code', '')} {f.get('title', 'not chosen')}",
                                 f"Boxes explained: {', '.join(map(str, f['explained'])) or 'none'}"] + lines[-3:]
        for t in rec["transcript"]:
            who = "AGENT" if t["speaker"] == "agent" else "CUSTOMER"
            lines.append(f"[{t['at']}] {who} ({t['lang']}): {t['text']}")
            if t["english"] and t["english"] != t["text"]:
                lines.append(f"    EN: {t['english']}")
        lines += ["", rec["disclaimer"]]
        return PlainTextResponse("\n".join(lines), headers={"Content-Disposition": f'attachment; filename="{name}.txt"'})
    return JSONResponse(json.loads(json.dumps(rec, ensure_ascii=False)),
                        headers={"Content-Disposition": f'attachment; filename="{name}.json"'})


# ------------------------------------------------------------------ staff: review queue + metrics
@app.get("/api/reviews")
def review_queue(staff: Staff = Depends(require("review")), db: Session = Depends(get_db)):
    out = []
    for call in db.query(Call).order_by(Call.started_at.desc()).all():
        s = call.state
        for i, c in enumerate(s.get("corrections", [])):
            if c.get("status") == review.PENDING:
                out.append({"kind": "correction", "call_id": call.id, "index": i, "customer": call.customer.name,
                            "language": s.get("lang"), "at": c.get("at"), **c})
        flags = []
        if s.get("assisted"):
            flags.append(f"Assisted call (helper: {s['assisted'].get('helper')})")
        if "not sent" in str((s.get("otp") or {}).get("status")):
            flags.append("SMS call code could not be sent")
        if s.get("redactions"):
            flags.append("Customer said a private number (Aadhaar, PAN, card, account or a code; masked)")
        if flags and call.status == dialogue.STATUS_COMPLETED and not s.get("flags_reviewed"):
            out.append({"kind": "flag", "call_id": call.id, "customer": call.customer.name, "flags": flags,
                        "at": _iso(call.ended_at), "status": "Needs a second look"})
    return out


class Decision(BaseModel):
    decision: str


@app.post("/api/calls/{call_id}/corrections/{index}")
def decide_correction(call_id: str, index: int, body: Decision, staff: Staff = Depends(require("review")),
                      db: Session = Depends(get_db)):
    with _call_lock(call_id):   # two reviewers at once: the first decision stands, the second is told it is done
        call = _get_call(db, call_id)
        state = call.state
        try:
            c = review.decide(state, index, body.decision, staff.username, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        except ValueError as e:
            raise HTTPException(409 if "already" in str(e) else 400, str(e))
        if c["status"] == review.APPROVED:
            setattr(call.customer, c["field"], c["new"])
        call.state = state
        log_event(db, staff.username, f"review.{body.decision}", call_id, c["field"])
        db.commit()
        return c


@app.post("/api/calls/{call_id}/flags/ack")
def ack_flags(call_id: str, staff: Staff = Depends(require("review")), db: Session = Depends(get_db)):
    with _call_lock(call_id):
        call = _get_call(db, call_id)
        s = call.state
        s["flags_reviewed"] = {"by": staff.username, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        call.state = s
        log_event(db, staff.username, "review.flags_ack", call_id)
        db.commit()
        return {"ok": True}


def _cost_per_call(minutes: float, sms_count: int) -> float:
    return round(minutes * (COSTS["telephony_per_min"] + COSTS["stt_per_min"] + COSTS["tts_per_min"])
                 + sms_count * COSTS["sms"], 2)


@app.get("/api/metrics")
def get_metrics(staff: Staff = Depends(require("metrics")), db: Session = Depends(get_db)):
    rows = []
    sms_by_call: dict[str, int] = {}
    for m in db.query(SmsLog).all():
        sms_by_call[m.call_id] = sms_by_call.get(m.call_id, 0) + 1
    costs = []
    unclear = (Turn.text_en.like("%nclear%")) | (Turn.text_en.like("%Low recognition%"))
    turn_stats = {cid: (n, int(u or 0)) for cid, n, u in
                  db.query(Turn.call_id, func.count(Turn.id), func.sum(case((unclear, 1), else_=0)))
                  .filter(Turn.speaker == "customer").group_by(Turn.call_id)}
    for call in db.query(Call).filter(Call.flow != "form").all():
        n_turns, n_unclear = turn_stats.get(call.id, (0, 0))
        dur = None
        if call.ended_at and call.started_at:
            dur = round((call.ended_at.replace(tzinfo=None) - call.started_at.replace(tzinfo=None)).total_seconds())
            costs.append(_cost_per_call(dur / 60, sms_by_call.get(call.id, 0)))
        s = call.state
        rows.append({"status": call.status, "duration_seconds": dur, "language": s.get("lang", "en"),
                     "corrections": len(s.get("corrections", [])), "customer_turns": n_turns, "unclear_turns": n_unclear,
                     "assisted": bool(s.get("assisted")), "slow": bool(s.get("slow")), "channel": call.channel})
    avg_cost = round(sum(costs) / len(costs), 2) if costs else None
    out = metrics.summarise(rows, COSTS["human_call"], avg_cost or 0.0)
    out["cost"] = {"assumptions": COSTS, "avg_cost_per_call": avg_cost,
                   "configured": any(v for k, v in COSTS.items() if k != "human_call")}
    out["callbacks"] = {s: db.query(Callback).filter(Callback.status == s).count()
                        for s in ("scheduled", "done", "failed", "cancelled")}
    out["anchors"] = anchors.verify_log()
    helped = [c.state for c in db.query(Call).filter(Call.flow == "form").all()]
    out["form_help"] = {"calls": len(helped), "boxes_explained": sum(len(s.get("explained", [])) for s in helped)}
    return out


# ------------------------------------------------------------------ admin: callbacks, retention, audit
@app.get("/api/callbacks")
def list_callbacks(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return [{"id": cb.id, "customer_id": cb.customer_id, "customer": cb.customer.name, "language": cb.customer.language,
             "due_at": _iso(cb.due_at), "source": cb.source, "status": cb.status, "attempts": cb.attempts,
             "last_error": cb.last_error, "call_id": cb.call_id, "flow": cb.flow or "kyc",
             "workflow": _wf_name(db, cb.flow)}
            for cb in db.query(Callback).order_by(Callback.due_at).all()]


def _wf_name(db: Session, flow: str | None) -> str | None:
    if not (flow or "").startswith(workflows.FLOW_PREFIX):
        return None
    wf = db.get(Workflow, flow[len(workflows.FLOW_PREFIX):])
    return wf.name if wf else "(deleted workflow)"


@app.post("/api/callbacks/{cb_id}/cancel")
def cancel_callback(cb_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    cb = db.get(Callback, cb_id)
    if not cb:
        raise HTTPException(404, "Callback not found")
    if cb.status != "scheduled":
        raise HTTPException(409, f"This callback is already {cb.status}")
    cb.status = "cancelled"
    log_event(db, staff.username, "callback.cancel", cb_id)
    db.commit()
    return {"ok": True}


@app.post("/api/admin/retention/run")
def run_retention(staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    return jobs.purge(db, by=staff.username)


@app.get("/api/admin/events")
def staff_events(staff: Staff = Depends(require("audit")), db: Session = Depends(get_db)):
    return [{"at": _iso(e.at), "user": e.username, "action": e.action, "target": e.target, "detail": e.detail}
            for e in db.query(StaffEvent).order_by(StaffEvent.id.desc()).limit(300).all()]


@app.get("/api/admin/anchors")
def anchor_status(staff: Staff = Depends(require("audit"))):
    return {**anchors.verify_log(), "warnings": anchors.warnings()}


@app.get("/api/language-review")
def language_review(staff: Staff = Depends(current_staff)):
    return {"status": REVIEW, "lines": review_sheet()}


# ------------------------------------------------------------------ voice provider proxy (optional, key-gated)
MAX_STT_BYTES = 5 * 1024 * 1024


class TTSIn(BaseModel):
    text: str
    lang: str = "en"
    call_id: str
    slow: bool = False


def _require_call(db: Session, call_id: str) -> None:
    """Provider proxy is only for real calls, so the paid key can't be used as an open relay."""
    if not call_id or not db.get(Call, call_id):
        raise HTTPException(403, "Unknown call")


@app.post("/api/tts")
async def tts(body: TTSIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    if providers.status()["active"] != "sarvam":
        raise HTTPException(503, "Sarvam key not set; the browser voice is used instead.")
    _require_call(db, body.call_id)
    try:
        return await providers.sarvam_tts(body.text[:600], body.lang, 0.8 if body.slow else 1.0)
    except Exception as e:  # never crash the call on provider failure
        log.warning("TTS provider error: %s", e)
        raise HTTPException(502, "Voice provider unavailable")


@app.post("/api/stt")
async def stt(audio: UploadFile = File(...), lang: str = Form(""), call_id: str = Form(""),
              staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    if providers.status()["active"] != "sarvam":
        raise HTTPException(503, "Sarvam key not set; the browser speech recognition is used instead.")
    _require_call(db, call_id)
    data = await audio.read(MAX_STT_BYTES + 1)
    if len(data) > MAX_STT_BYTES:
        raise HTTPException(413, "Audio too long")
    if not data:
        return {"transcript": "", "lang": None}
    try:
        return await providers.sarvam_stt(data, audio.filename or "speech.webm", audio.content_type or "audio/webm", lang)
    except Exception as e:
        log.warning("STT provider error: %s", e)
        raise HTTPException(502, "Speech provider unavailable")


# ------------------------------------------------------------------ telephony webhooks (no staff login: token-checked)
async def _form(request: Request) -> dict:
    try:
        return {k: str(v) for k, v in (await request.form()).items()}
    except Exception:
        return {}


def _customer_by_phone(db: Session, caller: str) -> Customer | None:
    """The customer a caller ID belongs to. A withheld or junk number matches nobody (not even the guest record)."""
    if not security.indian_mobile(caller):
        return None
    return db.query(Customer).filter(Customer.phone_hash == security.phone_index(caller), Customer.id != GUEST_ID).first()


@app.post("/api/telephony/{kind}/answer")
async def tel_answer(kind: str, request: Request, call_id: str, t: str = "", db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form)
    call = _get_call(db, call_id)
    first = call.turns[0]
    return Response(telephony.response_xml(kind, first.text, call.state["lang"], call.id, False),
                    media_type="application/xml")


@app.post("/api/telephony/{kind}/inbound")
async def tel_inbound(kind: str, request: Request, key: str = "", db: Session = Depends(get_db)):
    """A customer dials our number: Astra greets them and offers form help or KYC. Point the number's voice webhook here (?key=WEBHOOK_SECRET)."""
    if kind not in ("twilio", "plivo") or kind != telephony.provider() or not telephony.status()["ready"]:
        raise HTTPException(404, "Phone calls are not configured for this provider")
    secret = os.getenv("WEBHOOK_SECRET", "")
    if not secret or not secrets.compare_digest(key, secret):
        raise HTTPException(403, "Bad webhook key")
    form = await _form(request)
    if kind == "twilio":
        url = f"{telephony.base_url()}{request.url.path}?{request.url.query}"
        if not telephony.twilio_signature_ok(url, form, request.headers.get("x-twilio-signature", "")):
            raise HTTPException(403, "Bad Twilio signature")
    caller = form.get("From", "")
    cust = _customer_by_phone(db, caller)
    wf = _armed("trigger.inbound", db) if cust else None
    call, first = _start(db, cust or guest(db), kind, "inbound", flow=workflows.FLOW_PREFIX + wf.id if wf else "form")
    call.channel_ref = form.get("CallSid") or form.get("CallUUID")
    log_event(db, "telephony", "call.inbound", call.id)
    db.commit()
    return Response(telephony.response_xml(kind, first["text"], call.state["lang"], call.id, False), media_type="application/xml")


@app.post("/api/telephony/{kind}/turn")
async def tel_turn(kind: str, request: Request, call_id: str, t: str = "", db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form)
    text, conf = telephony.parse_speech(kind, form)

    def turn() -> str:
        with _call_lock(call_id):
            call = _get_call(db, call_id)
            if call.state.get("ended"):
                return telephony.response_xml(kind, "", call.state["lang"], call.id, True)
            utt, _ = _process_turn(db, call, text, conf, not text)
            db.commit()
            s = call.state
            return telephony.response_xml(kind, utt["text"], s["lang"], call.id, s["ended"], bool(s.get("slow")),
                                          wait=telephony.WRITING_TIMEOUT if s.get("cur") else 0)
    # the conversation model may take a few seconds: keep the event loop free
    return Response(await asyncio.to_thread(turn), media_type="application/xml")


@app.post("/api/telephony/{kind}/status")
async def tel_status(kind: str, request: Request, call_id: str, t: str = "", db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form)
    reason = str(form.get("CallStatus") or form.get("HangupCause") or form.get("Status") or "hangup")[:40]

    def end() -> None:
        with _call_lock(call_id):
            _hangup(db, _get_call(db, call_id), f"Phone call ended by network/customer ({reason}); retry later")
            db.commit()
    await asyncio.to_thread(end)
    return {"ok": True}


def _check_webhook(kind: str, call_id: str, token: str, request: Request, form: dict) -> None:
    if kind not in ("twilio", "plivo", "exotel"):
        raise HTTPException(404, "Unknown provider")
    if not telephony.check_token(call_id, token):
        raise HTTPException(403, "Bad webhook token")
    if kind == "twilio" and os.getenv("TWILIO_AUTH_TOKEN"):
        url = f"{telephony.base_url()}{request.url.path}?{request.url.query}"
        if not telephony.twilio_signature_ok(url, form, request.headers.get("x-twilio-signature", "")):
            raise HTTPException(403, "Bad Twilio signature")


@app.api_route("/api/telephony/missed-call", methods=["GET", "POST"])
async def missed_call(request: Request, key: str = "", db: Session = Depends(get_db)):
    secret = os.getenv("WEBHOOK_SECRET", "")
    if not secret or not secrets.compare_digest(key, secret):
        raise HTTPException(403, "Bad webhook key")
    params = dict(request.query_params) | await _form(request)
    caller = params.get("From") or params.get("CallFrom") or params.get("from") or ""
    kind = telephony.provider()
    cust = _customer_by_phone(db, caller)
    if cust:
        wf = _armed("trigger.missed_call", db)
        cb = jobs.schedule_callback(db, cust, "missed_call", flow=workflows.FLOW_PREFIX + wf.id if wf else "kyc")
        db.flush()   # so the audit line carries the callback's id
        log_event(db, "telephony", "missed_call.matched", cust.id, f"callback {cb.id if cb else 'limit reached'}")
    else:
        log_event(db, "telephony", "missed_call.unknown_number", None, security.mask_phone(caller))
    db.commit()
    body = telephony.reject_xml(kind)
    return Response(body, media_type="application/xml" if body else "text/plain")


# ------------------------------------------------------------------ workflows (block builder)
MAX_GRAPH_BYTES = 200_000
AUTO_TRIGGERS = ("trigger.csv_upload", "trigger.missed_call", "trigger.inbound")


def _armed(trigger: str, db: Session) -> Workflow | None:
    """The switched-on workflow that starts on this trigger (at most one per automatic trigger)."""
    for wf in db.query(Workflow).filter(Workflow.active.is_(True)).order_by(Workflow.updated_at.desc()).all():
        if any(n["type"] == trigger for n in workflows.triggers_of(wf.graph)):
            return wf
    return None


def _run_effects(db: Session, call: Call) -> None:
    """Carry out what workflow actions queued during this turn (SMS, webhook, callback, status)."""
    st = call.state
    effects = workflows.take_effects(st)
    if not effects:
        return
    call.state = st
    wf = st["wf"]
    known = call.customer_id != GUEST_ID
    for ef in effects:
        done = "skipped"
        if ef["do"] == "set_status" and known:
            call.customer.status, done = ef["status"], ef["status"]
        elif ef["do"] == "callback" and known:
            cb = jobs.schedule_callback(db, call.customer, "workflow", flow=workflows.FLOW_PREFIX + wf["id"],
                                        minutes=ef["minutes"])
            done = f"callback {cb.id}" if cb else "callback limit reached"
        elif ef["do"] == "sms" and known and call.customer.phone and ef["text"]:
            ok, info = sms.send(call.customer.phone, ef["text"])
            db.add(SmsLog(call_id=call.id, to_masked=security.mask_phone(call.customer.phone), body=ef["text"],
                          provider=info, status="sent" if ok else "failed"))
            done = "sms sent" if ok else "sms failed"
        elif ef["do"] == "webhook":
            payload = {**jobs.crm_payload(call, f"{os.getenv('PUBLIC_BASE_URL', '')}/record.html?id={call.id}"),
                       "event": "astra.workflow.action", "workflow": {"id": wf["id"], "name": wf["name"]},
                       "answers": wf.get("vars", {})}
            threading.Thread(target=jobs.send_webhook, args=(ef["url"], payload), daemon=True).start()
            done = "webhook queued"
        log_event(db, "workflow", f"workflow.{ef['do']}", call.id, f"{wf['name']}: {done}")


def workflow_schedules(now: datetime | None = None) -> int:
    """Background tick: daily 'Every day at a time' triggers queue a call per matching customer."""
    now_ist = (now or datetime.now(timezone.utc)).astimezone(jobs.IST)
    today, day = now_ist.date().isoformat(), workflows.DAYS[now_ist.weekday()]
    queued = 0
    with SessionLocal() as db:
        for wf in db.query(Workflow).filter(Workflow.active.is_(True)).all():
            if wf.last_run_on == today:
                continue
            for t in workflows.triggers_of(wf.graph):
                if t["type"] != "trigger.schedule" or day not in workflows.cfg(t, "days"):
                    continue
                if now_ist.strftime("%H:%M") < workflows.cfg(t, "time"):
                    continue
                wf.last_run_on = today
                status = workflows.cfg(t, "status")
                custs = db.query(Customer).filter(Customer.id != GUEST_ID, Customer.status == status).limit(MAX_CSV_ROWS).all()
                for c in custs:
                    queued += bool(jobs.schedule_callback(db, c, "workflow", flow=workflows.FLOW_PREFIX + wf.id, minutes=0))
                log_event(db, "workflow", "workflow.schedule", wf.id, f"{wf.name}: {len(custs)} customers ({status})")
        db.commit()
    return queued


class WorkflowIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    template: str | None = None
    graph: dict | None = None


class ActiveIn(BaseModel):
    active: bool


def _workflow_out(db: Session, wf: Workflow, full: bool = False) -> dict:
    g = wf.graph
    out = {"id": wf.id, "name": wf.name, "description": wf.description, "active": wf.active,
           "triggers": [workflows.BLOCKS[t["type"]]["label"] for t in workflows.triggers_of(g)],
           "blocks": len(g.get("nodes", [])), "updated_at": _iso(wf.updated_at), "updated_by": wf.updated_by,
           "calls": db.query(Call).filter(Call.flow == workflows.FLOW_PREFIX + wf.id).count(),
           "problems": workflows.validate(g)}
    if full:
        out["graph"] = g
    return out


def _get_workflow(db: Session, wf_id: str) -> Workflow:
    wf = db.get(Workflow, wf_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return wf


def _clash(db: Session, wf: Workflow) -> str | None:
    mine = {t["type"] for t in workflows.triggers_of(wf.graph)} & set(AUTO_TRIGGERS)
    for other in db.query(Workflow).filter(Workflow.active.is_(True), Workflow.id != wf.id).all():
        both = mine & {t["type"] for t in workflows.triggers_of(other.graph)}
        if both:
            return f"'{other.name}' is already switched on for '{workflows.BLOCKS[both.pop()]['label']}'. Switch it off first."
    return None


@app.get("/api/workflows/blocks")
def workflow_blocks(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    own = [_card_out(c) for c in db.query(WorkflowCard).order_by(WorkflowCard.created_at).all()]
    sectors = dict(workflows.SECTORS)
    for c in own:
        sectors.setdefault(c["sector"], c["sector"])   # a company's own sector label
    return {"blocks": workflows.BLOCKS, "sectors": sectors,
            "templates": {k: {"name": v["name"], "description": v["description"], "sector": v["sector"]}
                          for k, v in workflows.TEMPLATES.items()},
            "cards": workflows.preset_cards() + own,
            "languages": [{"code": c, "name": LANG_NAMES[c]} for c in LANGS]}


class CardIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    sector: str = Field(default="general", min_length=1, max_length=40)
    kind: str = "block"
    block: dict | None = None
    workflow_id: str | None = None   # kind=flow: save this workflow's drawing as a starting point


def _card_out(c: WorkflowCard) -> dict:
    data = json.loads(c.payload_json)
    return {"id": c.id, "name": c.name, "sector": c.sector, "kind": c.kind, "preset": False, "from": c.created_by,
            **({"block": data} if c.kind == "block" else {"blocks": len(data.get("nodes", []))})}


@app.post("/api/workflow-cards")
def create_card(body: CardIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    sector = re.sub(r"\s+", " ", body.sector).strip()
    if body.kind == "block":
        try:
            payload = workflows.clean_card_block(body.block)
        except workflows.WorkflowError as e:
            raise HTTPException(400, str(e))
    elif body.kind == "flow":
        payload = _get_workflow(db, body.workflow_id or "").graph
        if bad := workflows.structural_error(payload):
            raise HTTPException(400, bad)
    else:
        raise HTTPException(400, "kind must be block or flow")
    if db.query(WorkflowCard).count() >= 500:
        raise HTTPException(400, "Too many cards: delete some first")
    card = WorkflowCard(name=body.name.strip(), sector=sector, kind=body.kind,
                        payload_json=_graph_json(payload), created_by=staff.username)
    db.add(card)
    db.flush()
    log_event(db, staff.username, "workflow.card.create", card.id, f"{card.kind}: {card.name} ({sector})")
    db.commit()
    return _card_out(card)


@app.delete("/api/workflow-cards/{card_id}")
def delete_card(card_id: str, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    card = db.get(WorkflowCard, card_id)
    if not card:
        raise HTTPException(404, "Card not found")
    log_event(db, staff.username, "workflow.card.delete", card.id, card.name)
    db.delete(card)
    db.commit()
    return {"ok": True}


@app.get("/api/workflows")
def list_workflows(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return [_workflow_out(db, wf) for wf in db.query(Workflow).order_by(Workflow.updated_at.desc()).all()]


def _too_deep(value, limit: int = 12) -> bool:
    """True when JSON nests deeper than any real workflow does (a graph is ~5 levels). Walked without recursion."""
    stack = [(value, 1)]
    while stack:
        v, d = stack.pop()
        if isinstance(v, (dict, list)):
            if d > limit:
                return True
            stack.extend((x, d + 1) for x in (v.values() if isinstance(v, dict) else v))
    return False


def _graph_json(graph) -> str:
    if _too_deep(graph):
        raise HTTPException(400, "This workflow is not valid")
    try:
        return json.dumps(graph, ensure_ascii=False, allow_nan=False)
    except (RecursionError, ValueError):   # NaN / Infinity positions
        raise HTTPException(400, "This workflow is not valid")


@app.post("/api/workflows")
def create_workflow(body: WorkflowIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    if body.template and body.template.startswith("card:"):   # a company's own flow card
        card = db.get(WorkflowCard, body.template[5:])
        if not card or card.kind != "flow":
            raise HTTPException(400, "Unknown card")
        graph = json.loads(card.payload_json)
    elif body.template:
        if body.template not in workflows.TEMPLATES:
            raise HTTPException(400, "Unknown template")
        graph = json.loads(json.dumps(workflows.TEMPLATES[body.template]["graph"]))
    else:
        graph = {"nodes": [{"id": "t1", "type": "trigger.manual", "x": 60, "y": 120, "config": {}}], "edges": []}
    graph_json = _graph_json(graph)
    wf = Workflow(name=body.name.strip(), description=body.description.strip(), graph_json=graph_json,
                  created_by=staff.username, updated_by=staff.username)
    db.add(wf)
    db.flush()
    log_event(db, staff.username, "workflow.create", wf.id, wf.name)
    db.commit()
    return _workflow_out(db, wf, full=True)


@app.get("/api/workflows/{wf_id}")
def get_workflow(wf_id: str, staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return _workflow_out(db, _get_workflow(db, wf_id), full=True)


@app.put("/api/workflows/{wf_id}")
def save_workflow(wf_id: str, body: WorkflowIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    wf = _get_workflow(db, wf_id)
    graph = body.graph if body.graph is not None else wf.graph
    raw = _graph_json(graph)
    if len(raw.encode()) > MAX_GRAPH_BYTES:
        raise HTTPException(413, "This workflow is too large")
    if bad := workflows.structural_error(graph):
        raise HTTPException(400, bad)
    problems = workflows.validate(graph)
    if wf.active and problems:
        raise HTTPException(400, "It is switched on, so it must stay valid: " + problems[0])
    wf.name, wf.description, wf.graph_json = body.name.strip(), body.description.strip(), raw
    wf.updated_by, wf.updated_at = staff.username, datetime.now(timezone.utc)
    if wf.active and (clash := _clash(db, wf)):
        raise HTTPException(409, clash)
    log_event(db, staff.username, "workflow.save", wf.id, f"{wf.name}: {len(graph.get('nodes', []))} blocks")
    db.commit()
    return _workflow_out(db, wf, full=True)


_ACTIVATE_LOCK = threading.Lock()


@app.post("/api/workflows/{wf_id}/active")
def set_workflow_active(wf_id: str, body: ActiveIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    with _ACTIVATE_LOCK:   # two admins switching on rival workflows at once: the second sees the first
        wf = _get_workflow(db, wf_id)
        if body.active:
            problems = workflows.validate(wf.graph)
            if problems:
                raise HTTPException(400, problems[0])
            if clash := _clash(db, wf):
                raise HTTPException(409, clash)
        wf.active = body.active
        log_event(db, staff.username, "workflow.on" if body.active else "workflow.off", wf.id, wf.name)
        db.commit()
        return _workflow_out(db, wf)


@app.delete("/api/workflows/{wf_id}")
def delete_workflow(wf_id: str, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    wf = _get_workflow(db, wf_id)
    flow = workflows.FLOW_PREFIX + wf.id
    cancelled = 0
    for cb in db.query(Callback).filter(Callback.flow == flow, Callback.status == "scheduled").all():
        cb.status, cancelled = "cancelled", cancelled + 1
    log_event(db, staff.username, "workflow.delete", wf.id, f"{wf.name}; {cancelled} queued calls cancelled")
    db.delete(wf)   # past calls keep their own copy of the graph
    db.commit()
    return {"ok": True, "callbacks_cancelled": cancelled}


# ------------------------------------------------------------------ form designer
class FormIn(BaseModel):
    code: str = Field(default="", max_length=8)
    title: str = Field(min_length=1, max_length=120)
    fields: list


def _new_form_version(db: Session, staff: Staff, body: FormIn, old: FormDoc | None) -> FormDoc:
    code = re.sub(r"[^A-Za-z0-9]", "", body.code).upper()[:8]
    try:
        fields = forms.clean_fields(body.fields, LANGS)
    except forms.FormError as e:
        raise HTTPException(400, str(e))
    for f in db.query(FormDoc).filter(FormDoc.active.is_(True)).all():
        if f is old or (code and f.code == code):   # the new version replaces the old one
            f.active = False
    doc = FormDoc(code=code, title=body.title.strip(), fields_json=json.dumps(fields, ensure_ascii=False),
                  filename=old.filename if old else f"{(code or 'form').lower()}-designed",
                  pdf=old.pdf if old else b"", source=old.source if old else "designed",
                  uploaded_by=old.uploaded_by if old else staff.username, updated_by=staff.username)
    db.add(doc)
    db.flush()
    log_event(db, staff.username, "form.edit" if old else "form.design", doc.id, f"{code} {doc.title}, {len(fields)} boxes")
    db.commit()
    return doc


@app.get("/api/form-kinds")
def form_kinds(staff: Staff = Depends(require("customers"))):
    """Box kinds Astra has a spoken explanation for (the designer's 'Kind' list)."""
    return {"kinds": forms.KINDS, "languages": [{"code": c, "name": LANG_NAMES[c]} for c in LANGS]}


@app.post("/api/forms")
def design_form(body: FormIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    return _form_out(_new_form_version(db, staff, body, None))


@app.get("/api/forms/{form_id}")
def get_form(form_id: str, staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    f = db.get(FormDoc, form_id)
    if not f:
        raise HTTPException(404, "Form not found")
    return {**_form_out(f), "pages": _pdf_pages(f)}


@app.put("/api/forms/{form_id}")
def edit_form(form_id: str, body: FormIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    old = db.get(FormDoc, form_id)
    if not old or not old.active:
        raise HTTPException(404, "Form not found (or it was replaced: reload)")
    return _form_out(_new_form_version(db, staff, body, old))


def _pdf_pages(f: FormDoc) -> int:
    if not f.pdf:
        return 0
    try:
        import pypdfium2 as pdfium
        return len(pdfium.PdfDocument(f.pdf))
    except Exception:
        return 0


def _png(width: int, height: int, stride: int, gray: bytes) -> bytes:
    import struct
    import zlib
    rows = b"".join(b"\x00" + gray[y * stride:y * stride + width] for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


@app.get("/api/forms/{form_id}/page/{page}.png")
def form_page_image(form_id: str, page: int, staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    """One page of an uploaded form as a picture, so boxes can be marked on it in the designer."""
    f = db.get(FormDoc, form_id)
    if not f or not f.pdf:
        raise HTTPException(404, "This form has no PDF")
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(f.pdf)
    if not 1 <= page <= min(len(doc), forms.MAX_PAGES):
        raise HTTPException(404, "No such page")
    pg = doc[page - 1]
    scale = min(2.0, 1400 / max(pg.get_width(), 1))
    bm = pg.render(scale=scale, grayscale=True)
    body = _png(bm.width, bm.height, bm.stride, bytes(bm.buffer))
    return Response(body, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


# ------------------------------------------------------------------ dashboard
@app.get("/api/dashboard")
def dashboard(staff: Staff = Depends(require("records")), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    today = now.astimezone(jobs.IST).date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    per_day = {d.isoformat(): {"date": d.isoformat(), "calls": 0, "completed": 0} for d in days}
    statuses: dict[str, int] = {}
    calls = db.query(Call).filter(Call.started_at >= now - timedelta(days=15)).all()
    langs: dict[str, int] = {}
    for c in calls:
        d = c.started_at.replace(tzinfo=c.started_at.tzinfo or timezone.utc).astimezone(jobs.IST).date().isoformat()
        if d in per_day:
            per_day[d]["calls"] += 1
            per_day[d]["completed"] += c.status == dialogue.STATUS_COMPLETED
        langs[c.state.get("lang", "en")] = langs.get(c.state.get("lang", "en"), 0) + 1
    for (st, n) in db.query(Customer.status, func.count()).filter(Customer.id != GUEST_ID).group_by(Customer.status).all():
        statuses[st] = n
    recent = db.query(Call).order_by(Call.started_at.desc()).limit(8).all()
    pending_reviews = 0
    for c in db.query(Call).filter(Call.ended_at.isnot(None)).order_by(Call.started_at.desc()).limit(500).all():
        pending_reviews += sum(1 for x in c.state.get("corrections", []) if x.get("status") == "Flagged for staff review")
    week = [c for c in calls if c.started_at.replace(tzinfo=c.started_at.tzinfo or timezone.utc) >= now - timedelta(days=7)]
    done = [c for c in week if c.ended_at]
    return {
        "customers": sum(statuses.values()), "customer_status": statuses,
        "calls_today": per_day[today.isoformat()]["calls"],
        "calls_7d": len(week),
        "completion_7d": round(100 * sum(c.status == dialogue.STATUS_COMPLETED for c in done) / len(done)) if done else None,
        "in_progress": db.query(Call).filter(Call.ended_at.is_(None)).count(),
        "pending_reviews": pending_reviews,
        "callbacks_scheduled": db.query(Callback).filter(Callback.status == "scheduled").count(),
        "workflows": {"total": db.query(Workflow).count(), "active": db.query(Workflow).filter(Workflow.active.is_(True)).count()},
        "forms": db.query(FormDoc).filter(FormDoc.active.is_(True)).count(),
        "per_day": list(per_day.values()), "languages": langs,
        "recent": [{"id": c.id, "customer": c.customer.name, "status": c.status, "flow": c.flow,
                    "workflow": (c.state.get("wf") or {}).get("name"), "channel": c.channel,
                    "started_at": _iso(c.started_at), "lang": c.state.get("lang")} for c in recent],
    }


# ------------------------------------------------------------------ web UI
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
