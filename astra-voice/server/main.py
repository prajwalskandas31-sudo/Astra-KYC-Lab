"""Astra Voice: FastAPI app serving the API (/api/*) and the web UI (/)."""

import asyncio
import base64
import contextvars
import binascii
import hashlib
import hmac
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
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from . import (anchors, audit, dialogue, exotel_stream, form_agent, forms, guardrails, hours, issues, jobs, llm, locality, metrics, nlu, providers, recordings, review, security, settings,
               sms, sso, telephony, workflows)
from .db import _id as _new_id
from .db import (GUEST_ID, Call, CallIssue, Callback, Customer, Form as FormDoc, Invite, Notification, NotificationRead, NumberRequest,
                 Organization, OrgSecret, SessionLocal, SiteSetting, guest,
                 SmsLog, StaffEvent, StaffIdentity, TestCall, Turn, User, RevokedSession, Workflow, WorkflowCard, init_db,
                 log_event, reset)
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
# Optional conversation model: human replies to off-script talk. Chosen per organisation on the Secrets screen
# (falls back to the platform's choice, then .env). None = offline answers only.
def _brain():
    return llm.current(_biz_name(settings.current_org()))


def _biz_name(org_id: str | None) -> str:
    """The name Astra says on calls: the organisation's own (Organisation page), else BUSINESS_NAME."""
    if not org_id:
        return BUSINESS_NAME
    with SessionLocal() as s:
        org = s.get(Organization, org_id)
        return ((org.profile.get("spoken_name") if org else "") or BUSINESS_NAME)


def _biz() -> dict:
    """BUSINESS for the organisation of the call being handled (settings.use_org is set where calls start)."""
    name = _biz_name(settings.current_org())
    astra_id = (settings.get("ASTRA_ID_CHECK", "off") or "off").strip().lower()
    return {**BUSINESS, "name": name, "astra_id": astra_id if astra_id in ("mismatch", "always") else "off"}


def _cust_org(cust: Customer) -> str | None:
    return None if cust.id == GUEST_ID else cust.org_id


def _tel_org(call: Call) -> str | None:
    """Whose phone credentials carried this call: the customer's organisation for outbound calls, the platform's for
    inbound ones. Webhook signatures and recordings are checked with those credentials."""
    st = call.state
    return st["tel_org"] if "tel_org" in st else _cust_org(call.customer)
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


# ------------------------------------------------------------------ audit trail (root-cause analysis)
# Every change made through the API (POST/PUT/PATCH/DELETE), and every look at a single customer, call record,
# recording or the secrets, is written to the audit log with who, what, the result, how long it took and from where.
# Named events (auth.login, customer.edited with old and new values, ...) are written by the handlers themselves.
# Not logged here: the phone network's webhooks and each spoken turn (the call record keeps those, hash-chained).
_AUDIT_SKIP = re.compile(r"^/api/(telephony/|calls/[^/]+/turn$|tts$|stt$|health$|talk/(turn|tts|stt|info)$)")
_AUDIT_READS = re.compile(r"^/api/(customers/[^/]+(/calls)?|calls/[^/]+(/recording|/download|/sms)?|secrets|admin/events(\.csv)?)$")


@app.middleware("http")
async def audit_trail(request: Request, call_next):
    t0 = time.monotonic()
    response = await call_next(request)
    path, method = request.url.path, request.method
    if path.startswith("/api/") and not _AUDIT_SKIP.match(path) and (
            method in ("POST", "PUT", "PATCH", "DELETE") or (method == "GET" and _AUDIT_READS.match(path))):
        await asyncio.to_thread(_audit_write, request.cookies.get(COOKIE, ""), method, path, response.status_code,
                                _client_ip(request), int((time.monotonic() - t0) * 1000))
    return response


def _audit_write(cookie: str, method: str, path: str, status: int, ip: str, ms: int) -> None:
    body = security.read_session(cookie) or {}
    for attempt in range(4):   # a busy database (many calls at once) is retried, so no action goes unrecorded
        try:
            with SessionLocal() as db:
                u = db.get(User, body.get("u")) if body.get("u") else None
                log_event(db, u.username if u else "anonymous", f"http.{method.lower()}", path[:200],
                          f"{status} · {ms} ms · {ip}")
                db.commit()
            return
        except OperationalError:
            if attempt == 3:
                log.exception("Could not write the audit line for %s %s", method, path)
            else:
                time.sleep(0.25 * (attempt + 1))
        except Exception:   # the audit log must never break the request it describes
            log.exception("Could not write the audit line for %s %s", method, path)
            return


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")   # records and personal data are never cached
    else:
        # Pages, scripts and styles: the browser keeps a copy but asks each time whether it changed (a quick 304 if not),
        # so an update shows on the next normal reload instead of an old script running from the cache.
        response.headers.setdefault("Cache-Control", "no-cache")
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
        org = user.org if user.org_id else None
        self.org_id, self.org_name = user.org_id, (org.name if org else None)
        self.perms = security.perms_for(user.role, org.features if org else None)


def _org_eq(col, org_id: str | None):
    """SQL for 'belongs to this organisation' (None = the platform's own)."""
    return col.is_(None) if org_id is None else col == org_id


def _scope(q, staff: Staff, col):
    """Organisation staff see only their organisation's rows; platform staff see everything."""
    return q.filter(col == staff.org_id) if staff.org_id else q


def _scope_calls(q, staff: Staff):
    return q.join(Customer, Call.customer_id == Customer.id).filter(Customer.org_id == staff.org_id) if staff.org_id else q


def _mine(staff: Staff, org_id: str | None) -> bool:
    return not staff.org_id or org_id == staff.org_id


def current_staff(request: Request, db: Session = Depends(get_db)) -> Staff:
    token = request.cookies.get(COOKIE, "")
    body = security.read_session(token) if token else None
    if not body:
        raise HTTPException(401, "Please log in")
    user = db.get(User, body["u"])
    if not user or not user.active or user.session_version != body.get("v"):
        raise HTTPException(401, "Session expired, please log in again")
    if user.org_id and not (user.org and user.org.active):
        raise HTTPException(401, "Your organisation's access is switched off. Ask the platform admin.")
    if body.get("n") and db.get(RevokedSession, body["n"]):
        raise HTTPException(401, "You logged out of this session, please log in again")
    # Cookies are SameSite=Strict; state-changing requests must also carry a custom header,
    # which a cross-site form or image cannot send (CSRF defence in depth).
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    return Staff(user)


def require(perm: str):
    def dep(staff: Staff = Depends(current_staff)) -> Staff:
        if perm not in staff.perms:
            if security.can(staff.role, perm):
                raise HTTPException(403, "This feature is switched off for your organisation")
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
    if user.org_id and not (user.org and user.org.active):
        raise HTTPException(403, "Your organisation's access is switched off. Ask the platform admin.")
    if not demo:
        _LOGIN_FAILS.clear(("pair", ip, name))
        _LOGIN_FAILS.forget_one(("address", ip))
    user.failed_logins, user.locked_until, user.last_login = 0, None, now
    log_event(db, user.username, "auth.login")
    db.commit()
    token = security.make_session(user.id, user.role, user.session_version)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=_secure_cookie(request),
                        max_age=security.SESSION_TTL, path="/")
    return {"username": user.username, "role": user.role, "next": _home_for(user)}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """Ends this session on the server too, so a copied cookie stops working at once."""
    body = security.read_session(request.cookies.get(COOKIE, ""))
    if body and (u := db.get(User, body.get("u"))):
        log_event(db, u.username, "auth.logout", None, f"from {_client_ip(request)}")
        db.commit()
    if body and body.get("n") and not db.get(RevokedSession, body["n"]):
        now = datetime.now(timezone.utc)
        db.query(RevokedSession).filter(RevokedSession.expires_at < now).delete(synchronize_session=False)
        db.add(RevokedSession(nonce=body["n"], expires_at=datetime.fromtimestamp(body["exp"], timezone.utc)))
        db.commit()
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(staff: Staff = Depends(current_staff)):
    return {"username": staff.username, "role": staff.role, "role_label": security.ROLE_LABEL.get(staff.role, staff.role),
            "org_id": staff.org_id, "org": staff.org_name,
            "permissions": sorted(staff.perms), "demo_mode": DEMO_MODE, **_me_extra(staff)}


def _me_extra(staff: Staff) -> dict:
    with SessionLocal() as db:
        u = db.get(User, staff.id)
        p = u.profile if u else {}
        return {"full_name": p.get("full_name") or "", "tour_done": bool(p.get("tour_done"))}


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


# ------------------------------------------------------------------ team (platform admin: everyone; org admin: own org)
class UserIn(BaseModel):
    username: str
    password: str
    role: str = "agent"
    org_id: str | None = None


class UserPatch(BaseModel):
    role: str | None = None
    active: bool | None = None
    password: str | None = None
    org_id: str | None = None    # platform admins: move to this organisation ("" = platform staff)


def _user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "role": u.role, "role_label": security.ROLE_LABEL.get(u.role, u.role),
            "active": u.active, "org_id": u.org_id, "org": u.org.name if u.org_id and u.org else None,
            "created_at": _iso(u.created_at), "last_login": _iso(u.last_login),
            "full_name": u.profile.get("full_name") or ""}


def _check_role_org(staff: Staff, role: str, org_id: str | None, db: Session) -> str | None:
    """The organisation a new member with this role joins, if `staff` may give it. Raises otherwise."""
    if role not in security.ROLES:
        raise HTTPException(400, f"role must be one of {', '.join(security.ROLES)}")
    if staff.org_id:                       # an organisation admin adds people to their own organisation only
        if org_id and org_id != staff.org_id:
            raise HTTPException(403, "You can only add people to your own organisation")
        org_id = staff.org_id
    if org_id:
        org = db.get(Organization, org_id)
        if not org:
            raise HTTPException(404, "Organisation not found")
        if role not in security.ORG_ROLES:
            raise HTTPException(400, "An organisation's staff can be org_admin, reviewer, agent or auditor")
    elif role == "org_admin":
        raise HTTPException(400, "Choose the organisation this admin runs")
    return org_id


# Names the server itself writes into the activity log. No staff account may take one, or it would be shown
# what those actors did across every organisation.
RESERVED_NAMES = {"system", "telephony", "unknown", "workflow"}


def _username_ok(db: Session, username: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,40}", username):
        raise HTTPException(400, "username: 3-40 letters, digits, dot, dash or underscore")
    if username.lower() in RESERVED_NAMES:
        raise HTTPException(400, "This username is reserved. Choose another.")
    if db.query(User).filter(func.lower(User.username) == username.lower()).first():
        raise HTTPException(409, "username already exists (names differing only in capital letters count as the same)")
    if db.query(StaffEvent.id).filter(StaffEvent.action == "user.deleted", func.lower(StaffEvent.target) == username.lower()).first():
        # the audit log still has this name's history: never give it to someone else
        raise HTTPException(409, "This username belonged to a removed account. Choose another.")


@app.get("/api/users")
def list_users(staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    return [_user_out(u) for u in _scope(db.query(User), staff, User.org_id).order_by(User.created_at).all()]


@app.post("/api/users")
def create_user(body: UserIn, staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    org_id = _check_role_org(staff, body.role, body.org_id, db)
    _username_ok(db, body.username)
    if (p := security.password_problems(body.password)):
        raise HTTPException(400, p)
    u = User(username=body.username, password_hash=security.hash_password(body.password), role=body.role, org_id=org_id)
    db.add(u)
    log_event(db, staff.username, "user.create", body.username, body.role + (f" in {org_id}" if org_id else ""))
    try:
        db.commit()
    except IntegrityError:   # another admin created the same name a moment ago
        db.rollback()
        raise HTTPException(409, "username already exists (names differing only in capital letters count as the same)")
    return _user_out(u)


@app.patch("/api/users/{user_id}")
def update_user(user_id: str, body: UserPatch, staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or not _mine(staff, u.org_id):
        raise HTTPException(404, "User not found")
    top = "org_admin" if staff.org_id else "admin"
    if u.id == staff.id and (body.active is False or (body.role and body.role != top)):
        raise HTTPException(400, "You cannot deactivate or demote yourself")
    if body.org_id is not None:
        if staff.org_id:
            raise HTTPException(403, "Only platform admins move people between organisations")
        if u.id == staff.id:
            raise HTTPException(400, "You cannot move yourself")
        target = body.org_id or None
        new_role = body.role or u.role
        if target and new_role == "admin":
            new_role = "org_admin"
        if not target and new_role == "org_admin":
            raise HTTPException(400, "Choose a platform role (Platform admin, Reviewer, Agent or Auditor) for platform staff")
        u.org_id = _check_role_org(staff, new_role, target, db)
        u.role = new_role
    elif body.role:
        _check_role_org(staff, body.role, u.org_id, db)
        u.role = body.role
    if body.active is not None:
        u.active = body.active
    if body.password:
        if (p := security.password_problems(body.password)):
            raise HTTPException(400, p)
        u.password_hash = security.hash_password(body.password)
    u.session_version += 1   # any change logs the user out everywhere
    if not u.active or "team" not in security.PERMS.get(u.role, set()):
        if (n := _withdraw_invites_of(db, u.username)):
            log_event(db, staff.username, "invite.revoke", u.username, f"{n} pending invite(s) withdrawn with the account change")
    log_event(db, staff.username, "user.update", u.username,
              json.dumps({k: v for k, v in body.model_dump().items() if v is not None and k != "password"}))
    db.commit()
    return _user_out(u)


@app.get("/api/roles")
def roles(staff: Staff = Depends(require("team"))):
    allowed = security.ORG_ROLES if staff.org_id else security.ROLES
    return [{"id": r, "label": security.ROLE_LABEL[r], "about": security.ROLE_ABOUT[r], "org_only": r == "org_admin",
             "platform_only": r == "admin"} for r in allowed]


# ------------------------------------------------------------------ organisations (platform admin)
class OrgIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    features: list[str] = Field(default_factory=lambda: list(security.FEATURES))


class OrgPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    features: list[str] | None = None
    active: bool | None = None


def _org_out(db: Session, o: Organization) -> dict:
    return {"id": o.id, "name": o.name, "features": o.features, "active": o.active, "created_at": _iso(o.created_at),
            "members": db.query(User).filter(User.org_id == o.id).count(),
            "admins": [u.username for u in db.query(User).filter(User.org_id == o.id, User.role == "org_admin")],
            "customers": db.query(Customer).filter(Customer.org_id == o.id).count(),
            "calling_number": o.calling_number, "call_hours": hours.fmt(hours.window(o.id))}


def _features(values: list[str]) -> list[str]:
    bad = [f for f in values if f not in security.FEATURES]
    if bad:
        raise HTTPException(400, f"Unknown feature: {', '.join(bad)}. Choose from {', '.join(security.FEATURES)}")
    return values


@app.get("/api/orgs")
def list_orgs(staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    return {"features": [{"id": k, "label": v[0]} for k, v in security.FEATURES.items()],
            "orgs": [_org_out(db, o) for o in db.query(Organization).order_by(Organization.created_at)]}


@app.post("/api/orgs")
def create_org(body: OrgIn, staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    name = re.sub(r"\s+", " ", body.name).strip()
    if db.query(Organization).filter(func.lower(Organization.name) == name.lower()).first():
        raise HTTPException(409, "An organisation with this name already exists")
    o = Organization(name=name, created_by=staff.username)
    o.features = _features(body.features)
    db.add(o)
    db.flush()
    log_event(db, staff.username, "org.create", o.id, f"{name}: {', '.join(o.features)}")
    db.commit()
    return _org_out(db, o)


@app.patch("/api/orgs/{org_id}")
def update_org(org_id: str, body: OrgPatch, staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    o = db.get(Organization, org_id)
    if not o:
        raise HTTPException(404, "Organisation not found")
    if body.name:
        o.name = re.sub(r"\s+", " ", body.name).strip()
    if body.features is not None:
        o.features = _features(body.features)
    if body.active is not None:
        o.active = body.active
    log_event(db, staff.username, "org.update", o.id,
              json.dumps({k: v for k, v in body.model_dump().items() if v is not None}))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An organisation with this name already exists")
    return _org_out(db, o)


# ------------------------------------------------------------------ invites
INVITE_DAYS_MAX = 30


class InviteIn(BaseModel):
    role: str = "agent"
    org_id: str | None = None
    note: str = Field(default="", max_length=120)
    days: int = Field(default=7, ge=1, le=INVITE_DAYS_MAX)


class AcceptIn(BaseModel):
    token: str = Field(max_length=200)
    username: str
    password: str


def _invite_state(inv: Invite) -> str:
    if inv.revoked:
        return "revoked"
    if inv.used_at:
        return "used"
    if inv.expires_at.replace(tzinfo=inv.expires_at.tzinfo or timezone.utc) < datetime.now(timezone.utc):
        return "expired"
    return "pending"


def _invite_out(db: Session, inv: Invite) -> dict:
    org = db.get(Organization, inv.org_id) if inv.org_id else None
    return {"id": inv.id, "role": inv.role, "role_label": security.ROLE_LABEL.get(inv.role, inv.role),
            "org_id": inv.org_id, "org": org.name if org else None, "note": inv.note or "",
            "created_by": inv.created_by, "created_at": _iso(inv.created_at), "expires_at": _iso(inv.expires_at),
            "used_by": inv.used_by, "used_at": _iso(inv.used_at), "state": _invite_state(inv)}


@app.post("/api/invites")
def create_invite(body: InviteIn, staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    org_id = _check_role_org(staff, body.role, body.org_id, db)
    token, digest = security.new_invite_token()
    inv = Invite(token_hash=digest, role=body.role, org_id=org_id, note=body.note.strip() or None,
                 created_by=staff.username, expires_at=datetime.now(timezone.utc) + timedelta(days=body.days))
    db.add(inv)
    db.flush()
    log_event(db, staff.username, "invite.create", inv.id, body.role + (f" in {org_id}" if org_id else ""))
    db.commit()
    # The token rides in the #fragment: browsers never send it to a server, so it stays out of logs and Referer.
    return {**_invite_out(db, inv), "path": f"/invite.html#{token}"}


@app.get("/api/invites")
def list_invites(staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    rows = _scope(db.query(Invite), staff, Invite.org_id).order_by(Invite.created_at.desc()).limit(200).all()
    return [_invite_out(db, i) for i in rows]


@app.delete("/api/invites/{invite_id}")
def revoke_invite(invite_id: str, staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    inv = db.get(Invite, invite_id)
    if not inv or not _mine(staff, inv.org_id):
        raise HTTPException(404, "Invite not found")
    if _invite_state(inv) != "pending":
        raise HTTPException(409, f"This invite is already {_invite_state(inv)}")
    inv.revoked = True
    log_event(db, staff.username, "invite.revoke", inv.id)
    db.commit()
    return {"ok": True}


def _open_invite(db: Session, token: str) -> Invite:
    inv = db.query(Invite).filter(Invite.token_hash == security.invite_hash(token)).first()
    state = _invite_state(inv) if inv else "unknown"
    if state != "pending":
        msg = {"used": "This invite has already been used.", "expired": "This invite has expired.",
               "revoked": "This invite was withdrawn."}.get(state, "This invite link is not valid.")
        raise HTTPException(410 if inv else 404, msg + " Ask your admin for a new one.")
    if inv.org_id and not (db.get(Organization, inv.org_id) or Organization(active=False)).active:
        raise HTTPException(410, "This organisation's access is switched off.")
    if not _can_invite(db, inv.created_by, inv.org_id):
        raise HTTPException(410, "This invite was withdrawn. Ask your admin for a new one.")
    return inv


def _can_invite(db: Session, username: str, org_id: str | None) -> bool:
    """Whether the person who sent an invite may still send it: still active, still able to manage a team,
    and still in the organisation the invite is for (platform admins may invite into any organisation)."""
    by = db.query(User).filter(User.username == username).first()
    if not by or not by.active or "team" not in security.PERMS.get(by.role, set()):
        return False
    return by.org_id is None or by.org_id == org_id


def _withdraw_invites_of(db: Session, username: str) -> int:
    """Withdraw the pending invites someone sent, when they lose the right to send them."""
    return db.query(Invite).filter(Invite.created_by == username, Invite.used_at.is_(None),
                                   Invite.revoked.is_(False)).update({Invite.revoked: True}, synchronize_session=False)


class InviteCheck(BaseModel):
    token: str = Field(max_length=200)


@app.post("/api/invites/check")
def check_invite(body: InviteCheck, db: Session = Depends(get_db)):
    """What joining with this link gives, so the invitee can see the role and organisation before signing up."""
    inv = _open_invite(db, body.token)
    org = db.get(Organization, inv.org_id) if inv.org_id else None
    return {"role": inv.role, "role_label": security.ROLE_LABEL[inv.role], "about": security.ROLE_ABOUT[inv.role],
            "org": org.name if org else None, "business": BUSINESS_NAME, "expires_at": _iso(inv.expires_at),
            "invited_by": inv.created_by,
            "features": [security.FEATURES[f][0] for f in org.features if f in security.FEATURES] if org else None}


@app.post("/api/invites/accept")
def accept_invite(body: AcceptIn, request: Request, response: Response, db: Session = Depends(get_db)):
    inv = _open_invite(db, body.token)
    _username_ok(db, body.username)
    if (p := security.password_problems(body.password)):
        raise HTTPException(400, p)
    now = datetime.now(timezone.utc)
    # claim the invite in one statement, so two people using the same link at once cannot both join
    claimed = db.query(Invite).filter(Invite.id == inv.id, Invite.used_at.is_(None), Invite.revoked.is_(False)) \
        .update({Invite.used_at: now, Invite.used_by: body.username}, synchronize_session=False)
    if claimed != 1:
        db.rollback()
        raise HTTPException(410, "This invite has already been used. Ask your admin for a new one.")
    u = User(username=body.username, password_hash=security.hash_password(body.password), role=inv.role,
             org_id=inv.org_id, last_login=now)
    db.add(u)
    log_event(db, body.username, "invite.accepted", inv.id, f"{inv.role}, invited by {inv.created_by}")
    log_event(db, body.username, "auth.login", None, f"on joining, from {_client_ip(request)}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "username already exists (names differing only in capital letters count as the same)")
    _set_session(request, response, u)
    return {"username": u.username, "role": u.role, "next": _home_for(u)}


# ------------------------------------------------------------------ sign in with Google / Microsoft / GitHub
SSO_COOKIE = "astra_sso"
_NEXT_OK = re.compile(r"^/(?![/\\])[^\\\x00-\x20]*$")


def _set_session(request: Request, response: Response, user: User) -> None:
    token = security.make_session(user.id, user.role, user.session_version)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=_secure_cookie(request),
                        max_age=security.SESSION_TTL, path="/")


def _home_for(user: User, next_path: str | None = None) -> str:
    """Everyone lands on the Dashboard after signing in, unless they were sent to sign in on the way to a page."""
    return next_path if next_path and _NEXT_OK.match(next_path) else "/"


def _sso_redirect_uri(request: Request, pid: str) -> str:
    base = (os.getenv("PUBLIC_BASE_URL") or str(request.base_url)).rstrip("/")
    return f"{base}/api/auth/sso/{pid}/callback"


def _sso_cookie(request: Request, response: Response, data: dict) -> None:
    # Lax, not Strict: it must come back on the provider's redirect, which is a cross-site navigation.
    response.set_cookie(SSO_COOKIE, sso.pack_state(data), httponly=True, samesite="lax",
                        secure=_secure_cookie(request), max_age=sso.STATE_TTL, path="/api/auth/sso")


def _sso_provider(pid: str) -> None:
    if not sso.enabled(pid):
        raise HTTPException(404, "This sign-in option is not set up")


@app.get("/api/auth/sso/providers")
def sso_providers():
    return sso.available()


@app.get("/api/auth/sso/{pid}/start")
def sso_start(pid: str, request: Request, next: str = ""):
    _sso_provider(pid)
    url, secret = sso.begin(pid, _sso_redirect_uri(request, pid))
    response = RedirectResponse(url, status_code=303)
    _sso_cookie(request, response, {**secret, "m": "login", "n": next if _NEXT_OK.match(next or "") else ""})
    return response


@app.post("/api/auth/sso/{pid}/link")
def sso_link(pid: str, request: Request, response: Response, staff: Staff = Depends(current_staff),
             db: Session = Depends(get_db)):
    """Start connecting a provider account to the signed-in staff member (finished in the callback)."""
    _sso_provider(pid)
    url, secret = sso.begin(pid, _sso_redirect_uri(request, pid))
    user = db.get(User, staff.id)
    _sso_cookie(request, response, {**secret, "m": "link", "u": user.id, "sv": user.session_version})
    return {"url": url}


def _sso_fail(mode: str, message: str) -> RedirectResponse:
    page = "/admin.html" if mode == "link" else "/login.html"
    r = RedirectResponse(f"{page}?{urlencode({'sso_error': message})}" + ("#profile" if mode == "link" else ""),
                         status_code=303)
    r.delete_cookie(SSO_COOKIE, path="/api/auth/sso")
    return r


@app.get("/api/auth/sso/{pid}/callback")
def sso_callback(pid: str, request: Request, code: str = "", state: str = "", error: str = "",
                 db: Session = Depends(get_db)):
    data = sso.unpack_state(request.cookies.get(SSO_COOKIE, ""))
    mode = (data or {}).get("m", "login")
    if not data or data.get("p") != pid or not state or not secrets.compare_digest(state, data.get("s", "")):
        return _sso_fail(mode, "The sign-in took too long or was started elsewhere. Please try again.")
    if error or not code:
        return _sso_fail(mode, "Sign-in was cancelled.")
    if not sso.enabled(pid):
        return _sso_fail(mode, "This sign-in option is not set up")
    name = sso.PROVIDERS[pid]["name"]
    try:
        who = sso.finish(pid, code, _sso_redirect_uri(request, pid), data["v"])
    except sso.SSOError as e:
        return _sso_fail(mode, str(e))
    now = datetime.now(timezone.utc)
    ident = db.query(StaffIdentity).filter(StaffIdentity.provider == pid, StaffIdentity.subject == who["subject"]).first()

    if mode == "link":
        user = db.get(User, data.get("u"))
        if not user or not user.active or user.session_version != data.get("sv"):
            return _sso_fail(mode, "Your session ended. Log in and try again.")
        if ident and ident.user_id != user.id:
            return _sso_fail(mode, f"That {name} account is already connected to another staff login.")
        if not ident:
            db.add(StaffIdentity(user_id=user.id, provider=pid, subject=who["subject"], email=who["email"] or None))
            log_event(db, user.username, "auth.sso_linked", pid)
            db.commit()
        r = RedirectResponse(f"/admin.html?linked={pid}#profile", status_code=303)
        r.delete_cookie(SSO_COOKIE, path="/api/auth/sso")
        return r

    user = db.get(User, ident.user_id) if ident else None
    if not user and who["email_verified"] and sso.admin_email() and who["email"] == sso.admin_email():
        # first sign-in of the configured admin: link this account to the admin login
        admin_name = DEMO_USER if demo_login_active() else (os.getenv("ADMIN_USERNAME", "").strip() or "admin")
        user = db.query(User).filter(User.username == admin_name, User.role == "admin").first()
        if user:
            ident = StaffIdentity(user_id=user.id, provider=pid, subject=who["subject"], email=who["email"])
            db.add(ident)
            log_event(db, user.username, "auth.sso_linked", pid, "ADMIN_EMAIL")
    if not user:
        log_event(db, "unknown", "auth.sso_unknown", pid)
        db.commit()
        return _sso_fail(mode, f"This {name} account is not connected to a staff login. Log in with your password "
                               f"once and press Connect {name} on your profile, or ask your admin for an invite.")
    if not user.active or (user.org_id and not (user.org and user.org.active)):
        return _sso_fail(mode, "This staff account is switched off. Ask your admin.")
    ident.last_used, user.last_login, user.failed_logins = now, now, 0
    log_event(db, user.username, "auth.login", None, f"with {name}")
    db.commit()
    r = RedirectResponse(_home_for(user, data.get("n")), status_code=303)
    r.delete_cookie(SSO_COOKIE, path="/api/auth/sso")
    _set_session(request, r, user)
    return r


@app.get("/api/auth/identities")
def my_identities(staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    rows = db.query(StaffIdentity).filter(StaffIdentity.user_id == staff.id).order_by(StaffIdentity.created_at).all()
    return {"providers": sso.available(),
            "linked": [{"id": i.id, "provider": i.provider, "name": sso.PROVIDERS.get(i.provider, {}).get("name", i.provider),
                        "email": i.email or "", "created_at": _iso(i.created_at), "last_used": _iso(i.last_used)}
                       for i in rows]}


@app.delete("/api/auth/identities/{ident_id}")
def unlink_identity(ident_id: str, staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    i = db.get(StaffIdentity, ident_id)
    if not i or i.user_id != staff.id:
        raise HTTPException(404, "Not found")
    log_event(db, staff.username, "auth.sso_unlinked", i.provider)
    db.delete(i)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ system
@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def config(request: Request):
    public = {"business_name": BUSINESS_NAME, "demo_mode": DEMO_MODE, "sso": sso.available(),
              "demo_login": {"username": DEMO_USER, "password": DEMO_PASSWORD} if demo_login_active() else None}
    if not _signed_in(request):   # the login page needs only this; providers and settings are for staff
        return public
    org_id = _session_org(request)
    settings.set_org(org_id)   # providers as this person's organisation has them set up
    with SessionLocal() as db:
        org = db.get(Organization, org_id) if org_id else None
        footer = site_text(db, "footer_note", DEFAULT_FOOTER)
    return {
        "business_name": BUSINESS_NAME,
        # what the header shows: the person's organisation, or the product for platform staff
        "org_name": org.name if org else None,
        "header_name": org.name if org else "Astra Voice",
        "footer_note": footer,
        "demo_mode": DEMO_MODE,
        "demo_login": {"username": DEMO_USER, "password": DEMO_PASSWORD} if demo_login_active() else None,
        "provider": providers.status(),
        "sms": sms.status(),
        "telephony": telephony.status(),
        "conversation_model": {**{k: v for k, v in llm.status().items() if k != "warnings"},
                               "usage": (lambda b: b.usage() if hasattr(b, "usage") else None)(_brain()),
                               "guardrail": guardrails.stats()},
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


def _session_org(request: Request) -> str | None:
    body = security.read_session(request.cookies.get(COOKIE, "")) or {}
    with SessionLocal() as db:
        u = db.get(User, body.get("u"))
        return u.org_id if u else None


@app.get("/api/system/warnings")
def warnings(staff: Staff = Depends(current_staff)):
    return {"warnings": system_warnings()}


# ------------------------------------------------------------------ customers
def _auto_language(c: Customer) -> dict:
    """What 'Auto (by location)' would choose for this customer, so staff can see it before overriding it."""
    lang, why = locality.guess(c.address, c.phone)
    return {"language": lang, "name": LANG_NAMES[lang], "why": why}


# Where each application stands, for staff who only watch results: Astra dials, retries and books callbacks itself.
STAGES = {"queued": "Queued", "in_progress": "In progress", "callback_booked": "Callback booked",
          "completed": "Completed", "handed_off": "Handed off", "stopped": "Stopped", "not_queued": "Not queued yet"}
_RETRY_SOURCES = ("customer_request", "no_answer", "missed_call")


def _stage(status: str, open_call: bool, waiting: str | None) -> str:
    """`waiting`: the source of a call queued for this customer (None: nothing queued)."""
    if open_call:
        return "in_progress"
    if waiting:
        return "callback_booked" if waiting in _RETRY_SOURCES or status in (
            dialogue.STATUS_CALLBACK, dialogue.STATUS_NO_ANSWER, dialogue.STATUS_DIAL_FAILED) else "queued"
    return {dialogue.STATUS_COMPLETED: "completed", dialogue.STATUS_NEEDS_HUMAN: "handed_off",
            dialogue.STATUS_REFUSED: "stopped"}.get(status, "not_queued")


def _customer_stage(c: Customer) -> str:
    waiting = next((cb.source for cb in c.callbacks if cb.status in ("scheduled", "dialing")), None)
    return _stage(c.status, any(x.ended_at is None for x in c.calls), waiting)


def _customer_out(c: Customer) -> dict:
    kyc = [x for x in c.calls if (x.flow or "kyc") != "form"]
    last = kyc[0] if kyc else None
    corrections = len(last.state.get("corrections", [])) if last else 0
    pending_cb = next((cb for cb in c.callbacks if cb.status == "scheduled"), None)
    sensitive = DEMO_MODE  # outside demo mode, staff screens never show DOB / PAN / full phone
    return {
        "id": c.id, "name": c.name, "phone": c.phone if sensitive else security.mask_phone(c.phone),
        "language": c.language, "auto_language": _auto_language(c),
        "date_of_birth": c.date_of_birth if sensitive else "hidden",
        "pan_last4": c.pan_last4 if sensitive else "hidden",
        # the branch-issued Astra ID is never shown back, not even in demo mode: only whether one is on record
        "astra_id_set": bool(c.astra_id),
        "address": c.address, "purpose": c.purpose, "status": c.status, "stage": _customer_stage(c),
        "last_call": {"id": last.id, "status": last.status, "started_at": _iso(last.started_at),
                      "corrections": corrections, "workflow": (last.state.get("wf") or {}).get("name")} if last else None,
        "callback_due": _iso(pending_cb.due_at) if pending_cb else None,
        "call_count": len(kyc),
    }


@app.get("/api/customers")
def list_customers(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    q = _scope(db.query(Customer).filter(Customer.id != GUEST_ID), staff, Customer.org_id)
    return [_customer_out(c) for c in q.order_by(Customer.created_at).all()]


def _get_customer(db: Session, staff: Staff, customer_id: str) -> Customer:
    cust = db.get(Customer, customer_id)
    if not cust or cust.id == GUEST_ID or not _mine(staff, cust.org_id):
        raise HTTPException(404, "Customer not found")
    return cust


@app.get("/api/customers/{customer_id}")
def get_customer(customer_id: str, staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return _customer_out(_get_customer(db, staff, customer_id))


class CustomerPatch(BaseModel):
    """Only the fields sent change; a field left out keeps its value."""
    language: str | None = Field(None, max_length=1000)
    name: str | None = Field(None, max_length=1000)
    phone: str | None = Field(None, max_length=100)
    date_of_birth: str | None = Field(None, max_length=40)
    pan_last4: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=5000)
    purpose: str | None = Field(None, max_length=1000)
    astra_id: str | None = Field(None, max_length=40)   # "" removes it


_DETAILS = ("name", "phone", "date_of_birth", "pan_last4", "address", "purpose")


@app.get("/api/customers/{customer_id}/calls")
def customer_calls(customer_id: str, staff: Staff = Depends(require("records")), db: Session = Depends(get_db)):
    """Every call with this customer, newest first: the Customer records tab of Customer info."""
    cust = _get_customer(db, staff, customer_id)
    out = []
    for c in cust.calls[:100]:
        st = c.state
        out.append({"id": c.id, "started_at": _iso(c.started_at), "status": c.status, "channel": c.channel,
                    "flow": c.flow or "kyc", "workflow": (st.get("wf") or {}).get("name"), "started_by": c.started_by,
                    "language": st.get("lang"), "corrections": len(st.get("corrections", [])),
                    "recording": bool((st.get("recording") or {}).get("sid"))})
    return out


@app.patch("/api/customers/{customer_id}")
def update_customer(customer_id: str, body: CustomerPatch, staff: Staff = Depends(require("customers")),
                    db: Session = Depends(get_db)):
    """Edit a customer. The language (anyone who works with customers) wins over the PIN code / city in the address;
    'auto' goes back to choosing by location. The other details need the right to add customers and pass the same
    checks as a new customer."""
    cust = _get_customer(db, staff, customer_id)
    sent = body.model_dump(exclude_none=True)
    if not sent:
        raise HTTPException(400, "Nothing to change")
    if "astra_id" in sent:
        if "upload" not in staff.perms:
            raise HTTPException(403, f"Your role ({staff.role}) cannot edit customer details")
        new_id = _astra_id(sent.pop("astra_id"))
        if new_id is False:
            raise HTTPException(400, ASTRA_ID_PROBLEM[:1].upper() + ASTRA_ID_PROBLEM[1:])
        if (new_id or None) != (cust.astra_id or None):
            cust.astra_id = new_id or None
            # never the value, not even in the encrypted change log
            log_event(db, staff.username, "customer.astra_id", customer_id, "set" if new_id else "removed")
        if not sent:
            db.commit()
            return {**_customer_out(cust), "warning": None}
    if "language" in sent and not _LANG_ALIASES.get(sent["language"].strip().lower()):
        raise HTTPException(400, f"language must be auto or one of {', '.join(LANGS)}")
    changed = [k for k in _DETAILS if k in sent]
    if changed:
        if "upload" not in staff.perms:
            raise HTTPException(403, f"Your role ({staff.role}) cannot edit customer details")
        current = {"name": cust.name, "phone": cust.phone, "date_of_birth": cust.date_of_birth,
                   "pan_last4": cust.pan_last4, "address": cust.address, "purpose": cust.purpose,
                   "language": cust.language}
        known = {h for (h,) in db.query(Customer.phone_hash).filter(Customer.id != GUEST_ID, Customer.id != cust.id,
                                                                       _org_eq(Customer.org_id, staff.org_id))}
        fresh, problem, warning = _new_customer({**current, **sent}, known, staff.org_id)
        if not fresh:
            raise HTTPException(409 if "already on the list" in problem else 400, problem[:1].upper() + problem[1:])
        for k in ("name", "date_of_birth", "pan_last4", "address", "purpose"):
            setattr(cust, k, getattr(fresh, k))
        if "phone" in sent:
            cust.set_phone(fresh.phone)
        after = {"name": cust.name, "phone": cust.phone, "date_of_birth": cust.date_of_birth,
                 "pan_last4": cust.pan_last4, "address": cust.address, "purpose": cust.purpose}
        diff = {k: [current[k], after[k]] for k in after if current[k] != after[k]}
        # field names in the visible detail; the old and new values only in the encrypted `changes`
        log_event(db, staff.username, "customer.edited", customer_id, ", ".join(diff) or "no change", changes=diff or None)
    else:
        warning = None
    if "language" in sent:
        lang = _LANG_ALIASES[sent["language"].strip().lower()]
        old, cust.language = cust.language, lang
        log_event(db, staff.username, "customer.language", customer_id, f"{old} -> {lang}")
    db.commit()
    return {**_customer_out(cust), "warning": warning}


@app.delete("/api/customers/{customer_id}")
def erase_customer(customer_id: str, staff: Staff = Depends(require("erase")), db: Session = Depends(get_db)):
    """DPDP right to erasure: delete the customer, their calls, transcripts and callbacks."""
    cust = _get_customer(db, staff, customer_id)
    n = len(cust.calls)
    call_ids = [c.id for c in cust.calls]
    if call_ids:
        db.query(SmsLog).filter(SmsLog.call_id.in_(call_ids)).delete(synchronize_session=False)
        db.query(CallIssue).filter(CallIssue.call_id.in_(call_ids)).delete(synchronize_session=False)
    for cid in call_ids:
        recordings.delete(cid)   # the audio goes with the transcript
    # the audit log keeps that the edits happened, but not the erased person's old and new values
    db.query(StaffEvent).filter(StaffEvent.target == customer_id, StaffEvent.changes.isnot(None)) \
        .update({StaffEvent.changes: None}, synchronize_session=False)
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


ASTRA_ID_PROBLEM = "Astra ID must be exactly 4 digits from the branch slip (or left empty)"


def _astra_id(value) -> str | None | bool:
    """A branch-issued Astra ID as typed by staff: '' / None = none, '1234' / '12 34' = 4 digits, anything else False."""
    v = re.sub(r"[\s-]", "", str(value or ""))
    if not v:
        return ""
    return v if re.fullmatch(r"\d{4}", v) else False


def _new_customer(row: dict, known: set, org_id) -> tuple[Customer | None, str | None, str | None]:
    """One customer from a CSV row or the "Add customer" form, checked the same way for both.
    Returns (customer, problem, warning): no customer when there is a problem; a warning (Aadhaar masked) still adds.
    `known`: phone indexes already on this organisation's list; the new number is added to it."""
    row = {str(k).strip().lower(): _CONTROL.sub(" ", v if isinstance(v, str) else "").strip()
           for k, v in row.items() if k}
    get = lambda k: row.get(k) or ""   # noqa: E731
    lang = _LANG_ALIASES.get(get("language").lower())
    dob = _parse_dob(get("date_of_birth"))
    pan = re.sub(r"\D", "", get("pan_last4"))[-4:]
    if not get("name") or not lang or not dob or len(pan) != 4 or not get("address"):
        return None, ("check name, language (en/hi/kn/ta/te/mr/bn/gu/ml/pa/or or auto), "
                      "date_of_birth (YYYY-MM-DD) and 4-digit pan_last4"), None
    phone = security.indian_mobile(get("phone"))
    if not phone:
        return None, "phone must be a 10-digit Indian mobile number", None
    if security.phone_index(phone) in known:
        return None, f"{security.mask_phone(phone)} is already on the list; not added again", None
    too_long = [k for k, cap in CSV_CELL_CAPS.items() if len(get(k)) > cap]
    if too_long:
        return None, (f"{', '.join(too_long)} too long (name up to {CSV_CELL_CAPS['name']} characters, "
                      f"address up to {CSV_CELL_CAPS['address']})"), None
    astra_id = _astra_id(get("astra_id"))
    if astra_id is False:
        return None, ASTRA_ID_PROBLEM, None
    known.add(security.phone_index(phone))
    address, red = nlu.redact(get("address"))
    c = Customer(name=get("name"), language=lang, date_of_birth=dob, pan_last4=pan, address=address,
                 purpose=get("purpose") or "KYC confirmation", org_id=org_id, astra_id=astra_id or None)
    c.set_phone(phone)
    return c, None, "an Aadhaar/PAN number in the address was masked" if red else None


class CustomerIn(BaseModel):
    name: str = Field("", max_length=1000)
    phone: str = Field("", max_length=100)
    language: str = Field("auto", max_length=40)
    date_of_birth: str = Field("", max_length=40)
    pan_last4: str = Field("", max_length=40)
    address: str = Field("", max_length=5000)
    purpose: str = Field("", max_length=1000)
    astra_id: str = Field("", max_length=40)


@app.post("/api/customers")
def add_customer(body: CustomerIn, staff: Staff = Depends(require("customer_add")), db: Session = Depends(get_db)):
    """Add one customer by hand: the same checks as a CSV row (Indian mobile, no repeats, PAN last 4 only)."""
    known = {h for (h,) in db.query(Customer.phone_hash).filter(Customer.id != GUEST_ID,
                                                                   _org_eq(Customer.org_id, staff.org_id))}
    c, problem, warning = _new_customer(body.model_dump(), known, staff.org_id)
    if not c:
        raise HTTPException(409 if "already on the list" in problem else 400, problem[:1].upper() + problem[1:])
    db.add(c)
    log_event(db, staff.username, "customer.added", None, "1 added by hand")
    db.commit()
    return {**_customer_out(c), "warning": warning}


@app.post("/api/customers/upload")
async def upload_customers(file: UploadFile = File(...), staff: Staff = Depends(require("upload")),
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
    known = {h for (h,) in db.query(Customer.phone_hash).filter(Customer.id != GUEST_ID,
                                                                   _org_eq(Customer.org_id, staff.org_id))}
    for i, row in enumerate(reader, start=2):
        if added >= MAX_CSV_ROWS:
            errors.append(f"Stopped after {MAX_CSV_ROWS} rows")
            break
        c, problem, warning = _new_customer(row, known, staff.org_id)
        if warning:
            errors.append(f"Row {i}: {warning}")
        if not c:
            errors.append(f"Row {i}: {problem}")
            continue
        db.add(c)
        new.append(c)
        added += 1
    queued = 0
    wf = _armed("trigger.csv_upload", db, staff.org_id)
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
            "created_at": _iso(f.created_at), "source": f.source or "pdf", "updated_by": f.updated_by,
            "mime": f.mime or "application/pdf", "label": _form_label(f)}


def _form_label(f) -> str:
    """'Form 3: Account Opening' (the number callers say), with the printed code if it has one."""
    serial = f.serial if hasattr(f, "serial") else f.get("serial")
    title = f.title if hasattr(f, "title") else f.get("title")
    code = f.code if hasattr(f, "code") else f.get("code")
    return f"Form {serial}: {title}" + (f" (printed as Form {code})" if code and code != str(serial) else "")


def _active_forms(db: Session) -> list[FormDoc]:
    return db.query(FormDoc).filter(FormDoc.active.is_(True)).order_by(FormDoc.serial, FormDoc.created_at).all()


def _next_serial(db: Session) -> int:
    """The next form number. Numbers of removed forms are not given out again: an old printed "Form 3" must never
    come to mean a different form."""
    return (db.query(func.max(FormDoc.serial)).scalar() or 0) + 1


def _title_key(title: str) -> str:
    return re.sub(r"[^\w]+", " ", title.casefold()).strip()


def _check_unique_title(db: Session, title: str, serial: int | None) -> None:
    """Two forms with one name would leave a caller saying that name with two answers."""
    key = _title_key(title)
    for f in _active_forms(db):
        if f.serial != serial and _title_key(f.title) == key:
            raise HTTPException(409, f"Form {f.serial} is already called \"{f.title}\". Give this form a different name, "
                                     f"or use Replace on Form {f.serial} to update it.")


@app.get("/api/forms")
def list_forms(staff: Staff = Depends(require("forms")), db: Session = Depends(get_db)):
    return [_form_out(f) for f in _active_forms(db)]


@app.get("/api/forms-ocr")
def forms_ocr_status(staff: Staff = Depends(require("forms"))):
    """Can scanned forms and photos be read here (OCRia-nano-1.5)?"""
    from . import ocr
    return ocr.status()


@app.post("/api/forms/upload")
def upload_form(file: UploadFile = File(...), replace: str = Form(""), staff: Staff = Depends(require("admin")),
                db: Session = Depends(get_db)):
    """Add a form from a PDF, a scanned PDF or a photo (scans and photos are read with OCR).
    `replace`: the id of a form this upload is a new version of; it keeps that form's number."""
    data = file.file.read(forms.MAX_PDF_BYTES + 1)
    if len(data) > forms.MAX_PDF_BYTES:
        raise HTTPException(413, f"The file is larger than {forms.MAX_PDF_BYTES // (1024 * 1024)} MB")
    try:
        parsed = forms.read_upload(data)
    except forms.FormError as e:
        raise HTTPException(400, str(e))
    active = _active_forms(db)
    old = None
    if replace:
        old = next((f for f in active if f.id == replace), None)
        if not old:
            raise HTTPException(404, "The form to replace was not found (or it was already replaced: reload)")
    elif parsed["code"]:   # a new version of Form A replaces the old one
        old = next((f for f in active if f.code == parsed["code"]), None)
    serial = old.serial if old else _next_serial(db)
    _check_unique_title(db, parsed["title"], serial)
    if old:
        old.active = False
    f = FormDoc(code=parsed["code"] or (old.code if old else ""), title=parsed["title"], serial=serial,
                filename=Path(file.filename or "form.pdf").name[:120], pdf=data, mime=parsed["mime"],
                fields_json=json.dumps(parsed["fields"], ensure_ascii=False), uploaded_by=staff.username,
                updated_by=staff.username if old else None)
    db.add(f)
    db.flush()
    log_event(db, staff.username, "form.replace" if old else "form.upload", f.id,
              f"Form {serial} {f.title}, {len(parsed['fields'])} boxes" + (" (OCR)" if parsed["ocr"] else ""))
    db.commit()
    return {**_form_out(f), "replaced": bool(old), "ocr": parsed["ocr"]}


@app.delete("/api/forms/{form_id}")
def remove_form(form_id: str, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    """Callers can no longer get help with the form. Old call records keep its boxes; its number is not reused."""
    f = db.get(FormDoc, form_id)
    if not f:
        raise HTTPException(404, "Form not found")
    f.active = False
    log_event(db, staff.username, "form.remove", form_id, f"Form {f.serial} {f.title}")
    db.commit()
    return {"ok": True}


@app.get("/api/forms/{form_id}/pdf")
def form_pdf(form_id: str, staff: Staff = Depends(require("forms")), db: Session = Depends(get_db)):
    f = db.get(FormDoc, form_id)
    if not f:
        raise HTTPException(404, "Form not found")
    return Response(f.pdf, media_type=f.mime or "application/pdf",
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
    if call.status == dialogue.STATUS_DIAL_FAILED:   # retry only a provider outage, never a set-up problem
        source = "dial_failed" if st.get("dial_retry") else None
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
    payload = jobs.crm_payload(call, f"{telephony.base_url()}/record.html?id={call.id}")
    if os.getenv("CRM_WEBHOOK_URL"):
        threading.Thread(target=jobs.send_crm, args=(payload,), daemon=True).start()


def _dial_failed(db: Session, call: Call, reason: str) -> None:
    """The phone provider refused to place the call: "Dial failed" with its reason, not "No answer" (nobody was
    rung). Retried later only when that can help (the provider was down or busy), never for a set-up problem."""
    st = call.state
    st.update(ended=True, status=dialogue.STATUS_DIAL_FAILED, step="ended", ended_reason=f"Dial failed: {reason}",
              dial_retry=telephony.can_retry(reason))
    call.state = st
    _finish(db, call)


def _finish(db: Session, call: Call) -> None:
    s = call.state
    call.status = s["status"]
    if s["ended"] and not call.ended_at:
        call.ended_at = datetime.now(timezone.utc)
        if call.flow != "form" and call.customer_id != GUEST_ID:
            call.customer.status = (s.get("wf") or {}).get("customer_status") or s["status"]
        db.flush()
        _on_ended(db, call)


def _get_call(db: Session, call_id: str, staff: "Staff | None" = None) -> Call:
    call = db.get(Call, call_id)
    if not call or (staff is not None and not _mine(staff, call.customer.org_id)):
        raise HTTPException(404, "Call not found")
    return call


def new_call(db: Session, cust: Customer, channel: str, by: str, language: str | None = None, flow: str = "kyc") -> Call:
    """A phone call about to be dialled. Its opening line's speech is made while the phone rings."""
    call = _start(db, cust, channel, by, language, flow)[0]
    if channel != "browser":
        _warm_opening(call)
    return call


def _engine_customer(call: Call) -> dict:
    info = call.customer.as_engine_dict()
    if call.customer_id == GUEST_ID:
        info["name"] = ""   # greeted without a name
    return info


def _call_forms(db: Session, state: dict) -> list[dict]:
    """Active forms, plus the one this call is about if an admin replaced it meanwhile."""
    rows = db.query(FormDoc).filter((FormDoc.active.is_(True)) | (FormDoc.id == state.get("form_id"))).order_by(FormDoc.serial, FormDoc.created_at).all()
    # A form replaced during this call: the caller keeps the version they started with (one per number).
    mine = next((f for f in rows if f.id == state.get("form_id")), None)
    return [f.as_engine_dict() for f in rows if not (mine and f is not mine and f.serial == mine.serial)]


def _start(db: Session, cust: Customer, channel: str, by: str, language: str | None = None,
           flow: str = "kyc") -> tuple[Call, dict]:
    settings.set_org(_cust_org(cust))
    biz = _biz()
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
        state, utt = workflows.start(wf.as_engine_dict(), info, biz, otp_sender=_otp_sender(db, call),
                                     inbound=by == "inbound")
        state, utt = _handover(db, call, state, utt, info)
    elif flow == "form":
        if cust.id == GUEST_ID:
            info["name"] = ""
        # staff rang this customer (phone, queue or call link) *for* form help: Astra opens with "which form?";
        # a customer who rang us, and the browser simulator of that, still get the "form or KYC?" menu
        state, utt = form_agent.start(info, biz, _call_forms(db, {}), ask_lang=by == "inbound",
                                      pick_form=channel != "browser" and by != "inbound" and cust.id != GUEST_ID)
    else:
        state, utt = dialogue.start(info, biz)
    if call.flow == "form" and state.get("flow") != "form":
        call.flow = "kyc"   # no form uploaded: the form call went straight on to the KYC call
    if channel != "browser":
        state["tel_org"] = None if by == "inbound" else _cust_org(cust)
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
        new_state, first = form_agent.start(info, _biz(), _call_forms(db, {}))
    else:
        new_state, first = dialogue.start(info, _biz())
    wf.pop("handover", None)
    wf.pop("handover_intro", None)
    new_state["wf"] = wf          # keeps the workflow's after-call actions
    for k in ("consent_at", "verification", "dob_heard", "pan_heard"):
        if state.get(k) and k in new_state:
            new_state[k] = state[k]
    call.flow = to if new_state.get("flow") == "form" or to != "form" else "kyc"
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
        text = sms.body(code, _biz()["name"])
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
        cust = _get_customer(db, staff, body.customer_id)
    if body.flow.startswith(workflows.FLOW_PREFIX):
        wf = db.get(Workflow, body.flow[len(workflows.FLOW_PREFIX):])
        if not wf or not _mine(staff, wf.org_id):
            raise HTTPException(404, "Workflow not found")
    if body.channel == "phone":
        settings.set_org(_cust_org(cust))   # dial with this customer's organisation's phone setup
        tst = telephony.status()
        if not tst["ready"]:
            raise HTTPException(400, "Phone calls are not set up: " + ("; ".join(tst["warnings"]) or "the phone call provider is none")
                                + ". Fix it on the Secrets screen, or use the browser call.")
        if not hours.can_start(org_id=_cust_org(cust)):
            raise HTTPException(409, hours.closed_message(_cust_org(cust)) + " Queue the call instead: it is dialled when calls open.")
        call = new_call(db, cust, tst["provider"], staff.username, body.language, body.flow)
        ok, ref = telephony.place_call(cust.phone, call.id)
        if not ok:
            _dial_failed(db, call, ref)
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
    settings.set_org(_cust_org(call.customer))
    biz = _biz()
    state = call.state
    if state.get("ended"):
        raise HTTPException(409, "Call has already ended")
    lang_before, step_before = state["lang"], state["step"]
    before = issues.snapshot(state)
    raw = (text or "").strip()
    if call.flow == "form":
        heard, private = form_agent.safe_transcript(raw, state) if raw and not silence else ("(silence)", False)
        state, utt, note = form_agent.handle(state, _engine_customer(call), biz, _call_forms(db, state), raw,
                                             confidence, silence, interrupted_at, _brain())
        if private:
            state.setdefault("redactions", []).append("private")
        _add_turn(call, "customer", heard, note, lang_before, step_before, confidence, kind=state["turn_kind"])
        if state.get("flow") != "form":   # the customer chose option 2: from here on this is a KYC call
            call.flow = "kyc"
        _add_turn(call, "agent", utt["text"], utt["en"], state["lang"], state["step"], kind=call.flow)
        call.state = state
        _log_issues(db, call, before, state, "" if private else raw, confidence, silence, step_before, lang_before)
        _finish(db, call)
        return utt, note
    is_wf = (call.flow or "").startswith(workflows.FLOW_PREFIX)
    if is_wf:
        state, utt, note = workflows.handle(state, call.customer.as_engine_dict(), biz, raw, confidence, silence,
                                            otp_sender=_otp_sender(db, call))
    else:
        state, utt, note = dialogue.handle(state, call.customer.as_engine_dict(), biz, raw, confidence, silence,
                                           otp_sender=_otp_sender(db, call), interrupted_at=interrupted_at,
                                           model=_brain())
    if silence or not raw:
        heard = "(silence)"
    elif step_before == "otp":
        heard = "[call code spoken: 4 digits, not stored]" if len(nlu.digit_string(raw)) == 4 else "[call code attempt, not stored]"
    elif step_before == "ask_detail":
        # an account number or similar was spoken: the transcript keeps only its last 4 digits
        heard = issues.mask(raw, keep=4, limit=None)
    elif step_before == "astra_id":
        # the branch-issued Astra ID is a secret: never in the transcript, the record or an export
        heard = ("[Astra ID spoken: 4 digits, not stored]" if len(nlu.digit_string(raw)) == 4
                 else "[Astra ID attempt, not stored]")
    else:
        heard, red = nlu.redact(raw)
        if red:
            state.setdefault("redactions", []).extend(red)
            note = f"{note} (redacted {', '.join(sorted(set(red)))})"
    # Side-conversation turns are tagged so reviewers can tell them from the KYC flow.
    _add_turn(call, "customer", heard, note, lang_before, step_before, confidence, kind=state.get("turn_kind", "kyc"))
    _log_issues(db, call, before, state, raw, confidence, silence, step_before, lang_before)
    if is_wf:
        state, utt = _handover(db, call, state, utt, _engine_customer(call))
    if not state.get("ended") and sum(t.speaker == "customer" for t in call.turns) >= MAX_CALL_TURNS:
        # "never hang up on someone still talking" needs a ceiling: hand the call to staff instead of going on forever
        utt = line("handoff", state["lang"], business=biz["name"])
        state.update(ended=True, status=dialogue.STATUS_NEEDS_HUMAN, step="ended",
                     ended_reason=f"Call reached {MAX_CALL_TURNS} customer turns without finishing")
        note = f"{note}; turn limit reached, handed to staff"
    agent_kind = "digression" if (state.get("digression") or {}).get("active") else ("form" if call.flow == "form" else "kyc")
    said_text, said_en = utt["text"], utt["en"]
    if state.get("step") == "ask_detail" or step_before == "ask_detail":   # a read-back: the number is spoken in full,
        said_text, said_en = (issues.mask(x, keep=4, limit=None) for x in (said_text, said_en))   # stored masked
    _add_turn(call, "agent", said_text, said_en, state["lang"], state["step"], kind=agent_kind)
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
        call = _get_call(db, call_id, staff)
        utt, note = _process_turn(db, call, body.text, body.confidence, body.silence, body.interrupted_at)
        db.commit()
        return _reply(call, utt, note)


def _log_issues(db: Session, call: Call, before: dict, state: dict, raw: str, confidence: float | None,
                silence: bool, step: str, lang: str) -> None:
    """Issue archive (issues.py): what went wrong in this turn, if anything. Never stops a call."""
    try:
        secret = step in dialogue.CODE_STEPS
        found = issues.detect(before, state, raw, confidence, silence, dialogue.LOW_CONFIDENCE, secret)
        if not found:
            return
        snippet = "[code step: not stored]" if secret else ("(silence)" if silence or not raw else issues.mask(raw))
        for kind, detail in found:
            _add_issue(db, call, kind, detail, step, lang, snippet)
    except Exception as e:
        log.warning("Call %s: could not log an issue (%s)", call.id, e)


def _add_issue(db: Session, call: Call, kind: str, detail: str, step: str | None, lang: str | None,
               snippet: str = "") -> None:
    db.add(CallIssue(call_id=call.id, org_id=_cust_org(call.customer), flow=call.flow or "kyc", lang=lang,
                     step=step, kind=kind, detail=(detail or "")[:200], snippet=snippet or None))


def _stream_issue(call_id: str, kind: str, detail: str) -> None:
    """From the live audio engine: e.g. the caller spoke but speech-to-text gave no words."""
    with SessionLocal() as db:
        call = db.get(Call, call_id)
        if call is not None:
            st = call.state
            _add_issue(db, call, kind, detail, st.get("step"), st.get("lang"), "(not recognised)")
            db.commit()


def _hangup(db: Session, call: Call, reason: str = "Call ended before completion; retry later") -> None:
    state = call.state
    if not state.get("ended") and any(t.speaker == "customer" for t in call.turns) and not (
            call.flow == "form" and state.get("explained")):
        _add_issue(db, call, "hangup_mid_flow", reason[:200], state.get("step"), state.get("lang"))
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
        call = _get_call(db, call_id, staff)
        _hangup(db, call)
        db.commit()
        return {"status": call.status}


@app.get("/api/calls/{call_id}/sms")
def call_sms(call_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Demo only: the SMS 'received' by the customer's phone, shown in the call simulator."""
    _get_call(db, call_id, staff)   # 404 for a call that does not exist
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
                         "pan_heard": s.get("pan_heard"), "sms_code": (s.get("otp") or {}).get("status"),
                         "astra_id": (s.get("astra_id_check") or {}).get("status")},
        "assisted": s.get("assisted"),
        "accessibility": {"slow_speech": bool(s.get("slow")), "callback_requested": bool(s.get("callback"))},
        "redactions": s.get("redactions", []),
        "fields": {"name": field("name"), "address": field("address")},
        "corrections": s.get("corrections", []),
        "transcript": [{"seq": t.seq, "at": _iso(t.at), "speaker": t.speaker, "lang": t.lang, "step": t.step,
                        "kind": t.kind or "kyc",
                        "text": t.text, "english": t.text_en, "confidence": t.confidence} for t in call.turns],
        "turn_taking": {"barge_ins": s.get("barge_ins", 0), "side_conversations": s.get("side_turns_total", 0),
                        "model_turns": s.get("model_turns", 0),
                        "model_replies_blocked": s.get("guardrail_blocks", [])},
        "moods": s.get("moods", []),
        "audit": {**chain, "anchor": anchor, "integrity": integrity},
        "disclaimer": "Form-filling help. Astra explains the boxes; the customer writes the answers on paper and they are not collected."
        if call.flow == "form" else "Recorded confirmation and follow-up layer. Does not replace SEBI in-person verification (IPV) or official KYC.",
    }


@app.get("/api/calls/{call_id}")
def get_call(call_id: str, staff: Staff = Depends(require("records")), db: Session = Depends(get_db)):
    call = _get_call(db, call_id, staff)
    rec = call.state.get("recording") or {}
    return {**_record(db, call), "recording": {"seconds": rec.get("seconds"), "stored": bool(rec.get("stored"))}
            if rec.get("sid") else None}


@app.get("/api/calls/{call_id}/download")
def download_call(call_id: str, format: str = "json", staff: Staff = Depends(require("records")),
                  db: Session = Depends(get_db)):
    rec = _record(db, _get_call(db, call_id, staff))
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
@app.get("/api/issues")
def issue_archive(days: int = 30, staff: Staff = Depends(require("review")), db: Session = Depends(get_db)):
    """The issue archive, grouped by flow step and language (most issues first), so staff can see which steps need
    better wording; plus the latest entries. Read-only: flows are only ever changed by people."""
    days = max(1, min(int(days), 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = _scope(db.query(CallIssue).filter(CallIssue.at >= since), staff, CallIssue.org_id) \
        .order_by(CallIssue.at.desc()).limit(5000).all()
    groups: dict[tuple, dict] = {}
    for r in rows:
        g = groups.setdefault((r.flow or "kyc", r.step or "?", r.lang or "?"),
                              {"flow": r.flow or "kyc", "step": r.step or "?", "lang": r.lang or "?",
                               "count": 0, "calls": set(), "kinds": {}})
        g["count"] += 1
        g["calls"].add(r.call_id)
        g["kinds"][r.kind] = g["kinds"].get(r.kind, 0) + 1
    out = sorted(groups.values(), key=lambda g: (-g["count"], g["step"], g["lang"]))
    for g in out:
        g["calls"] = len(g["calls"])
    totals: dict[str, int] = {}
    for r in rows:
        totals[r.kind] = totals.get(r.kind, 0) + 1
    return {"days": days, "total": len(rows), "kinds": issues.KINDS, "totals": totals, "groups": out[:200],
            "recent": [{"at": _iso(r.at), "call_id": r.call_id, "flow": r.flow, "step": r.step, "lang": r.lang,
                        "kind": r.kind, "detail": r.detail, "snippet": r.snippet} for r in rows[:100]]}


@app.get("/api/reviews")
def review_queue(staff: Staff = Depends(require("review")), db: Session = Depends(get_db)):
    out = []
    for call in _scope_calls(db.query(Call), staff).order_by(Call.started_at.desc()).all():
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
        call = _get_call(db, call_id, staff)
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
        call = _get_call(db, call_id, staff)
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
    for m in _scope_calls(db.query(SmsLog).join(Call, SmsLog.call_id == Call.id), staff).all():
        sms_by_call[m.call_id] = sms_by_call.get(m.call_id, 0) + 1
    costs = []
    unclear = (Turn.text_en.like("%nclear%")) | (Turn.text_en.like("%Low recognition%"))
    turn_stats = {cid: (n, int(u or 0)) for cid, n, u in
                  db.query(Turn.call_id, func.count(Turn.id), func.sum(case((unclear, 1), else_=0)))
                  .filter(Turn.speaker == "customer").group_by(Turn.call_id)}
    for call in _scope_calls(db.query(Call).filter(Call.flow != "form"), staff).all():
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
    out["callbacks"] = {s: _scope(db.query(Callback).join(Customer), staff, Customer.org_id).filter(Callback.status == s).count()
                        for s in ("scheduled", "done", "failed", "cancelled")}
    out["anchors"] = _anchor_summary(db, staff)
    helped = [c.state for c in _scope_calls(db.query(Call).filter(Call.flow == "form"), staff).all()]
    out["form_help"] = {"calls": len(helped), "boxes_explained": sum(len(s.get("explained", [])) for s in helped)}
    return out


# ------------------------------------------------------------------ admin: callbacks, retention, audit
@app.get("/api/callbacks")
def list_callbacks(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    return [{"id": cb.id, "customer_id": cb.customer_id, "customer": cb.customer.name, "language": cb.customer.language,
             "due_at": _iso(cb.due_at), "source": cb.source, "status": cb.status, "attempts": cb.attempts,
             "last_error": cb.last_error, "call_id": cb.call_id, "flow": cb.flow or "kyc",
             "workflow": _wf_name(db, cb.flow)}
            for cb in _scope(db.query(Callback).join(Customer), staff, Customer.org_id).order_by(Callback.due_at).all()]


def _wf_name(db: Session, flow: str | None) -> str | None:
    if not (flow or "").startswith(workflows.FLOW_PREFIX):
        return None
    wf = db.get(Workflow, flow[len(workflows.FLOW_PREFIX):])
    return wf.name if wf else "(deleted workflow)"


@app.post("/api/callbacks/{cb_id}/cancel")
def cancel_callback(cb_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    cb = db.get(Callback, cb_id)
    if not cb or not _mine(staff, cb.customer.org_id):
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


def _event_rows(db: Session, staff: Staff, q: str, user: str, action: str, days: int, limit: int) -> list[dict]:
    rows = _org_events(db, staff)
    if days:
        rows = rows.filter(StaffEvent.at >= (datetime.now(timezone.utc) - timedelta(days=days)).replace(tzinfo=None))
    if user:
        rows = rows.filter(func.lower(StaffEvent.username) == user.strip().lower())
    if action:
        rows = rows.filter(StaffEvent.action.like(f"{action.strip()}%"))
    if q:
        like = f"%{q.strip()}%"
        rows = rows.filter((StaffEvent.action.ilike(like)) | (StaffEvent.target.ilike(like)) | (StaffEvent.detail.ilike(like))
                           | (StaffEvent.username.ilike(like)))
    out = []
    for e in rows.order_by(StaffEvent.id.desc()).limit(max(1, min(limit, 5000))).all():
        try:
            changes = json.loads(e.changes) if e.changes else None
        except ValueError:
            changes = None
        out.append({"id": e.id, "at": _iso(e.at), "user": e.username, "action": e.action, "target": e.target,
                    "detail": e.detail, "changes": changes})
    return out


@app.get("/api/admin/events")
def staff_events(q: str = "", user: str = "", action: str = "", days: int = 0, limit: int = 500,
                 staff: Staff = Depends(require("audit")), db: Session = Depends(get_db)):
    return _event_rows(db, staff, q[:100], user[:80], action[:60], max(0, min(days, 3650)), limit)


@app.get("/api/admin/events.csv")
def staff_events_csv(q: str = "", user: str = "", action: str = "", days: int = 0,
                     staff: Staff = Depends(require("audit")), db: Session = Depends(get_db)):
    """The audit log as a spreadsheet, for root-cause analysis outside Astra."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "when (UTC)", "user", "action", "target", "detail", "changes"])
    for r in _event_rows(db, staff, q[:100], user[:80], action[:60], max(0, min(days, 3650)), 5000):
        # a cell starting with = + - @ would run as a formula in a spreadsheet: prefix it
        cells = [r["id"], r["at"], r["user"], r["action"], r["target"] or "", r["detail"] or "",
                 json.dumps(r["changes"], ensure_ascii=False) if r["changes"] else ""]
        w.writerow([("'" + c) if isinstance(c, str) and c[:1] in "=+-@\t\r" else c for c in cells])
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="astra-audit-log.csv"'})


def _org_events(db: Session, staff: Staff):
    q = db.query(StaffEvent)
    if staff.org_id:   # an organisation sees what its own people did
        q = q.filter(StaffEvent.org_id == staff.org_id, func.lower(StaffEvent.username).notin_(RESERVED_NAMES))
    return q


def _anchor_summary(db: Session, staff: Staff) -> dict:
    """The anchor log check. Platform staff see the whole log; an organisation sees only how many of its own calls
    are anchored and whether the log verifies, not the platform's call volume or where the file lives."""
    log = anchors.verify_log()
    if staff.org_id is None:
        return log
    mine = _scope_calls(db.query(Call).filter(Call.anchored.is_(True)), staff).count()
    return {"valid": log["valid"], "entries": mine, "broken_at": None,
            "reason": None if log["valid"] else "The anchor log failed its check. Tell the platform admin."}


@app.get("/api/admin/anchors")
def anchor_status(staff: Staff = Depends(require("audit")), db: Session = Depends(get_db)):
    return {**_anchor_summary(db, staff), "warnings": anchors.warnings() if staff.org_id is None else []}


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


def _require_call(db: Session, call_id: str, staff: "Staff | None" = None) -> None:
    """Provider proxy is only for real calls, so the paid key can't be used as an open relay."""
    call = db.get(Call, call_id) if call_id else None
    if not call or (staff is not None and not _mine(staff, call.customer.org_id)):
        raise HTTPException(403, "Unknown call")


@app.post("/api/tts")
async def tts(body: TTSIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    if providers.status()["active"] != "sarvam":
        raise HTTPException(503, "Sarvam key not set; the browser voice is used instead.")
    _require_call(db, body.call_id, staff)
    return await _speak(body)


async def _speak(body: "TTSIn") -> dict:
    if providers.status()["active"] != "sarvam":
        raise HTTPException(503, "Sarvam key not set; the browser voice is used instead.")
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
    _require_call(db, call_id, staff)
    call = db.get(Call, call_id)
    return await _hear(audio, lang, call.state.get("step") if call else None)


MIN_BACKUP_STT_BYTES = 6000   # shorter recordings are a click or a breath, not words worth a second recogniser


async def _hear(audio: UploadFile, lang: str, step: str | None = None) -> dict:
    if providers.status()["active"] != "sarvam":
        raise HTTPException(503, "Sarvam key not set; the browser speech recognition is used instead.")
    data = await audio.read(MAX_STT_BYTES + 1)
    if len(data) > MAX_STT_BYTES:
        raise HTTPException(413, "Audio too long")
    if not data:
        return {"transcript": "", "lang": None}
    mime = audio.content_type or "audio/webm"
    try:
        out = await providers.sarvam_stt(data, audio.filename or "speech.webm", mime, lang)
    except Exception as e:
        log.warning("STT provider error: %s", e)
        out = None
    if (not out or not str(out.get("transcript") or "").strip()) and len(data) >= MIN_BACKUP_STT_BYTES:
        heard = await _stt_backup(data, mime, lang or None, step)   # Sarvam heard nothing: Gemini listens
        if heard:
            return {"transcript": heard, "lang": (out or {}).get("lang"), "backup": True}
    if out is None:
        raise HTTPException(502, "Speech provider unavailable")
    return out


# ------------------------------------------------------------------ telephony webhooks (no staff login: token-checked)
async def _form(request: Request) -> dict:
    try:
        return {k: str(v) for k, v in (await request.form()).items()}
    except Exception:
        return {}


def _org_by_number(db: Session, dialled: str) -> Organization | None:
    """The organisation whose dedicated number was dialled, if any."""
    number = re.sub(r"[^\d+]", "", dialled or "")
    return db.query(Organization).filter(Organization.calling_number == number).first() if number else None


def _customer_by_phone(db: Session, caller: str, dialled: str = "") -> Customer | None:
    """The customer a caller ID belongs to. A withheld or junk number matches nobody (not even the guest record).
    A call to an organisation's dedicated number only ever matches that organisation's customers."""
    if not security.indian_mobile(caller):
        return None
    q = db.query(Customer).filter(Customer.phone_hash == security.phone_index(caller), Customer.id != GUEST_ID)
    owner = _org_by_number(db, dialled)
    if owner:
        q = q.filter(Customer.org_id == owner.id)
    found = q.order_by(Customer.created_at, Customer.id).limit(50).all()
    # the same number on file in two organisations is ambiguous: match nobody, so one organisation cannot
    # take over another's caller just by uploading the number
    if len({c.org_id for c in found}) != 1:
        return None
    return found[0]


@app.post("/api/telephony/{kind}/answer")
async def tel_answer(kind: str, request: Request, call_id: str, t: str = "", fallback: str = "",
                     db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form, db)
    call = _get_call(db, call_id)
    if kind == "twilio" and fallback:
        return Response(_twilio_fallback(db, call), media_type="application/xml")
    if kind == "twilio" and telephony.twilio_live_audio():   # live two-way audio: talk over Astra, Sarvam voices
        return Response(telephony.twilio_stream_twiml(call.id), media_type="application/xml")
    first = call.turns[0]
    return Response(telephony.response_xml(kind, first.text, call.state["lang"], call.id, False),
                    media_type="application/xml")


def _twilio_fallback(db: Session, call: Call) -> str:
    """The live audio stream closed (the <Redirect> after <Connect>). If the call is over, hang up; otherwise the
    stream failed (could not connect, or Astra's voice failed): carry on with Twilio's own voice and <Gather>, from
    the question Astra was on, instead of leaving the caller in silence."""
    st = call.state
    if st.get("ended") or call.ended_at:
        return telephony.response_xml("twilio", "", st.get("lang", "en"), call.id, True)
    st["live_audio_failed"] = True
    call.state = st
    log.warning("Call %s: live audio stream closed early; continuing with Twilio's voice", call.id)
    log_event(db, "telephony", "call.live_audio_fallback", call.id)
    db.commit()
    last = next((x for x in reversed(call.turns) if x.speaker == "agent"), None)
    parts = st.get("opening_parts") if sum(x.speaker == "agent" for x in call.turns) <= 1 else None
    return telephony.response_xml("twilio", last.text if last else "", st.get("lang", "en"), call.id, False,
                                  bool(st.get("slow")), parts=parts, hints=_lang_hints(st))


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
    cust = _customer_by_phone(db, caller, form.get("To", ""))
    wf = _armed("trigger.inbound", db, cust.org_id) if cust else None
    call, first = _start(db, cust or guest(db), kind, "inbound", flow=workflows.FLOW_PREFIX + wf.id if wf else "form")
    call.channel_ref = form.get("CallSid") or form.get("CallUUID")
    log_event(db, "telephony", "call.inbound", call.id)
    if kind == "twilio" and telephony.twilio_live_audio():
        st = call.state
        st["opening_parts"] = first.get("parts")   # "which language?" in several languages, each in its own voice
        call.state = st
        db.commit()
        _warm_opening(call)   # made while Twilio opens the stream: the caller is already on the line
        return Response(telephony.twilio_stream_twiml(call.id), media_type="application/xml")
    db.commit()
    return Response(telephony.response_xml(kind, first["text"], call.state["lang"], call.id, False,
                                           parts=first.get("parts"), hints=_lang_hints(call.state)),
                    media_type="application/xml")


def _lang_hints(state: dict) -> str | None:
    """While the caller picks a language, tell the phone's speech recogniser to expect language names."""
    return form_agent.fp.LANG_PICK_HINTS if state.get("step") == "lang_pick" else None


@app.post("/api/telephony/{kind}/turn")
async def tel_turn(kind: str, request: Request, call_id: str, t: str = "", db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form, db)
    text, conf = telephony.parse_speech(kind, form)

    def turn() -> str:
        with _call_lock(call_id):
            call = _get_call(db, call_id)
            if call.state.get("ended"):
                return telephony.response_xml(kind, "", call.state["lang"], call.id, True)
            if call.started_by == "inbound" and call.channel_ref and not call.state.get("rec_started") \
                    and telephony.record_calls():
                # a customer who rang in: record from their first answer (outbound calls record from the start)
                st = call.state
                st["rec_started"] = True
                call.state = st
                threading.Thread(target=telephony.start_recording, args=(call.channel_ref, call.id, settings.current_org()),
                                 daemon=True).start()
            utt, _ = _process_turn(db, call, text, conf, not text)
            db.commit()
            s = call.state
            return telephony.response_xml(kind, utt["text"], s["lang"], call.id, s["ended"], bool(s.get("slow")),
                                          wait=telephony.WRITING_TIMEOUT if s.get("cur") else 0,
                                          parts=utt.get("parts"), hints=_lang_hints(s))
    # the conversation model may take a few seconds: keep the event loop free
    return Response(await asyncio.to_thread(turn), media_type="application/xml")


@app.post("/api/telephony/{kind}/status")
async def tel_status(kind: str, request: Request, call_id: str, t: str = "", db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form, db)
    reason = str(form.get("CallStatus") or form.get("HangupCause") or form.get("Status") or "hangup")[:40]

    def end() -> None:
        with _call_lock(call_id):
            _hangup(db, _get_call(db, call_id), f"Phone call ended by network/customer ({reason}); retry later")
            db.commit()
    await asyncio.to_thread(end)
    return {"ok": True}


# ------------------------------------------------------------------ Exotel: speech calls over the Voicebot audio stream
def _exotel_reply(call: Call, utt: dict) -> "exotel_stream.Reply":
    s = call.state
    return exotel_stream.Reply(text=utt.get("text") or "", lang=s["lang"], parts=utt.get("parts"),
                               ended=bool(s.get("ended")), slow=bool(s.get("slow")),
                               wait=telephony.WRITING_TIMEOUT if s.get("cur") else telephony.GATHER_TIMEOUT,
                               detect_lang=s.get("step") == "lang_pick", step=str(s.get("step") or ""))


def _exotel_begin(info: dict) -> "tuple[str, exotel_stream.Reply] | None":
    """Which call a new stream belongs to: ours by token (calls we place), by Exotel's call SID (a flow we connected
    the customer to), or a new inbound call (a customer rang a number whose flow has the Voicebot applet)."""
    params, custom = info["params"], info["custom"]
    channel = "twilio" if info.get("dialect") == "twilio" else "exotel"
    call_id = params.get("call_id") or custom.get("call_id") or ""
    token = params.get("t") or custom.get("t") or ""
    keyed = bool(os.getenv("WEBHOOK_SECRET")) and secrets.compare_digest(params.get("key") or custom.get("key") or "",
                                                                          os.getenv("WEBHOOK_SECRET", ""))
    with SessionLocal() as db:
        call = None
        if call_id:
            # a call we placed: only its own token opens it, and a bad token or unknown call never falls through
            if not telephony.check_token(call_id, token):
                log.warning("Exotel stream refused: bad call token")
                return None
            call = db.get(Call, call_id)
            if call is None:
                return None
        elif channel == "twilio" or not keyed:
            log.warning("%s stream refused: no valid call token%s", channel.title(), "" if channel == "twilio" else " or webhook key")
            return None
        elif info["call_sid"]:
            # a flow we connected the customer to: only an outbound Exotel call, still live, placed in the last hour
            since = (datetime.now(timezone.utc) - timedelta(hours=1)).replace(tzinfo=None)
            mine = (Call.channel == "exotel", Call.started_by != "inbound", Call.started_at >= since)
            for _ in range(10):   # the dialler stores Exotel's SID just after Exotel accepts the call
                call = db.query(Call).filter(Call.channel_ref == info["call_sid"], *mine).first()
                if call or not db.query(Call.id).filter(Call.channel_ref.is_(None), *mine).first():
                    break
                time.sleep(0.5)
                db.expire_all()
        if call is not None:
            if call.channel != channel or call.state.get("ended"):
                return None
            settings.set_org(_tel_org(call))
            first = next((t for t in call.turns if t.speaker == "agent"), None)
            return call.id, _exotel_reply(call, {"text": first.text if first else "",
                                                 "parts": call.state.get("opening_parts")})
        # a customer rang in (only reached with the webhook key)
        settings.set_org(None)
        if not telephony.status()["ready"] or telephony.provider() != "exotel":
            return None
        caller, dialled = info["from"], info["to"]
        cust = _customer_by_phone(db, caller, dialled)
        wf = _armed("trigger.inbound", db, cust.org_id) if cust else None
        call, first = _start(db, cust or guest(db), "exotel", "inbound", flow=workflows.FLOW_PREFIX + wf.id if wf else "form")
        call.channel_ref = info["call_sid"] or None
        log_event(db, "telephony", "call.inbound", call.id)
        db.commit()
        return call.id, _exotel_reply(call, first)


def _exotel_turn(call_id: str, text: str, silence: bool) -> "exotel_stream.Reply":
    with SessionLocal() as db, _call_lock(call_id):
        call = db.get(Call, call_id)
        if call is None or call.state.get("ended"):
            return exotel_stream.Reply(text="", lang=call.state["lang"] if call else "en", ended=True)
        settings.set_org(_tel_org(call))
        utt, _ = _process_turn(db, call, text, None, silence)
        db.commit()
        return _exotel_reply(call, utt)


def _exotel_end(call_id: str, reason: str) -> None:
    with SessionLocal() as db, _call_lock(call_id):
        call = db.get(Call, call_id)
        if call is not None and call.channel == "twilio" and reason == exotel_stream.VOICE_FAILED:
            return   # the line is still up: Twilio's <Redirect> carries the call on (_twilio_fallback)
        if call is not None:
            settings.set_org(_tel_org(call))
            _hangup(db, call, f"Phone call ended by network/customer ({reason[:40]}); retry later")
            db.commit()


async def _stt_backup(audio: bytes, mime: str, lang: str | None, step: str | None) -> str:
    """Gemini listens when Sarvam heard nothing (Secrets: Backup speech recognition). Never at secret steps."""
    if not llm.stt_backup_on(step):
        return ""
    return await asyncio.to_thread(llm.gemini_transcribe, audio, mime, lang)


async def _exotel_stt_backup(wav: bytes, lang: str | None, step: str) -> str:
    return await _stt_backup(wav, "audio/wav", lang, step)


async def _exotel_stt(wav: bytes, lang: str | None) -> str:
    return (await providers.sarvam_stt(wav, "speech.wav", "audio/wav", lang))["transcript"]


_TTS_CACHE: "OrderedDict[tuple, bytes]" = OrderedDict()
_TTS_CACHE_MAX = 300   # ~300 phone-rate lines of a few seconds: a few tens of MB at most

# The opening line's speech, made while the phone rings: the caller hears Astra as soon as they answer instead of
# 3-5 s of silence while it is made. Kept in memory a few minutes only (it may hold the customer's name).
_WARM: "dict[tuple, tuple[float, Future]]" = {}
_WARM_LOCK = threading.Lock()
_WARM_TTL = 180
_WARM_RATE = 8000   # Twilio streams 8 kHz mu-law; Exotel phone lines are 8 kHz too
_WARM_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tts-warm")


def _warm_one(text: str, lang: str, pace: float) -> bytes:
    got = asyncio.run(providers.sarvam_tts(text, lang, pace, sample_rate=_WARM_RATE))
    return exotel_stream.from_wav(base64.b64decode(got["audio_base64"]), _WARM_RATE)


def _warm_opening(call: Call) -> None:
    """Start making the opening line's speech now (the call is being dialled, or Twilio is opening the stream)."""
    if os.getenv("ASTRA_TTS_WARM", "on").lower() == "off" or providers.status().get("active") != "sarvam":
        return
    try:
        first = next((t for t in call.turns if t.speaker == "agent"), None)
        reply = _exotel_reply(call, {"text": first.text if first else "", "parts": call.state.get("opening_parts")})
        pace = exotel_stream.speech_pace(reply)
        pieces = exotel_stream.speech_pieces(reply)
    except Exception as e:   # never stop a call from being placed
        log.warning("Call %s: could not prepare the opening speech early (%s)", call.id, e)
        return
    now = time.monotonic()
    with _WARM_LOCK:
        for k in [k for k, (t0, _) in _WARM.items() if now - t0 > _WARM_TTL]:
            del _WARM[k]
        for text, lang in pieces:
            key = (text, lang, _WARM_RATE, pace)
            if key in _TTS_CACHE or key in _WARM:
                continue
            ctx = contextvars.copy_context()   # the call's organisation (its own Sarvam key); one copy per piece:
            _WARM[key] = (now, _WARM_POOL.submit(ctx.run, _warm_one, text, lang, pace))   # a context runs in one thread at a time


async def _exotel_tts(text: str, lang: str, rate: int, pace: float) -> bytes:
    """Sarvam's voice for a line, as PCM at the call's rate. Most of Astra's lines are fixed (greeting, notice,
    consent, the KYC questions), so they are kept: the caller hears them at once instead of waiting a second or
    more for the speech to be made again. Lines with a customer's details are not kept (they hold personal data)."""
    key = (text, lang, rate, pace)
    hit = _TTS_CACHE.get(key)
    if hit is not None:
        _TTS_CACHE.move_to_end(key)
        return hit
    with _WARM_LOCK:
        warm = _WARM.get(key)
    if warm is not None:   # made (or being made) while the phone rang: wait for that instead of asking again
        try:
            return await asyncio.wrap_future(warm[1])
        except Exception as e:
            log.info("Speech made while ringing was not usable (%s); making it now", type(e).__name__)
    got = await providers.sarvam_tts(text, lang, pace, sample_rate=rate)
    pcm = await asyncio.to_thread(exotel_stream.from_wav, base64.b64decode(got["audio_base64"]), rate)   # CPU work: off the event loop
    if not any(ch.isdigit() for ch in text) and len(text) <= 400:   # dates, codes and addresses: never kept
        _TTS_CACHE[key] = pcm
        while len(_TTS_CACHE) > _TTS_CACHE_MAX:
            _TTS_CACHE.popitem(last=False)
    return pcm


@app.websocket("/api/telephony/exotel/stream")
async def exotel_stream_ws(ws: WebSocket):
    """Exotel's bidirectional Voicebot stream. Authorised by the per-call token (calls we place) or ?key=WEBHOOK_SECRET
    (a Voicebot applet in an Exotel flow); anything else is refused before the socket opens."""
    q = dict(ws.query_params)
    secret = os.getenv("WEBHOOK_SECRET", "")
    ok = (q.get("call_id") and telephony.check_token(q["call_id"], q.get("t", ""))) or \
         (secret and secrets.compare_digest(q.get("key", ""), secret))
    if not ok:
        await ws.close(code=1008)
        return
    await ws.accept()
    hooks = exotel_stream.Hooks(begin=_exotel_begin, turn=_exotel_turn, end=_exotel_end,
                                stt=_exotel_stt, tts=_exotel_tts, issue=_stream_issue,
                                stt_backup=_exotel_stt_backup)
    await exotel_stream.Session(ws, hooks, q).run()


@app.websocket("/api/telephony/twilio/stream")
async def twilio_stream_ws(ws: WebSocket):
    """Twilio Media Streams, both ways: the same live engine as Exotel calls (exotel_stream.py). Twilio allows no
    query string on a stream URL, so the socket is accepted and the call id and its per-call token, sent as
    <Parameter>s, are checked on the start message (_exotel_begin); a socket that never names its call is closed."""
    await ws.accept()
    hooks = exotel_stream.Hooks(begin=_exotel_begin, turn=_exotel_turn, end=_exotel_end,
                                stt=_exotel_stt, tts=_exotel_tts, issue=_stream_issue,
                                stt_backup=_exotel_stt_backup)
    await exotel_stream.Session(ws, hooks, {}, dialect="twilio").run()


def _check_webhook(kind: str, call_id: str, token: str, request: Request, form: dict, db: Session | None = None) -> None:
    if kind not in ("twilio", "plivo", "exotel"):
        raise HTTPException(404, "Unknown provider")
    if not telephony.check_token(call_id, token):
        raise HTTPException(403, "Bad webhook token")
    call = db.get(Call, call_id) if db is not None else None
    settings.set_org(_tel_org(call) if call else None)
    if kind == "twilio" and settings.get("TWILIO_AUTH_TOKEN"):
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
    cust = _customer_by_phone(db, caller, params.get("To") or params.get("CallTo") or params.get("to") or "")
    if cust:
        wf = _armed("trigger.missed_call", db, cust.org_id)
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


def _armed(trigger: str, db: Session, org_id: str | None = None) -> Workflow | None:
    """The switched-on workflow of this organisation that starts on this trigger (at most one per automatic trigger).
    Phone triggers use the organisation of the customer who called. Nothing runs for an organisation that is
    switched off or has its workflows feature turned off."""
    if org_id is not None:
        org = db.get(Organization, org_id)
        if not org or not org.active or "workflows" not in org.features:
            return None
    for wf in db.query(Workflow).filter(Workflow.active.is_(True), _org_eq(Workflow.org_id, org_id)) \
            .order_by(Workflow.updated_at.desc()).all():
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
            payload = {**jobs.crm_payload(call, f"{telephony.base_url()}/record.html?id={call.id}"),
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
                custs = db.query(Customer).filter(Customer.id != GUEST_ID, Customer.status == status,
                                                  _org_eq(Customer.org_id, wf.org_id)).limit(MAX_CSV_ROWS).all()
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


def _get_workflow(db: Session, wf_id: str, staff: "Staff | None" = None) -> Workflow:
    wf = db.get(Workflow, wf_id)
    if not wf or (staff is not None and not _mine(staff, wf.org_id)):
        raise HTTPException(404, "Workflow not found")
    return wf


def _clash(db: Session, wf: Workflow) -> str | None:
    mine = {t["type"] for t in workflows.triggers_of(wf.graph)} & set(AUTO_TRIGGERS)
    for other in db.query(Workflow).filter(Workflow.active.is_(True), Workflow.id != wf.id,
                                           _org_eq(Workflow.org_id, wf.org_id)).all():
        both = mine & {t["type"] for t in workflows.triggers_of(other.graph)}
        if both:
            return f"'{other.name}' is already switched on for '{workflows.BLOCKS[both.pop()]['label']}'. Switch it off first."
    return None


@app.get("/api/workflows/blocks")
def workflow_blocks(staff: Staff = Depends(require("workflows")), db: Session = Depends(get_db)):
    own = [_card_out(c) for c in _scope(db.query(WorkflowCard), staff, WorkflowCard.org_id).order_by(WorkflowCard.created_at).all()]
    sectors = dict(workflows.SECTORS)
    for c in own:
        sectors.setdefault(c["sector"], c["sector"])   # a company's own sector label
    return {"blocks": workflows.BLOCKS, "sectors": sectors,
            "templates": {k: {"name": v["name"], "description": v["description"], "sector": v["sector"]}
                          for k, v in workflows.all_templates().items()},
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
def create_card(body: CardIn, staff: Staff = Depends(require("workflows_edit")), db: Session = Depends(get_db)):
    sector = re.sub(r"\s+", " ", body.sector).strip()
    if body.kind == "block":
        try:
            payload = workflows.clean_card_block(body.block)
        except workflows.WorkflowError as e:
            raise HTTPException(400, str(e))
    elif body.kind == "flow":
        payload = _get_workflow(db, body.workflow_id or "", staff).graph
        if bad := workflows.structural_error(payload):
            raise HTTPException(400, bad)
    else:
        raise HTTPException(400, "kind must be block or flow")
    if _scope(db.query(WorkflowCard), staff, WorkflowCard.org_id).count() >= 500:
        raise HTTPException(400, "Too many cards: delete some first")
    card = WorkflowCard(name=body.name.strip(), sector=sector, kind=body.kind,
                        payload_json=_graph_json(payload), created_by=staff.username, org_id=staff.org_id)
    db.add(card)
    db.flush()
    log_event(db, staff.username, "workflow.card.create", card.id, f"{card.kind}: {card.name} ({sector})")
    db.commit()
    return _card_out(card)


@app.delete("/api/workflow-cards/{card_id}")
def delete_card(card_id: str, staff: Staff = Depends(require("workflows_edit")), db: Session = Depends(get_db)):
    card = db.get(WorkflowCard, card_id)
    if not card or not _mine(staff, card.org_id):
        raise HTTPException(404, "Card not found")
    log_event(db, staff.username, "workflow.card.delete", card.id, card.name)
    db.delete(card)
    db.commit()
    return {"ok": True}


@app.get("/api/workflows")
def list_workflows(staff: Staff = Depends(require("workflows")), db: Session = Depends(get_db)):
    return [_workflow_out(db, wf) for wf in _scope(db.query(Workflow), staff, Workflow.org_id).order_by(Workflow.updated_at.desc()).all()]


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
def create_workflow(body: WorkflowIn, staff: Staff = Depends(require("workflows_edit")), db: Session = Depends(get_db)):
    if body.template and body.template.startswith("card:"):   # a company's own flow card
        card = db.get(WorkflowCard, body.template[5:])
        if not card or card.kind != "flow" or not _mine(staff, card.org_id):
            raise HTTPException(400, "Unknown card")
        graph = json.loads(card.payload_json)
    elif body.template:
        if body.template not in workflows.all_templates():
            raise HTTPException(400, "Unknown template")
        graph = json.loads(json.dumps(workflows.all_templates()[body.template]["graph"]))
    else:
        graph = {"nodes": [{"id": "t1", "type": "trigger.manual", "x": 60, "y": 120, "config": {}}], "edges": []}
    graph_json = _graph_json(graph)
    wf = Workflow(name=body.name.strip(), description=body.description.strip(), graph_json=graph_json,
                  created_by=staff.username, updated_by=staff.username, org_id=staff.org_id)
    db.add(wf)
    db.flush()
    log_event(db, staff.username, "workflow.create", wf.id, wf.name)
    db.commit()
    return _workflow_out(db, wf, full=True)


@app.get("/api/workflows/{wf_id}")
def get_workflow(wf_id: str, staff: Staff = Depends(require("workflows")), db: Session = Depends(get_db)):
    return _workflow_out(db, _get_workflow(db, wf_id, staff), full=True)


@app.put("/api/workflows/{wf_id}")
def save_workflow(wf_id: str, body: WorkflowIn, staff: Staff = Depends(require("workflows_edit")), db: Session = Depends(get_db)):
    wf = _get_workflow(db, wf_id, staff)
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
def set_workflow_active(wf_id: str, body: ActiveIn, staff: Staff = Depends(require("workflows_edit")), db: Session = Depends(get_db)):
    with _ACTIVATE_LOCK:   # two admins switching on rival workflows at once: the second sees the first
        wf = _get_workflow(db, wf_id, staff)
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
def delete_workflow(wf_id: str, staff: Staff = Depends(require("workflows_edit")), db: Session = Depends(get_db)):
    wf = _get_workflow(db, wf_id, staff)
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
    replaced = [f for f in _active_forms(db) if f is old or (code and f.code == code)]   # new version replaces these
    serial = old.serial if old else (replaced[0].serial if replaced else _next_serial(db))
    _check_unique_title(db, body.title.strip(), serial)
    for f in replaced:
        f.active = False
    doc = FormDoc(code=code, title=body.title.strip(), serial=serial, mime=old.mime if old else "application/pdf",
                  fields_json=json.dumps(fields, ensure_ascii=False),
                  filename=old.filename if old else f"{(code or 'form').lower()}-designed",
                  pdf=old.pdf if old else b"", source=old.source if old else "designed",
                  uploaded_by=old.uploaded_by if old else staff.username, updated_by=staff.username)
    db.add(doc)
    db.flush()
    log_event(db, staff.username, "form.edit" if old else "form.design", doc.id, f"{code} {doc.title}, {len(fields)} boxes")
    db.commit()
    return doc


@app.get("/api/form-kinds")
def form_kinds(staff: Staff = Depends(require("forms"))):
    """Box kinds Astra has a spoken explanation for (the designer's 'Kind' list)."""
    return {"kinds": forms.KINDS, "languages": [{"code": c, "name": LANG_NAMES[c]} for c in LANGS]}


@app.post("/api/forms")
def design_form(body: FormIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    return _form_out(_new_form_version(db, staff, body, None))


@app.get("/api/forms/{form_id}")
def get_form(form_id: str, staff: Staff = Depends(require("forms")), db: Session = Depends(get_db)):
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
    if (f.mime or "application/pdf") != "application/pdf":   # a photo of the form: one page
        return 1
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
def form_page_image(form_id: str, page: int, staff: Staff = Depends(require("forms")), db: Session = Depends(get_db)):
    """One page of an uploaded form as a picture, so boxes can be marked on it in the designer."""
    f = db.get(FormDoc, form_id)
    if not f or not f.pdf:
        raise HTTPException(404, "This form has no PDF")
    if (f.mime or "application/pdf") != "application/pdf":   # a photo of the form is its own page picture
        if page != 1:
            raise HTTPException(404, "No such page")
        return Response(f.pdf, media_type=f.mime, headers={"Cache-Control": "private, max-age=300",
                                                           "X-Content-Type-Options": "nosniff"})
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
    calls = _scope_calls(db.query(Call).filter(Call.started_at >= now - timedelta(days=15)), staff).all()
    langs: dict[str, int] = {}
    for c in calls:
        d = c.started_at.replace(tzinfo=c.started_at.tzinfo or timezone.utc).astimezone(jobs.IST).date().isoformat()
        if d in per_day:
            per_day[d]["calls"] += 1
            per_day[d]["completed"] += c.status == dialogue.STATUS_COMPLETED
        langs[c.state.get("lang", "en")] = langs.get(c.state.get("lang", "en"), 0) + 1
    for (st, n) in _scope(db.query(Customer.status, func.count()).filter(Customer.id != GUEST_ID), staff, Customer.org_id) \
            .group_by(Customer.status).all():
        statuses[st] = n
    recent = _scope_calls(db.query(Call), staff).order_by(Call.started_at.desc()).limit(8).all()
    # each application's stage, from three small queries instead of loading every customer's calls
    open_ids = {cid for (cid,) in _scope_calls(db.query(Call.customer_id).filter(Call.ended_at.is_(None)), staff)}
    waiting = {cid: src for cid, src in _scope(db.query(Callback.customer_id, Callback.source).join(Customer), staff,
                                               Customer.org_id).filter(Callback.status.in_(["scheduled", "dialing"]))}
    stages = dict.fromkeys(STAGES, 0)
    for cid, st in _scope(db.query(Customer.id, Customer.status).filter(Customer.id != GUEST_ID), staff, Customer.org_id):
        stages[_stage(st, cid in open_ids, waiting.get(cid))] += 1
    pending_reviews = 0
    for c in _scope_calls(db.query(Call).filter(Call.ended_at.isnot(None)), staff).order_by(Call.started_at.desc()).limit(500).all():
        pending_reviews += sum(1 for x in c.state.get("corrections", []) if x.get("status") == "Flagged for staff review")
    week = [c for c in calls if c.started_at.replace(tzinfo=c.started_at.tzinfo or timezone.utc) >= now - timedelta(days=7)]
    done = [c for c in week if c.ended_at]
    return {
        "customers": sum(statuses.values()), "customer_status": statuses,
        "stages": stages, "stage_labels": STAGES,
        "calls_today": per_day[today.isoformat()]["calls"],
        "calls_7d": len(week),
        "completion_7d": round(100 * sum(c.status == dialogue.STATUS_COMPLETED for c in done) / len(done)) if done else None,
        "in_progress": _scope_calls(db.query(Call).filter(Call.ended_at.is_(None)), staff).count(),
        "pending_reviews": pending_reviews,
        "callbacks_scheduled": _scope(db.query(Callback).join(Customer), staff, Customer.org_id)
        .filter(Callback.status == "scheduled").count(),
        "workflows": {"total": _scope(db.query(Workflow), staff, Workflow.org_id).count(),
                      "active": _scope(db.query(Workflow), staff, Workflow.org_id).filter(Workflow.active.is_(True)).count()},
        "forms": db.query(FormDoc).filter(FormDoc.active.is_(True)).count(),
        "per_day": list(per_day.values()), "languages": langs,
        "recent": [{"id": c.id, "customer": c.customer.name, "status": c.status, "flow": c.flow,
                    "workflow": (c.state.get("wf") or {}).get("name"), "channel": c.channel,
                    "started_at": _iso(c.started_at), "lang": c.state.get("lang")} for c in recent],
    }


# ------------------------------------------------------------------ secrets (platform admin: any scope; org admin: own org)
class SecretsIn(BaseModel):
    org_id: str | None = None
    values: dict[str, str | None] = Field(default_factory=dict)


class SecretsTestIn(BaseModel):
    org_id: str | None = None
    what: str = "llm"   # llm | phone | voice


def _secret_scope(staff: Staff, org_id: str | None, db: Session) -> str | None:
    """The organisation whose secrets this request is about (None = platform defaults, platform admins only)."""
    if staff.org_id:
        if org_id and org_id != staff.org_id:
            raise HTTPException(403, "You can only manage your own organisation's secrets")
        return staff.org_id
    if org_id:
        if not db.get(Organization, org_id):
            raise HTTPException(404, "Organisation not found")
        return org_id
    return None


def _secrets_out(db: Session, scope: str | None) -> dict:
    groups = []
    for gkey, glabel in settings.GROUPS.items():
        fields = []
        for name, (label, group, secret, help_, choices) in settings.FIELDS.items():
            if group != gkey or (scope is not None and name in settings.PLATFORM_ONLY):
                continue
            own = db.query(OrgSecret).filter(OrgSecret.name == name, _org_eq(OrgSecret.org_id, scope)).first()
            value, where = settings.source(name, scope)
            if scope is not None and where != "org":
                # an organisation sees only that a value is inherited, never the platform's own settings
                shown, where = "", ("inherited" if value else None)
            else:
                # secrets never leave the server: only their last 4 characters
                shown = settings.masked(value) if secret else (value or "")
            fields.append({
                "name": name, "label": label, "secret": secret, "help": help_, "choices": list(choices),
                "set": bool(value), "source": where, "own": bool(own),
                "value": shown,
                "updated_by": own.updated_by if own else None, "updated_at": _iso(own.updated_at) if own else None,
            })
        groups.append({"key": gkey, "label": glabel, "fields": fields})
    with settings.use_org(scope):
        tst = telephony.status()
    # names of what is missing only, never values: safe for an organisation admin too
    phone = {"ready": tst["ready"], "provider": tst["provider"],
             "warnings": [w for w in tst["warnings"] if "WEBHOOK_SECRET" not in w]}
    return {"org_id": scope, "groups": groups, "phone": phone}


@app.get("/api/secrets")
def get_secrets(org_id: str | None = None, staff: Staff = Depends(require("secrets")), db: Session = Depends(get_db)):
    scope = _secret_scope(staff, org_id, db)
    out = _secrets_out(db, scope)
    out["scopes"] = ([{"id": None, "name": "Platform defaults (every organisation)"}]
                     + [{"id": o.id, "name": o.name} for o in db.query(Organization).order_by(Organization.name)]
                     if not staff.org_id else [{"id": staff.org_id, "name": staff.org_name}])
    return out


@app.put("/api/secrets")
def put_secrets(body: SecretsIn, staff: Staff = Depends(require("secrets")), db: Session = Depends(get_db)):
    scope = _secret_scope(staff, body.org_id, db)
    changed = []
    for name, value in body.values.items():
        if name not in settings.FIELDS:
            raise HTTPException(400, f"Unknown setting {name}")
        value = (value or "").strip()
        choices = settings.FIELDS[name][4]
        if value and choices and value.lower() not in choices:
            raise HTTPException(400, f"{settings.FIELDS[name][0]} must be one of {', '.join(choices)}")
        if len(value) > 4000 or _CONTROL.search(value):
            raise HTTPException(400, f"{settings.FIELDS[name][0]}: value is too long or has control characters")
        # endpoints set by an organisation must be public https hosts; the Exotel host must be Exotel's for anyone
        if value and (scope is not None or name == "EXOTEL_SUBDOMAIN") and (bad := settings.endpoint_problem(name, value)):
            raise HTTPException(400, f"{settings.FIELDS[name][0]} {bad}")
        if name in settings.PLATFORM_ONLY and scope is not None:
            raise HTTPException(403, f"{settings.FIELDS[name][0]} is set by the platform admin only")
        if value and (bad := settings.format_problem(name, value)):
            raise HTTPException(400, f"{settings.FIELDS[name][0]} {bad}")
        if name == "TELEPHONY_FROM" and value and scope is not None and db.query(Organization).filter(
                Organization.calling_number == re.sub(r"[^\d+]", "", value), Organization.id != scope).first():
            raise HTTPException(409, "This number is assigned to another organisation")
        row = db.query(OrgSecret).filter(OrgSecret.name == name, _org_eq(OrgSecret.org_id, scope)).first()
        if not value:
            if row:
                db.delete(row)
                changed.append(f"{name} cleared")
            continue
        value = value.lower() if choices else value
        if row:
            row.value, row.updated_by, row.updated_at = value, staff.username, datetime.now(timezone.utc)
        else:
            db.add(OrgSecret(org_id=scope, name=name, value=value, updated_by=staff.username))
        changed.append(name)
    # Twilio keys saved but no provider chosen here and the effective one is "none": the keys could never be used,
    # and the call screen would quietly offer browser calls only. Choose Twilio for this scope.
    if ((body.values.get("TWILIO_ACCOUNT_SID") or "").strip() and not (body.values.get("TELEPHONY_PROVIDER") or "").strip()
            and not db.query(OrgSecret).filter(OrgSecret.name == "TELEPHONY_PROVIDER", _org_eq(OrgSecret.org_id, scope)).first()
            and settings.get("TELEPHONY_PROVIDER", "none", org_id=scope).strip().lower() in ("", "none")):
        db.add(OrgSecret(org_id=scope, name="TELEPHONY_PROVIDER", value="twilio", updated_by=staff.username))
        changed.append("TELEPHONY_PROVIDER")
    if changed:
        # names only: the audit trail never holds a secret
        log_event(db, staff.username, "secrets.changed", scope or "platform", ", ".join(changed)[:500])
    db.commit()
    settings.invalidate()
    return _secrets_out(db, scope)


_LLM_BUNDLE_KEY = {"local": "LOCAL_LLM_URL", "gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "groq": "GROQ_API_KEY"}


@app.post("/api/secrets/test")
def test_secrets(body: SecretsTestIn, staff: Staff = Depends(require("secrets")), db: Session = Depends(get_db)):
    scope = _secret_scope(staff, body.org_id, db)
    settings.set_org(scope)
    out = _run_secrets_test(body.what)
    if scope is not None:
        key = ("TWILIO_ACCOUNT_SID" if body.what == "phone" else "SARVAM_API_KEY" if body.what == "voice"
               else _LLM_BUNDLE_KEY.get(llm.status().get("provider"), "ASTRA_LLM"))
        if not settings.bundle_owner(key, scope):
            # an organisation using the platform's setup learns only whether it works, not the platform's details
            return {"ok": out["ok"], "detail": "Works, using the platform's setup." if out["ok"] else
                    "Not working with the platform's setup. Add your own keys here, or ask the platform admin."}
    return out


VOICE_TEST_LINE = "ನಮಸ್ಕಾರ, ನಾನು ಆಸ್ಟ್ರಾ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹುಟ್ಟಿದ ದಿನಾಂಕ ಹೇಳಿ."


def _voice_test() -> dict:
    """Sarvam end to end: speak a Kannada line (text-to-speech), then hear that audio back (speech-to-text).
    Proves the key, both models and the round-trip time a caller will feel, without placing a call."""
    st = providers.status()
    if not st["sarvam_key_set"]:
        return {"ok": False, "detail": "SARVAM_API_KEY is not set, so Astra uses the browser's voice and Twilio calls "
                                       "use Twilio's own voice (no live interrupting). Add the key here."}

    async def run():
        t0 = time.monotonic()
        spoken = await providers.sarvam_tts(VOICE_TEST_LINE, "kn", 1.0, sample_rate=16000)
        t1 = time.monotonic()
        heard = await providers.sarvam_stt(base64.b64decode(spoken["audio_base64"]), "test.wav", "audio/wav", "kn")
        return round((t1 - t0) * 1000), round((time.monotonic() - t1) * 1000), heard.get("transcript") or ""

    try:
        tts_ms, stt_ms, said = asyncio.run(run())
    except Exception as e:   # the provider's own reason (bad key, quota, model name) is what staff need to see
        return {"ok": False, "detail": f"Sarvam refused the test: {str(e)[:240]}"}
    if not said.strip():
        return {"ok": False, "detail": f"Sarvam spoke the line ({tts_ms} ms) but heard nothing back. Check SARVAM_STT_MODEL."}
    notes = []
    if st["active"] != "sarvam":
        notes.append("Browser calls still use the browser's voice because VOICE_PROVIDER is not 'sarvam': set it to sarvam.")
    if telephony.provider() == "twilio":
        notes.append("Twilio calls use live two-way audio (callers can interrupt)." if telephony.twilio_live_audio()
                     else "Twilio live audio is off (TWILIO_LIVE_AUDIO), so phone callers cannot interrupt.")
    return {"ok": True, "detail": f"Sarvam works: Kannada speech made in {tts_ms} ms ({providers.SARVAM_TTS_MODEL}, "
                                  f"{providers.SARVAM_TTS_SPEAKER}) and heard back in {stt_ms} ms ({providers.SARVAM_STT_MODEL}) "
                                  f"as “{said[:120]}”. " + " ".join(notes)}


def _run_secrets_test(what: str) -> dict:
    body = SecretsTestIn(what=what)
    if body.what == "voice":
        return _voice_test()
    if body.what == "phone":
        st = telephony.status()
        if not st["ready"]:
            return {"ok": False, "detail": "; ".join(st["warnings"]) or "Phone calls are off (provider none)."}
        if st["provider"] != "twilio":
            return {"ok": True, "detail": f"{st['provider']} settings are complete (not checked online)."}
        sid = settings.get("TWILIO_ACCOUNT_SID")
        try:
            r = httpx.get(f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json",
                          auth=(sid, settings.get("TWILIO_AUTH_TOKEN")), timeout=10)
        except httpx.HTTPError as e:
            return {"ok": False, "detail": f"Could not reach Twilio ({type(e).__name__})"}
        if r.status_code != 200:
            return {"ok": False, "detail": f"Twilio refused these credentials (HTTP {r.status_code})"}
        acct = r.json()
        if str(acct.get("type", "")).lower() == "trial":
            # a trial can only run Twilio's sample scripts: every Astra call is refused (twilio.com/docs/usage/trials)
            return {"ok": False, "detail": f"Twilio account '{acct.get('friendly_name')}' (SID ending {sid[-5:]}) is still a "
                                           "Trial, so Twilio refuses Astra's calls. Upgrade this same account in the Twilio "
                                           "Console, or enter the SID and token of the upgraded account here. Until then, "
                                           "use Call link on the Customers page."}
        return {"ok": True, "detail": f"Twilio account '{acct.get('friendly_name')}' ({acct.get('type')}, {acct.get('status')}). "
                                      f"Live two-way audio: {'on' if telephony.twilio_live_audio() else 'off (needs SARVAM_API_KEY)'}. "
                                      f"Recording: {'on' if telephony.record_calls() else 'off'}."}
    st = llm.status()
    if not st["active"]:
        return {"ok": False, "detail": "; ".join(st["warnings"]) or "The conversation model is off (offline answers only)."}
    brain = _brain()
    if brain is None:
        return {"ok": False, "detail": "The model could not be set up; see the server log."}
    t0 = time.monotonic()
    reply = brain.converse({"lang": "en", "mode": "side", "step": "dob", "pending_question": "What is your date of birth?",
                            "history": [], "said": "Wait, who is calling? Is this a real bank call?", "mood": "worried",
                            "now": datetime.now(jobs.IST).strftime("%H:%M")})
    ms = round((time.monotonic() - t0) * 1000)
    if not reply:
        return {"ok": False, "detail": f"{st['provider']} ({st['model']}) gave no usable answer in {ms} ms. Check the key, URL and model."}
    return {"ok": True, "detail": f"{st['provider']} ({st['model']}) answered in {ms} ms: \u201c{reply.get('reply_en') or reply.get('reply')}\u201d"}


# ------------------------------------------------------------------ call links (Astra talks to the customer in their browser)
# When a phone call cannot reach the customer (a Twilio trial account, an international caller ID that Indian
# carriers flag or block, no Indian number yet), staff send the customer a private link instead. The customer taps
# it on their own phone and Astra talks with them live: the same conversation, interrupting, Sarvam voice and form
# help as a phone call, with no telephone network in between.
#
# The link is signed, names one customer and one kind of call, and expires (CALL_LINK_HOURS). It can start at most
# CALL_LINK_MAX_CALLS calls. Each call it starts gets its own key, so a request for one call cannot touch another.
# Nothing in the link reveals the customer: it is an opaque, signed token.
CALL_LINK_HOURS = int(os.getenv("CALL_LINK_HOURS") or "48")
CALL_LINK_MAX_CALLS = int(os.getenv("CALL_LINK_MAX_CALLS") or "5")
_LINK_KEY = security._derive(b"customer-call-links")
_LINK_RATE = _Recent()   # per address: starting calls and opening links (guessing is pointless, but keep it cheap)
_LINK_SPEECH = _Recent()  # per link call: voice requests (the Sarvam key must not become an open relay)


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _link_token(payload: dict) -> str:
    body = _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(_LINK_KEY, body.encode(), hashlib.sha256).digest()[:18]
    return f"{body}.{_b64u(sig)}"


def _link_payload(token: str, allow_expired: bool = False) -> dict:
    try:
        body, sig = (token or "").split(".", 1)
        want = _b64u(hmac.new(_LINK_KEY, body.encode(), hashlib.sha256).digest()[:18])
        if not hmac.compare_digest(want, sig):
            raise ValueError
        p = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if not isinstance(p, dict) or not all(k in p for k in ("c", "f", "e", "n")):
            raise ValueError
    except (ValueError, TypeError, binascii.Error, UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(404, "This call link is not valid. Ask us for a new one.")
    if not allow_expired and time.time() > p["e"]:
        raise HTTPException(410, "This call link has expired. Ask us for a new one.")
    return p


def _link_customer(db: Session, p: dict) -> Customer:
    cust = db.get(Customer, p["c"])
    if not cust or cust.id == GUEST_ID:
        raise HTTPException(404, "This call link is not valid. Ask us for a new one.")
    org = db.get(Organization, cust.org_id) if cust.org_id else None
    if org is not None and not org.active:
        raise HTTPException(410, "This call link is no longer active.")
    return cust


def _link_calls(db: Session, p: dict) -> int:
    return db.query(Call).filter(Call.started_by == f"link:{p['n']}").count()


def _link_call_key(call_id: str) -> str:
    return _b64u(hmac.new(_LINK_KEY, b"call:" + call_id.encode(), hashlib.sha256).digest()[:18])


def _link_call(db: Session, token: str, call_id: str, key: str) -> Call:
    """A call this link started, proven by its key. Works after the link expires, so a call in progress can finish."""
    p = _link_payload(token, allow_expired=True)
    call = db.get(Call, call_id) if call_id else None
    if (not call or call.started_by != f"link:{p['n']}" or not key
            or not hmac.compare_digest(_link_call_key(call.id), key)):
        raise HTTPException(403, "Unknown call")
    return call


def _link_guard(request: Request, limit: int = 30) -> None:
    if request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    if not _LINK_RATE.reserve({("link", _client_ip(request)): limit}):
        raise HTTPException(429, "Too many attempts. Please wait a few minutes and try again.")


class CallLinkIn(BaseModel):
    flow: str = "kyc"
    language: str | None = Field(None, max_length=10)


@app.post("/api/customers/{customer_id}/call-link")
def make_call_link(customer_id: str, body: CallLinkIn, request: Request, staff: Staff = Depends(require("calls")),
                   db: Session = Depends(get_db)):
    if body.flow not in ("kyc", "form") and not body.flow.startswith(workflows.FLOW_PREFIX):
        raise HTTPException(400, "flow must be kyc, form or flow:<workflow id>")
    if customer_id == GUEST_ID:
        raise HTTPException(400, "Choose a customer for the link")
    cust = _get_customer(db, staff, customer_id)
    if body.flow.startswith(workflows.FLOW_PREFIX):
        wf = db.get(Workflow, body.flow[len(workflows.FLOW_PREFIX):])
        if not wf or not _mine(staff, wf.org_id):
            raise HTTPException(404, "Workflow not found")
    lang = body.language if (body.language in LANGS or body.language == AUTO) else None
    expires = int(time.time()) + CALL_LINK_HOURS * 3600
    token = _link_token({"c": cust.id, "f": body.flow, "l": lang, "e": expires, "n": secrets.token_urlsafe(9)})
    settings.set_org(_cust_org(cust))
    base = (settings.get("PUBLIC_BASE_URL") or str(request.base_url)).rstrip("/")
    url = f"{base}/talk.html#{token}"
    biz = _biz()["name"]
    log_event(db, staff.username, "call.link_created", cust.id, f"{body.flow}, {CALL_LINK_HOURS} h")
    db.commit()
    return {"url": url, "expires_at": _iso(datetime.fromtimestamp(expires, timezone.utc).replace(tzinfo=None)),
            "max_calls": CALL_LINK_MAX_CALLS,
            "message": f"{biz}: please tap this link to talk with Astra, our voice assistant, about your KYC. "
                       f"It works in your language on your phone's browser. {url}"}


# The token travels in the request body, never in a URL path or query: paths end up in access logs and the audit
# trail, and anyone reading those could reuse the customer's link. The page itself keeps it after the '#'.
class TalkIn(BaseModel):
    token: str = Field(max_length=600)


@app.post("/api/talk/info")
def talk_info(body: TalkIn, request: Request, db: Session = Depends(get_db)):
    _link_guard(request, 60)
    p = _link_payload(body.token)
    cust = _link_customer(db, p)
    settings.set_org(_cust_org(cust))
    used = _link_calls(db, p)
    first = (cust.name or "").split()[0] if cust.name else ""
    return {"business": _biz()["name"], "first_name": first, "language": p.get("l") or cust.language or "en",
            "flow": "form" if p["f"] == "form" else "kyc", "voice": providers.status()["active"],
            "calls_left": max(0, CALL_LINK_MAX_CALLS - used),
            "expires_at": _iso(datetime.fromtimestamp(p["e"], timezone.utc).replace(tzinfo=None))}


class TalkStartIn(TalkIn):
    language: str | None = Field(None, max_length=10)


@app.post("/api/talk/start")
def talk_start(body: TalkStartIn, request: Request, db: Session = Depends(get_db)):
    _link_guard(request, 20)
    p = _link_payload(body.token)
    cust = _link_customer(db, p)
    if _link_calls(db, p) >= CALL_LINK_MAX_CALLS:
        raise HTTPException(429, "This link has been used for its calls. Ask us for a new one.")
    # one conversation at a time per link: an earlier one left open (a closed tab) ends here
    for old in db.query(Call).filter(Call.started_by == f"link:{p['n']}").all():
        if not old.state.get("ended"):
            with _call_lock(old.id):
                _hangup(db, old, "Customer started the call again from their link")
    lang = body.language if (body.language in LANGS or body.language == AUTO) else p.get("l")
    call, first = _start(db, cust, "link", f"link:{p['n']}", lang, p["f"])
    log_event(db, "customer-link", "call.link_started", call.id)
    db.commit()
    return {**_reply(call, first), "key": _link_call_key(call.id)}


class TalkTurnIn(TurnIn):
    token: str = Field(max_length=600)
    call_id: str = Field(max_length=64)
    key: str = Field(max_length=64)


@app.post("/api/talk/turn")
def talk_turn(body: TalkTurnIn, request: Request, db: Session = Depends(get_db)):
    if request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    with _call_lock(body.call_id):
        call = _link_call(db, body.token, body.call_id, body.key)
        utt, note = _process_turn(db, call, body.text, body.confidence, body.silence, body.interrupted_at)
        db.commit()
        out = _reply(call, utt, None)   # the internal note (what the engine decided) is for staff, not the customer
        out["private"] = bool(note and note.startswith("Private number"))
        return out


class TalkEndIn(TalkIn):
    call_id: str = Field(max_length=64)
    key: str = Field(max_length=64)


@app.post("/api/talk/hangup")
def talk_hangup(body: TalkEndIn, request: Request, db: Session = Depends(get_db)):
    if request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    with _call_lock(body.call_id):
        call = _link_call(db, body.token, body.call_id, body.key)
        _hangup(db, call, "Customer ended the call from their link")
        db.commit()
        return {"status": call.status}


def _link_speech_ok(call: Call) -> None:
    if call.state.get("ended"):
        raise HTTPException(409, "Call has already ended")
    if not _LINK_SPEECH.reserve({("speech", call.id): 400}):
        raise HTTPException(429, "Too many voice requests for this call")


class TalkTTSIn(TTSIn):
    token: str = Field(max_length=600)
    key: str = Field(max_length=64)


@app.post("/api/talk/tts")
async def talk_tts(body: TalkTTSIn, request: Request, db: Session = Depends(get_db)):
    if request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    call = _link_call(db, body.token, body.call_id, body.key)
    _link_speech_ok(call)
    settings.set_org(_cust_org(call.customer))
    return await _speak(body)


@app.post("/api/talk/stt")
async def talk_stt(request: Request, audio: UploadFile = File(...), lang: str = Form(""), token: str = Form(""),
                   call_id: str = Form(""), key: str = Form(""), db: Session = Depends(get_db)):
    if request.headers.get("x-astra") != "1":
        raise HTTPException(403, "Missing X-Astra header")
    call = _link_call(db, token, call_id, key)
    _link_speech_ok(call)
    settings.set_org(_cust_org(call.customer))
    return await _hear(audio, lang, call.state.get("step"))


# ------------------------------------------------------------------ test calls (a staff member calls their own phone)
TEST_CALLS_PER_DAY = int(os.getenv("TEST_CALLS_PER_DAY") or "2")
TEST_CALLS_PER_ORG_DAY = int(os.getenv("TEST_CALLS_PER_ORG_DAY") or "10")   # an organisation's whole team, per day
TEST_DOB, TEST_PAN = "1990-01-15", "1234"


class TestCallIn(BaseModel):
    phone: str = Field(max_length=40)
    language: str = Field("en", max_length=10)


def _test_calls_today(db: Session, username: str) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=1)
    return db.query(TestCall).filter(TestCall.username == username, TestCall.at >= since.replace(tzinfo=None)).count()


@app.get("/api/test-calls")
def list_test_calls(staff: Staff = Depends(require("test_call")), db: Session = Depends(get_db)):
    settings.set_org(staff.org_id)
    rows = db.query(TestCall).filter(TestCall.username == staff.username).order_by(TestCall.at.desc()).limit(10).all()
    out = []
    for t in rows:
        call = db.get(Call, t.call_id)
        if call:
            out.append({"call_id": call.id, "status": call.status, "started_at": _iso(call.started_at),
                        "recording": bool(call.state.get("recording")), "lang": call.state.get("lang")})
    tst = telephony.status()
    return {"left_today": max(0, TEST_CALLS_PER_DAY - _test_calls_today(db, staff.username)), "per_day": TEST_CALLS_PER_DAY,
            "phone_ready": tst["ready"] and tst["speech_dialogue"], "provider": tst["provider"],
            "recording": telephony.record_calls(), "answers": {"date_of_birth": TEST_DOB, "pan_last4": TEST_PAN},
            "calls": out, "warnings": tst["warnings"]}


@app.post("/api/test-calls")
def start_test_call(body: TestCallIn, staff: Staff = Depends(require("test_call")), db: Session = Depends(get_db)):
    """Astra calls the staff member's own phone with the KYC script, recorded, so they can hear it and then check the
    transcript, the answers Astra picked out and the recording. A few per day per person (TEST_CALLS_PER_DAY)."""
    settings.set_org(staff.org_id)
    tst = telephony.status()
    if not (tst["ready"] and tst["speech_dialogue"]):
        why = "; ".join(w for w in tst["warnings"] if "WEBHOOK_SECRET" not in w)
        raise HTTPException(400, "Phone calls are not set up" + (f": {why}" if why else "")
                            + ". An admin can fix this on the Secrets screen.")
    if not hours.can_start(org_id=staff.org_id):
        raise HTTPException(409, hours.closed_message(staff.org_id))
    if _test_calls_today(db, staff.username) >= TEST_CALLS_PER_DAY:
        raise HTTPException(429, f"You have used your {TEST_CALLS_PER_DAY} test calls for today. Try again tomorrow.")
    since = (datetime.now(timezone.utc) - timedelta(days=1)).replace(tzinfo=None)
    team = [u for (u,) in db.query(User.username).filter(_org_eq(User.org_id, staff.org_id))]   # platform staff share one cap
    if db.query(TestCall).filter(TestCall.username.in_(team), TestCall.at >= since).count() >= TEST_CALLS_PER_ORG_DAY:
        raise HTTPException(429, f"Your team has used its {TEST_CALLS_PER_ORG_DAY} test calls for today.")
    phone = security.indian_mobile(body.phone)
    if not phone:
        raise HTTPException(400, "Enter a 10-digit Indian mobile number (on a Twilio trial it must be a verified number).")
    lang = body.language if body.language in LANGS else "en"
    h = security.phone_index(phone)
    cust = db.query(Customer).filter(Customer.phone_hash == h, Customer.purpose == "Test call",
                                     _org_eq(Customer.org_id, staff.org_id)).first()
    if cust is None:
        cust = Customer(name=f"Test call ({staff.username})", language=lang, date_of_birth=TEST_DOB, pan_last4=TEST_PAN,
                        address="Test address, MG Road, Bengaluru, Karnataka", purpose="Test call", status="Test",
                        org_id=staff.org_id)
        cust.set_phone(phone)
        db.add(cust)
        db.flush()
    call = new_call(db, cust, tst["provider"], staff.username, lang, "kyc")
    ok, ref = telephony.place_call(phone, call.id)
    if not ok:
        _dial_failed(db, call, ref)
        db.commit()
        raise HTTPException(502, f"Could not place the call: {ref}")
    call.channel_ref = ref
    db.add(TestCall(username=staff.username, call_id=call.id))
    log_event(db, staff.username, "call.test_started", call.id)
    db.commit()
    return {"call_id": call.id, "left_today": max(0, TEST_CALLS_PER_DAY - _test_calls_today(db, staff.username)),
            "answers": {"date_of_birth": TEST_DOB, "pan_last4": TEST_PAN}}


# ------------------------------------------------------------------ call recordings (Twilio keeps the audio)
@app.post("/api/telephony/{kind}/recording")
async def tel_recording(kind: str, request: Request, call_id: str, t: str = "", db: Session = Depends(get_db)):
    form = await _form(request)
    _check_webhook(kind, call_id, t, request, form, db)
    rec_sid = str(form.get("RecordingSid") or "")
    if form.get("RecordingStatus", "completed") != "completed" or not re.fullmatch(r"RE[0-9a-f]{32}", rec_sid):
        return {"ok": True}

    def save() -> None:
        with _call_lock(call_id):
            call = _get_call(db, call_id)
            st = call.state
            st["recording"] = {"sid": rec_sid, "seconds": int(form.get("RecordingDuration") or 0) or None}
            call.state = st
            log_event(db, "telephony", "call.recording_ready", call.id)
            db.commit()
    await asyncio.to_thread(save)
    # keep Astra's own encrypted copy of the audio; Twilio answers the webhook first, so download afterwards
    threading.Thread(target=_keep_recording, args=(call_id, rec_sid, org_of_call(call_id)), daemon=True).start()
    return {"ok": True}


def org_of_call(call_id: str) -> str | None:
    with SessionLocal() as s:
        call = s.get(Call, call_id)
        return _tel_org(call) if call else None


def _keep_recording(call_id: str, rec_sid: str, org: str | None) -> bytes | None:
    """Download the recording with the account that made the call and store it encrypted (recordings.py)."""
    with settings.use_org(org):
        got = telephony.fetch_recording(rec_sid)
    if not got:
        return None
    audio = got[0]
    try:
        size = recordings.save(call_id, audio)
    except (OSError, ValueError) as e:
        log.warning("Could not keep the recording of call %s: %s", call_id, e)
        return audio
    with _call_lock(call_id), SessionLocal() as s:
        call = s.get(Call, call_id)
        if call:
            st = call.state
            if (st.get("recording") or {}).get("sid") == rec_sid:
                st["recording"] = {**st["recording"], "stored": True, "bytes": size}
                call.state = st
                log_event(s, "telephony", "call.recording_stored", call_id, f"{size} bytes")
                s.commit()
    return audio


@app.get("/api/calls/{call_id}/recording")
def call_recording(call_id: str, staff: Staff = Depends(require("records")), db: Session = Depends(get_db)):
    call = _get_call(db, call_id, staff)
    rec = call.state.get("recording") or {}
    if not rec.get("sid"):
        raise HTTPException(404, "No recording for this call")
    audio = recordings.load(call.id)   # Astra's own copy; if the download failed earlier, fetch and keep it now
    if audio is None:
        audio = _keep_recording(call.id, rec["sid"], _tel_org(call))
    if audio is None:
        raise HTTPException(502, "The recording could not be fetched from the phone provider")
    log_event(db, staff.username, "call.recording_played", call.id)
    db.commit()
    mime = "audio/mpeg"
    return Response(audio, media_type=mime, headers={"Cache-Control": "private, no-store",
                                                     "Content-Disposition": f'inline; filename="call-{call.id}.mp3"'})


# ------------------------------------------------------------------ queue calls to one or many customers
MAX_QUEUE_CALLS = int(os.getenv("MAX_QUEUE_CALLS") or "200")


class QueueCallsIn(BaseModel):
    customer_ids: list[str] = Field(min_length=1, max_length=MAX_QUEUE_CALLS)
    flow: str = Field("kyc", max_length=80)
    at: datetime | None = None    # when to start (IST if no offset); empty = as soon as calls are open


class UnqueueIn(BaseModel):
    customer_ids: list[str] = Field(min_length=1, max_length=MAX_QUEUE_CALLS)


@app.post("/api/calls/queue")
def queue_calls(body: QueueCallsIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Queue phone calls to one or many customers, now or at a set time. The background worker dials them a few
    at a time (MAX_DIALS_PER_ROUND), from the organisation's calling number, only inside its calling hours."""
    if body.flow not in ("kyc", "form") and not body.flow.startswith(workflows.FLOW_PREFIX):
        raise HTTPException(400, "flow must be kyc, form or flow:<workflow id>")
    if body.flow.startswith(workflows.FLOW_PREFIX):
        wf = db.get(Workflow, body.flow[len(workflows.FLOW_PREFIX):])
        if not wf or not _mine(staff, wf.org_id):
            raise HTTPException(404, "Workflow not found")
        if workflows.validate(wf.graph):
            raise HTTPException(400, f"Workflow '{wf.name}' has problems: open it in the builder and fix them first")
    now = datetime.now(timezone.utc)
    start = now
    if body.at:
        at = (body.at if body.at.tzinfo else body.at.replace(tzinfo=hours.IST)).astimezone(timezone.utc)
        if at > now + timedelta(days=30):
            raise HTTPException(400, "Schedule calls at most 30 days ahead")
        start = max(at, now)
    queued, skipped, ready = [], [], {}
    for cid in dict.fromkeys(body.customer_ids):
        cust = db.get(Customer, cid)
        if not cust or cust.id == GUEST_ID or not _mine(staff, cust.org_id):
            skipped.append({"customer_id": cid, "name": None, "reason": "not found"})
            continue
        org = cust.org_id
        if org not in ready:
            settings.set_org(org)
            ready[org] = telephony.status()["ready"]
        if not ready[org]:
            skipped.append({"customer_id": cid, "name": cust.name, "reason": "phone calls are not set up for this organisation"})
            continue
        if not cust.phone:
            skipped.append({"customer_id": cid, "name": cust.name, "reason": "no phone number"})
            continue
        pending = next((c for c in cust.callbacks if c.status == "scheduled" and (c.flow or "kyc") == body.flow), None)
        if pending:
            skipped.append({"customer_id": cid, "name": cust.name, "reason": f"already queued ({_iso(pending.due_at)})",
                            "due_at": _iso(pending.due_at)})
            continue
        cb = jobs.schedule_callback(db, cust, "staff", now=start, flow=body.flow, minutes=0, by=staff.username)
        if cb is None:
            skipped.append({"customer_id": cid, "name": cust.name, "reason": "could not be queued"})
            continue
        db.flush()
        queued.append({"customer_id": cust.id, "name": cust.name, "callback_id": cb.id, "due_at": _iso(cb.due_at),
                       "moved_to_hours": jobs.in_window(start, org_id=org) > start})
    if not queued and skipped and all("not set up" in x["reason"] for x in skipped):
        raise HTTPException(400, "Phone calls are not set up. An admin can add a phone provider on the Secrets screen.")
    log_event(db, staff.username, "calls.queued", None,
              f"{len(queued)} queued, {len(skipped)} skipped, flow {body.flow}" + (f", from {_iso(start)}" if body.at else ""))
    db.commit()
    settings.set_org(staff.org_id)
    return {"queued": len(queued), "calls": queued, "skipped": skipped, "hours": hours.fmt(hours.window(staff.org_id)),
            "open_now": hours.can_start(org_id=staff.org_id), "per_round": jobs.MAX_DIALS_PER_ROUND}


@app.post("/api/calls/queue/cancel")
def unqueue_calls(body: UnqueueIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Cancel every queued (not yet dialled) call to these customers."""
    n = 0
    for cid in dict.fromkeys(body.customer_ids):
        cust = db.get(Customer, cid)
        if not cust or cust.id == GUEST_ID or not _mine(staff, cust.org_id):
            continue
        for cb in cust.callbacks:
            if cb.status == "scheduled":
                cb.status = "cancelled"
                n += 1
    log_event(db, staff.username, "calls.unqueued", None, f"{n} cancelled")
    db.commit()
    return {"cancelled": n}


# ------------------------------------------------------------------ call queue page: see, edit, reorder, delete
SOURCE_LABEL = {"staff": "Queued by staff", "customer_request": "Customer asked to be called back",
                "no_answer": "Retry after no answer", "missed_call": "Customer gave a missed call",
                "workflow": "Workflow"}


class QueueEditIn(BaseModel):
    due_at: datetime | None = None
    flow: str | None = Field(default=None, max_length=80)


class QueueOrderIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=1000)


def _queue_item(db: Session, cb: Callback) -> dict:
    c = cb.customer
    return {"id": cb.id, "customer": {"id": c.id, "name": c.name, "phone": c.phone}, "due_at": _iso(cb.due_at),
            "status": cb.status, "source": cb.source, "source_label": SOURCE_LABEL.get(cb.source, cb.source),
            "flow": cb.flow or "kyc", "workflow": _wf_name(db, cb.flow), "created_by": cb.created_by,
            "attempts": cb.attempts, "last_error": cb.last_error, "call_id": cb.call_id, "created_at": _iso(cb.created_at)}


def _my_callback(db: Session, staff: Staff, cb_id: str) -> Callback:
    cb = db.get(Callback, cb_id)
    if not cb or not _mine(staff, cb.customer.org_id):
        raise HTTPException(404, "Queued call not found")
    return cb


@app.get("/api/queue")
def call_queue(staff: Staff = Depends(require("customers")), db: Session = Depends(get_db)):
    """Calls waiting to be dialled, in dialling order, and the most recent finished ones."""
    rows = _scope(db.query(Callback).join(Customer), staff, Customer.org_id)
    waiting = rows.filter(Callback.status.in_(["scheduled", "dialing"])).order_by(Callback.due_at, Callback.created_at).all()
    recent = _scope(db.query(Callback).join(Customer), staff, Customer.org_id) \
        .filter(Callback.status.in_(["done", "failed", "cancelled"])).order_by(Callback.created_at.desc()).limit(50).all()
    settings.set_org(staff.org_id)
    tst = telephony.status()
    return {"waiting": [_queue_item(db, cb) for cb in waiting], "recent": [_queue_item(db, cb) for cb in recent],
            "hours": hours.fmt(hours.window(staff.org_id)), "open_now": hours.can_start(org_id=staff.org_id),
            "per_round": jobs.MAX_DIALS_PER_ROUND, "phone_ready": tst["ready"], "number": tst["number"],
            "can_edit": "calls" in staff.perms}


@app.patch("/api/queue/{cb_id}")
def edit_queued_call(cb_id: str, body: QueueEditIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Change when a waiting call is dialled (moved into calling hours) or which workflow it follows."""
    cb = _my_callback(db, staff, cb_id)
    if cb.status != "scheduled":
        raise HTTPException(409, f"This call is already {cb.status}")
    before = {"due_at": _iso(cb.due_at), "flow": cb.flow}
    if body.flow is not None:
        flow = body.flow.strip() or "kyc"
        if flow != "kyc" and not flow.startswith(workflows.FLOW_PREFIX):
            raise HTTPException(400, "flow must be kyc or flow:<workflow id>")
        if flow.startswith(workflows.FLOW_PREFIX):
            wf = db.get(Workflow, flow[len(workflows.FLOW_PREFIX):])
            if not wf or not _mine(staff, wf.org_id):
                raise HTTPException(404, "Workflow not found")
        cb.flow = flow
    if body.due_at is not None:
        now = datetime.now(timezone.utc)
        at = (body.due_at if body.due_at.tzinfo else body.due_at.replace(tzinfo=hours.IST)).astimezone(timezone.utc)
        if at > now + timedelta(days=30):
            raise HTTPException(400, "Schedule calls at most 30 days ahead")
        cb.due_at = jobs.in_window(max(at, now), org_id=cb.customer.org_id)
    after = {"due_at": _iso(cb.due_at), "flow": cb.flow}
    diff = {k: [before[k], after[k]] for k in after if before[k] != after[k]}
    log_event(db, staff.username, "queue.edited", cb.id, ", ".join(diff) or "no change", changes=diff or None)
    db.commit()
    return _queue_item(db, cb)


@app.post("/api/queue/order")
def reorder_queue(body: QueueOrderIn, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Put waiting calls in a new dialling order. The calls keep the same set of times, handed out in the new
    order (a second apart where several shared one time), so nothing is pulled earlier than its slot allowed."""
    ids = list(dict.fromkeys(body.ids))
    cbs = [_my_callback(db, staff, i) for i in ids]
    if any(cb.status != "scheduled" for cb in cbs):
        raise HTTPException(409, "Only calls still waiting can be moved")
    utc = lambda d: d.replace(tzinfo=d.tzinfo or timezone.utc)   # noqa: E731
    slots = sorted(utc(cb.due_at) for cb in cbs)
    prev = None
    for cb, slot in zip(cbs, slots):
        due = slot if prev is None or slot > prev else prev + timedelta(seconds=1)
        cb.due_at = due
        prev = due
    log_event(db, staff.username, "queue.reordered", None, f"{len(cbs)} calls")
    db.commit()
    return {"ok": True}


@app.post("/api/queue/{cb_id}/next")
def call_next(cb_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Move a waiting call to the front: it is dialled in the next round (inside calling hours)."""
    cb = _my_callback(db, staff, cb_id)
    if cb.status != "scheduled":
        raise HTTPException(409, f"This call is already {cb.status}")
    now = datetime.now(timezone.utc)
    first = _scope(db.query(Callback).join(Customer), staff, Customer.org_id) \
        .filter(Callback.status == "scheduled").order_by(Callback.due_at).first()
    earliest = min(now, first.due_at.replace(tzinfo=first.due_at.tzinfo or timezone.utc)) if first else now
    before = _iso(cb.due_at)
    cb.due_at = jobs.in_window(earliest - timedelta(seconds=1), org_id=cb.customer.org_id)
    log_event(db, staff.username, "queue.call_next", cb.id, changes={"due_at": [before, _iso(cb.due_at)]})
    db.commit()
    return _queue_item(db, cb)


@app.post("/api/queue/{cb_id}/retry")
def retry_queued_call(cb_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Put a failed or cancelled call back in the queue, for the next opening."""
    cb = _my_callback(db, staff, cb_id)
    if cb.status not in ("failed", "cancelled"):
        raise HTTPException(409, f"Only failed or cancelled calls can be retried (this one is {cb.status})")
    cb.status, cb.attempts, cb.last_error = "scheduled", 0, None
    cb.due_at = jobs.in_window(datetime.now(timezone.utc), org_id=cb.customer.org_id)
    log_event(db, staff.username, "queue.retry", cb.id)
    db.commit()
    return _queue_item(db, cb)


@app.delete("/api/queue/{cb_id}")
def delete_queued_call(cb_id: str, staff: Staff = Depends(require("calls")), db: Session = Depends(get_db)):
    """Take a waiting call out of the queue (kept as cancelled, so the audit log and history still show it)."""
    cb = _my_callback(db, staff, cb_id)
    if cb.status != "scheduled":
        raise HTTPException(409, f"This call is already {cb.status}")
    cb.status = "cancelled"
    log_event(db, staff.username, "queue.deleted", cb.id, cb.customer_id)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ organisation page (org admins)
PROFILE_KEYS = ("spoken_name", "contact_name", "contact_email", "contact_phone", "address", "website")
_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NUMBER_KINDS = {"local": "Local landline number", "mobile": "Mobile number", "toll_free": "Toll-free number"}


class OrgProfileIn(BaseModel):
    org_id: str | None = None      # platform admins choose the organisation
    name: str | None = Field(default=None, min_length=2, max_length=80)
    spoken_name: str = Field("", max_length=60)
    contact_name: str = Field("", max_length=80)
    contact_email: str = Field("", max_length=120)
    contact_phone: str = Field("", max_length=40)
    address: str = Field("", max_length=300)
    website: str = Field("", max_length=200)
    call_hours: str = Field("", max_length=11)   # "09:00-17:00"; empty = the platform's hours


class NumberRequestIn(BaseModel):
    org_id: str | None = None
    kind: str = "local"
    area: str = Field("", max_length=80)
    note: str = Field("", max_length=300)


class AssignNumberIn(BaseModel):
    number: str = Field("", max_length=20)


class RejectIn(BaseModel):
    reason: str = Field("", max_length=200)


def _profile_org(staff: Staff, org_id: str | None, db: Session) -> Organization:
    if staff.org_id:
        if org_id and org_id != staff.org_id:
            raise HTTPException(403, "You can only manage your own organisation")
        org_id = staff.org_id
    if not org_id:
        raise HTTPException(400, "Choose an organisation")
    o = db.get(Organization, org_id)
    if not o:
        raise HTTPException(404, "Organisation not found")
    return o


def _request_out(db: Session, r: NumberRequest) -> dict:
    org = db.get(Organization, r.org_id)
    return {"id": r.id, "org_id": r.org_id, "org": org.name if org else None, "kind": r.kind,
            "kind_label": NUMBER_KINDS.get(r.kind, r.kind), "area": r.area, "note": r.note, "status": r.status,
            "number": r.number, "requested_by": r.requested_by, "created_at": _iso(r.created_at),
            "decided_by": r.decided_by, "decided_at": _iso(r.decided_at), "reason": r.reason}


def _profile_out(db: Session, o: Organization) -> dict:
    with settings.use_org(o.id):
        st = telephony.status()
        own = settings.bundle_owner("TELEPHONY_FROM", o.id)
    reqs = db.query(NumberRequest).filter(NumberRequest.org_id == o.id).order_by(NumberRequest.created_at.desc()).limit(10)
    prof = o.profile
    return {"id": o.id, "name": o.name, "profile": {k: prof.get(k, "") for k in PROFILE_KEYS},
            "default_spoken_name": BUSINESS_NAME, "call_hours": o.call_hours or "",
            "hours": hours.fmt(hours.window(o.id)), "platform_hours": hours.fmt(hours.platform_window()),
            "open_now": hours.can_start(org_id=o.id), "calling_number": o.calling_number,
            "own_phone_account": own, "phone_ready": st["ready"], "number_in_use": st["number"],
            "number_kinds": [{"id": k, "label": v} for k, v in NUMBER_KINDS.items()],
            "requests": [_request_out(db, r) for r in reqs]}


def _clean(value: str, label: str) -> str:
    value = re.sub(r"\s+", " ", value or "").strip()
    if _CONTROL.search(value) or any(ch in value for ch in "<>{}"):
        raise HTTPException(400, f"{label} has characters that are not allowed")
    return value


@app.get("/api/org")
def get_org_profile(org_id: str | None = None, staff: Staff = Depends(require("org_profile")),
                    db: Session = Depends(get_db)):
    if not staff.org_id and not org_id:   # platform admins: the list to choose from, and every number request
        return {"orgs": [{"id": o.id, "name": o.name} for o in db.query(Organization).order_by(Organization.name)],
                "requests": [_request_out(db, r) for r in db.query(NumberRequest).order_by(NumberRequest.created_at.desc()).limit(100)],
                "platform_hours": hours.fmt(hours.platform_window())}
    return _profile_out(db, _profile_org(staff, org_id, db))


@app.put("/api/org")
def put_org_profile(body: OrgProfileIn, staff: Staff = Depends(require("org_profile")), db: Session = Depends(get_db)):
    o = _profile_org(staff, body.org_id, db)
    before_name, before_hours = o.name, o.call_hours
    prof = {k: _clean(getattr(body, k), k.replace("_", " ").capitalize()) for k in PROFILE_KEYS}
    if prof["contact_email"] and not _EMAIL.match(prof["contact_email"]):
        raise HTTPException(400, "Contact email does not look like an email address")
    if prof["website"] and not prof["website"].startswith(("https://", "http://")):
        raise HTTPException(400, "Website must start with https://")
    if body.call_hours:
        w = hours.parse(body.call_hours)
        if not w:
            raise HTTPException(400, "Calling hours must look like 09:00-18:00, with the start before the end")
        if not hours.within_platform(w):
            raise HTTPException(400, f"Calling hours must stay inside {hours.fmt(hours.platform_window())} IST")
        o.call_hours = hours.fmt(w)
    else:
        o.call_hours = None
    if body.name:
        name = _clean(body.name, "Name")
        if db.query(Organization).filter(func.lower(Organization.name) == name.lower(), Organization.id != o.id).first():
            raise HTTPException(409, "An organisation with this name already exists")
        o.name = name
    before = {**o.profile, "name": before_name, "call_hours": before_hours}
    after = {**prof, "name": o.name, "call_hours": o.call_hours}
    diff = {k: [before.get(k) or "", after.get(k) or ""] for k in after if (before.get(k) or "") != (after.get(k) or "")}
    o.profile = prof
    log_event(db, staff.username, "org.profile", o.id, ", ".join(diff) or "no change", changes=diff or None)
    db.commit()
    hours.invalidate()
    return _profile_out(db, o)


@app.post("/api/org/number-requests")
def request_number(body: NumberRequestIn, staff: Staff = Depends(require("org_profile")), db: Session = Depends(get_db)):
    o = _profile_org(staff, body.org_id, db)
    if body.kind not in NUMBER_KINDS:
        raise HTTPException(400, f"Choose one of: {', '.join(NUMBER_KINDS)}")
    if db.query(NumberRequest).filter(NumberRequest.org_id == o.id, NumberRequest.status == "pending").first():
        raise HTTPException(409, "You already have a request waiting. Cancel it to ask for something different.")
    r = NumberRequest(org_id=o.id, requested_by=staff.username, kind=body.kind,
                      area=_clean(body.area, "Area"), note=_clean(body.note, "Note"))
    db.add(r)
    db.flush()
    log_event(db, staff.username, "number.requested", o.id, f"{body.kind} {r.area}"[:200])
    db.commit()
    return _profile_out(db, o)


@app.post("/api/org/number-requests/{req_id}/cancel")
def cancel_number_request(req_id: str, staff: Staff = Depends(require("org_profile")), db: Session = Depends(get_db)):
    r = db.get(NumberRequest, req_id)
    if not r or not _mine(staff, r.org_id):
        raise HTTPException(404, "Request not found")
    if r.status != "pending":
        raise HTTPException(409, f"This request is already {r.status}")
    r.status, r.decided_by, r.decided_at = "cancelled", staff.username, datetime.now(timezone.utc)
    log_event(db, staff.username, "number.request_cancelled", r.org_id)
    db.commit()
    return _profile_out(db, db.get(Organization, r.org_id))


def _number_taken(db: Session, number: str, org_id: str) -> str | None:
    """Why this number cannot be an organisation's dedicated number, or None."""
    if number == re.sub(r"[^\d+]", "", settings.get("TELEPHONY_FROM", org_id=None)):
        return "This is the platform's shared number; buy a separate number for the organisation"
    if db.query(Organization).filter(Organization.calling_number == number, Organization.id != org_id).first():
        return "This number is already assigned to another organisation"
    for row in db.query(OrgSecret).filter(OrgSecret.name == "TELEPHONY_FROM", OrgSecret.org_id.isnot(None),
                                          OrgSecret.org_id != org_id):
        if re.sub(r"[^\d+]", "", row.value or "") == number:
            return "Another organisation calls from this number with its own phone account"
    return None


def _assign(db: Session, staff: Staff, o: Organization, raw: str) -> None:
    number = re.sub(r"[\s\-()]", "", raw or "")
    if number and not _E164.match(number):
        raise HTTPException(400, "Enter the number in +E.164 form, e.g. +918045671234")
    if number and (why := _number_taken(db, number, o.id)):
        raise HTTPException(409, why)
    before = o.calling_number
    o.calling_number = number or None
    log_event(db, staff.username, "number.assigned" if number else "number.released", o.id,
              f"{security.mask_phone(before) if before else '-'} -> {security.mask_phone(number) if number else '-'}")


@app.post("/api/number-requests/{req_id}/assign")
def assign_number(req_id: str, body: AssignNumberIn, staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    """Platform admin: the number was bought on the platform's phone account; give it to the organisation."""
    r = db.get(NumberRequest, req_id)
    if not r:
        raise HTTPException(404, "Request not found")
    if r.status != "pending":
        raise HTTPException(409, f"This request is already {r.status}")
    if not body.number.strip():
        raise HTTPException(400, "Enter the number to assign")
    o = db.get(Organization, r.org_id)
    _assign(db, staff, o, body.number)
    r.status, r.number, r.decided_by, r.decided_at = "assigned", o.calling_number, staff.username, datetime.now(timezone.utc)
    notify(db, "Your dedicated calling number is ready", f"Calls to your customers now come from {o.calling_number}.",
           org_id=o.id, roles=["org_admin"], level="success", link="/org.html", by=staff.username)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This number is already assigned to another organisation")
    return _request_out(db, r)


@app.post("/api/number-requests/{req_id}/reject")
def reject_number_request(req_id: str, body: RejectIn, staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    r = db.get(NumberRequest, req_id)
    if not r:
        raise HTTPException(404, "Request not found")
    if r.status != "pending":
        raise HTTPException(409, f"This request is already {r.status}")
    r.status, r.reason = "rejected", _clean(body.reason, "Reason") or None
    r.decided_by, r.decided_at = staff.username, datetime.now(timezone.utc)
    log_event(db, staff.username, "number.request_rejected", r.org_id)
    notify(db, "Calling number request not approved", r.reason or "Contact the platform team for details.",
           org_id=r.org_id, roles=["org_admin"], level="warning", link="/org.html", by=staff.username)
    db.commit()
    return _request_out(db, r)


@app.put("/api/orgs/{org_id}/calling-number")
def set_calling_number(org_id: str, body: AssignNumberIn, staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    """Platform admin: assign a dedicated number directly, or release it (empty)."""
    o = db.get(Organization, org_id)
    if not o:
        raise HTTPException(404, "Organisation not found")
    _assign(db, staff, o, body.number)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This number is already assigned to another organisation")
    return _profile_out(db, o)


# ------------------------------------------------------------------ my profile (everyone)
PROFILE_FIELDS = {"full_name": 80, "phone": 20, "title": 60, "email": 120}
DEFAULT_FOOTER = ("Astra Voice is a recorded confirmation and follow-up layer for brokers, NBFCs and MFIs. "
                  "It supports, and does not replace, SEBI in-person verification (IPV) or official KYC.")


class ProfileIn(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    title: str | None = None
    email: str | None = None


def _me_out(db: Session, u: User) -> dict:
    p = u.profile
    ids = db.query(StaffIdentity).filter(StaffIdentity.user_id == u.id).all()
    return {"username": u.username, "role": u.role, "role_label": security.ROLE_LABEL.get(u.role, u.role),
            "org": u.org.name if u.org_id and u.org else None, "created_at": _iso(u.created_at),
            "last_login": _iso(u.last_login), "sign_in_emails": [i.email for i in ids if i.email],
            "profile": {k: p.get(k, "") for k in PROFILE_FIELDS}, "tour_done": bool(p.get("tour_done")),
            # set by whoever gave access: shown, never editable here
            "frozen": ["username", "role", "org", "sign_in_emails"]}


@app.get("/api/me/profile")
def my_profile(staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    return _me_out(db, db.get(User, staff.id))


@app.put("/api/me/profile")
def save_my_profile(body: ProfileIn, staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    u = db.get(User, staff.id)
    p, changes = u.profile, {}
    for k, cap in PROFILE_FIELDS.items():
        v = getattr(body, k)
        if v is None:
            continue
        v = re.sub(r"\s+", " ", v).strip()
        if len(v) > cap:
            raise HTTPException(400, f"{k.replace('_', ' ').capitalize()} is too long (at most {cap} characters)")
        if k == "phone" and v and not re.fullmatch(r"\+?[0-9 ()-]{6,20}", v):
            raise HTTPException(400, "Phone: digits, spaces and + only")
        if k == "email" and v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise HTTPException(400, "That email address does not look right")
        if p.get(k, "") != v:
            changes[k] = [p.get(k, ""), v]
            p[k] = v
    if changes:
        u.profile = p
        log_event(db, staff.username, "profile.edited", staff.username, ", ".join(changes), changes=changes)
        db.commit()
    return _me_out(db, u)


class TourIn(BaseModel):
    done: bool = True


@app.post("/api/me/tour")
def tour_seen(body: TourIn, staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    u = db.get(User, staff.id)
    p = u.profile
    p["tour_done"] = body.done
    u.profile = p
    log_event(db, staff.username, "tour.finished" if body.done else "tour.restarted")
    db.commit()
    return {"tour_done": body.done}


# ------------------------------------------------------------------ site text (platform admin)
def site_text(db: Session, key: str, default: str = "") -> str:
    row = db.get(SiteSetting, key)
    return row.value if row else default


class FooterIn(BaseModel):
    text: str = Field(max_length=600)


@app.get("/api/site/footer")
def get_footer(db: Session = Depends(get_db)):
    row = db.get(SiteSetting, "footer_note")
    return {"text": row.value if row else DEFAULT_FOOTER, "default": DEFAULT_FOOTER,
            "updated_by": row.updated_by if row else None, "updated_at": _iso(row.updated_at) if row else None}


@app.put("/api/site/footer")
def put_footer(body: FooterIn, staff: Staff = Depends(require("admin")), db: Session = Depends(get_db)):
    text_ = re.sub(r"[ \t]+", " ", body.text).strip() or DEFAULT_FOOTER
    row = db.get(SiteSetting, "footer_note")
    old = row.value if row else DEFAULT_FOOTER
    if not row:
        row = SiteSetting(key="footer_note")
        db.add(row)
    row.value, row.updated_by, row.updated_at = text_, staff.username, datetime.now(timezone.utc)
    log_event(db, staff.username, "site.footer_edited", "footer_note", changes={"footer": [old, text_]})
    db.commit()
    return get_footer(db)


# ------------------------------------------------------------------ notifications (bell)
LEVELS = ("info", "success", "warning", "urgent")


def _audience(staff: Staff):
    """Notifications this person should see."""
    role = staff.role
    if staff.org_id:
        where = or_(Notification.org_id == staff.org_id, Notification.org_id.is_(None))
    else:
        where = or_(Notification.org_id.is_(None) & Notification.platform_staff.is_(True),
                    Notification.created_by == staff.username)
    return where, role


def _visible(n: Notification, staff: Staff) -> bool:
    if n.org_id and n.org_id != staff.org_id:
        return False
    if not n.org_id and not staff.org_id and not n.platform_staff and n.created_by != staff.username:
        return False
    return not n.roles or staff.role in n.roles or n.created_by == staff.username


def _note_out(n: Notification, read: bool | None = None, names: dict | None = None) -> dict:
    return {"id": n.id, "title": n.title, "body": n.body, "level": n.level, "link": n.link, "kind": n.kind,
            "created_by": n.created_by, "created_at": _iso(n.created_at), "roles": n.roles,
            "org_id": n.org_id, "org": (names or {}).get(n.org_id) if n.org_id else "Everyone",
            **({"read": read} if read is not None else {})}


def notify(db: Session, title: str, body: str = "", *, org_id: str | None, roles: list[str] | None = None,
           level: str = "info", link: str | None = None, by: str = "astra", kind: str = "auto",
           platform_staff: bool = True) -> Notification:
    n = Notification(org_id=org_id, title=title[:120], body=body[:2000], level=level, link=link, kind=kind,
                     created_by=by, platform_staff=platform_staff)
    n.roles = roles or []
    db.add(n)
    return n


@app.get("/api/notifications")
def my_notifications(limit: int = 30, staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    where, _ = _audience(staff)
    rows = [n for n in db.query(Notification).filter(where).order_by(Notification.created_at.desc()).limit(300)
            if _visible(n, staff)]
    read = {r.notification_id for r in db.query(NotificationRead).filter(
        NotificationRead.user_id == staff.id, NotificationRead.notification_id.in_([n.id for n in rows] or [""]))}
    return {"unread": sum(1 for n in rows if n.id not in read),
            "items": [_note_out(n, n.id in read) for n in rows[:max(1, min(limit, 200))]],
            "can_send": "team" in staff.perms}


class ReadIn(BaseModel):
    ids: list[str] = Field(default_factory=list, max_length=300)
    all: bool = False


@app.post("/api/notifications/read")
def mark_read(body: ReadIn, staff: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    where, _ = _audience(staff)
    rows = [n for n in db.query(Notification).filter(where).order_by(Notification.created_at.desc()).limit(300)
            if _visible(n, staff) and (body.all or n.id in body.ids)]
    have = {r.notification_id for r in db.query(NotificationRead).filter(NotificationRead.user_id == staff.id)}
    for n in rows:
        if n.id not in have:
            db.add(NotificationRead(notification_id=n.id, user_id=staff.id))
    db.commit()
    return {"ok": True, "marked": len([n for n in rows if n.id not in have])}


class NotifyIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    body: str = Field(default="", max_length=2000)
    level: str = "info"
    link: str | None = Field(default=None, max_length=200)
    roles: list[str] = Field(default_factory=list)
    org_id: str | None = None          # platform admins: one organisation, or "" / None for everyone
    include_platform: bool = True      # platform admins sending to everyone: also show platform staff


@app.post("/api/notifications")
def send_notification(body: NotifyIn, staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    if body.level not in LEVELS:
        raise HTTPException(400, f"level must be one of {', '.join(LEVELS)}")
    bad = [r for r in body.roles if r not in security.ROLES]
    if bad:
        raise HTTPException(400, f"Unknown role: {', '.join(bad)}")
    link = (body.link or "").strip() or None
    if link and not re.fullmatch(r"/(?![/\\])[A-Za-z0-9._\-/#?=&]*", link):   # not //host: that leaves the app
        raise HTTPException(400, "The link must be a page inside Astra Voice, starting with /")
    if staff.org_id:
        org_id = staff.org_id
    else:
        org_id = body.org_id or None
        if org_id and not db.get(Organization, org_id):
            raise HTTPException(404, "Organisation not found")
    n = notify(db, _clean(body.title, "Title") or "", body.body.strip(), org_id=org_id, roles=body.roles,
               level=body.level, link=link, by=staff.username, kind="manual",
               platform_staff=bool(body.include_platform) if not staff.org_id else False)
    db.flush()
    log_event(db, staff.username, "notification.sent", n.id,
              f"to {org_id or 'everyone'}" + (f" ({', '.join(body.roles)})" if body.roles else ""))
    db.commit()
    return _note_out(n, names=_org_names(db))


def _org_names(db: Session) -> dict:
    return {o.id: o.name for o in db.query(Organization)}


@app.get("/api/notifications/sent")
def sent_notifications(staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    q = db.query(Notification)
    if staff.org_id:
        q = q.filter(Notification.org_id == staff.org_id)
    rows = q.order_by(Notification.created_at.desc()).limit(500).all()
    counts = dict(db.query(NotificationRead.notification_id, func.count(NotificationRead.id))
                  .filter(NotificationRead.notification_id.in_([n.id for n in rows] or [""]))
                  .group_by(NotificationRead.notification_id).all())
    names = _org_names(db)
    return [{**_note_out(n, names=names), "read_by": counts.get(n.id, 0)} for n in rows]


# ------------------------------------------------------------------ organisation chart
@app.get("/api/org-chart")
def org_chart(staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    """Who is in which organisation, under which role. Platform admins see every organisation and the platform team."""
    users = _scope(db.query(User), staff, User.org_id).order_by(User.username).all()
    orgs = [db.get(Organization, staff.org_id)] if staff.org_id else db.query(Organization).order_by(Organization.name).all()

    def person(u: User) -> dict:
        p = u.profile
        return {"id": u.id, "username": u.username, "name": p.get("full_name") or "", "title": p.get("title") or "",
                "role": u.role, "active": u.active, "last_login": _iso(u.last_login), "me": u.id == staff.id}

    def by_role(members: list[User], roles) -> list[dict]:
        return [{"role": r, "label": security.ROLE_LABEL[r], "people": [person(u) for u in members if u.role == r]}
                for r in roles]

    out = [{"id": o.id, "name": o.name, "active": o.active, "calling_number": o.calling_number,
            "customers": db.query(Customer).filter(Customer.org_id == o.id).count(),
            "roles": by_role([u for u in users if u.org_id == o.id], security.ORG_ROLES)} for o in orgs if o]
    platform = None if staff.org_id else {"name": "Astra Voice platform",
                                          "roles": by_role([u for u in users if not u.org_id], security.ROLES)}
    return {"platform": platform, "orgs": out, "can_edit_orgs": "orgs" in staff.perms,
            "roles": [{"id": r, "label": security.ROLE_LABEL[r]} for r in security.ROLES]}


@app.delete("/api/orgs/{org_id}")
def delete_org(org_id: str, staff: Staff = Depends(require("orgs")), db: Session = Depends(get_db)):
    """Remove an organisation that holds no customer records. One with records is switched off instead,
    so its calls and recordings stay available for audits (erase its customers first to remove it fully)."""
    o = db.get(Organization, org_id)
    if not o:
        raise HTTPException(404, "Organisation not found")
    held = db.query(Customer).filter(Customer.org_id == o.id).count()
    if held:
        raise HTTPException(409, f"{o.name} still holds {held} customer record(s). Switch it off instead, or erase "
                                 "its customers first: their calls and recordings are kept for audits until then.")
    members = db.query(User).filter(User.org_id == o.id).all()
    for u in members:
        _remove_user(db, staff, u)
    for model in (Workflow, WorkflowCard, FormDoc, OrgSecret, NumberRequest, Callback):
        col = getattr(model, "org_id", None)
        if col is not None:
            db.query(model).filter(col == o.id).delete(synchronize_session=False)
    db.query(Invite).filter(Invite.org_id == o.id).delete(synchronize_session=False)
    name = o.name
    db.delete(o)
    log_event(db, staff.username, "org.deleted", org_id, f"{name}, {len(members)} account(s) removed")
    db.commit()
    hours.invalidate()
    return {"ok": True}


def _remove_user(db: Session, staff: Staff, u: User) -> None:
    _withdraw_invites_of(db, u.username)
    db.query(StaffIdentity).filter(StaffIdentity.user_id == u.id).delete(synchronize_session=False)
    db.query(NotificationRead).filter(NotificationRead.user_id == u.id).delete(synchronize_session=False)
    log_event(db, staff.username, "user.deleted", u.username, f"{u.role}" + (f" in {u.org_id}" if u.org_id else ""))
    db.delete(u)


@app.delete("/api/users/{user_id}")
def delete_user(user_id: str, staff: Staff = Depends(require("team")), db: Session = Depends(get_db)):
    """Remove an account. Its sign-ins and changes stay in the audit log under its username."""
    u = db.get(User, user_id)
    if not u or not _mine(staff, u.org_id):
        raise HTTPException(404, "User not found")
    if u.id == staff.id:
        raise HTTPException(400, "You cannot delete your own account")
    if u.role == "admin" and db.query(User).filter(User.role == "admin", User.active.is_(True)).count() <= 1:
        raise HTTPException(400, "This is the last platform admin")
    _remove_user(db, staff, u)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ web UI
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
