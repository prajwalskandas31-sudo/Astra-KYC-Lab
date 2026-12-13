"""Background work: callbacks, data retention and the CRM webhook.

* Callbacks: "call me later", no answer, and missed calls create a Callback row.
  Staff can also queue calls to one or many customers (source "staff").
  Due times are moved into the organisation's calling hours (hours.py: CALL_WINDOW,
  default 09:00-18:00 IST, narrowed per organisation). The worker dials due
  callbacks when telephony is configured, a few per round, and never outside the
  hours: a call still waiting at the hard stop moves to the next opening.
* Retention (DPDP): calls, transcripts and SMS logs older than RETENTION_DAYS are
  deleted daily. The audit anchor log keeps only hashes, never personal data.
* CRM: when a call ends, a summary (no transcript) is POSTed to CRM_WEBHOOK_URL,
  signed with CRM_WEBHOOK_SECRET in X-Astra-Signature (sha256=<hex HMAC of body>).
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, time, timedelta, timezone

import httpx
from sqlalchemy.orm import Session

from . import hours, recordings, settings, telephony
from .db import Call, CallIssue, Callback, Customer, SessionLocal, SmsLog, log_event

log = logging.getLogger("astra.jobs")
IST = timezone(timedelta(hours=5, minutes=30))

RETENTION_DAYS = int(os.getenv("RETENTION_DAYS") or "180")
# Calls placed per worker round (every 30 s). Phone providers limit calls per second per account; a big queue
# drains steadily instead of ringing everyone at once.
MAX_DIALS_PER_ROUND = int(os.getenv("MAX_DIALS_PER_ROUND") or "5")
MAX_CALLBACK_ATTEMPTS = int(os.getenv("MAX_CALLBACK_ATTEMPTS") or "3")
DELAYS_MIN = {
    "missed_call": int(os.getenv("MISSED_CALL_CALLBACK_MINUTES") or "1"),
    "customer_request": int(os.getenv("CALL_LATER_MINUTES") or "240"),
    "no_answer": int(os.getenv("NO_ANSWER_RETRY_MINUTES") or "120"),
    "staff": 0,
}


def in_window(dt: datetime, org_id: str | None = None) -> datetime:
    """Move a UTC datetime into the next allowed calling slot of the organisation (hours.py)."""
    return hours.next_open(dt, org_id)


def schedule_callback(db: Session, customer: Customer, source: str, now: datetime | None = None,
                      flow: str = "kyc", minutes: int | None = None, by: str | None = None) -> Callback | None:
    """Create (or reuse) a pending callback. Returns None when the attempt limit is reached."""
    now = now or datetime.now(timezone.utc)
    pending = next((c for c in customer.callbacks if c.status == "scheduled" and (c.flow or "kyc") == flow), None)
    if pending:
        return pending
    recent = [c for c in customer.callbacks if c.source == source and c.status in ("done", "failed")]
    # automatic retries stop after a few tries; a missed call from the customer or staff choosing to call does not
    if source not in ("missed_call", "staff") and len(recent) >= MAX_CALLBACK_ATTEMPTS:
        return None
    due = now + timedelta(minutes=DELAYS_MIN.get(source, 60) if minutes is None else minutes)
    cb = Callback(customer=customer, source=source, flow=flow, created_by=by,
                  due_at=in_window(due, org_id=customer.org_id))
    db.add(cb)
    return cb


# ------------------------------------------------------------------ CRM
def crm_payload(call: Call, record_url: str) -> dict:
    s = call.state
    return {
        "event": "astra.call.ended",
        "flow": call.flow or "kyc",
        "call_id": call.id,
        "customer_id": call.customer_id,
        "status": call.status,
        "ended_reason": s.get("ended_reason"),
        "consent_at": s.get("consent_at"),
        "verification": s.get("verification"),
        "sms_code": (s.get("otp") or {}).get("status"),
        "astra_id": (s.get("astra_id_check") or {}).get("status"),
        "assisted": bool(s.get("assisted")),
        "corrections": [{"field": c["field"], "status": c["status"]} for c in s.get("corrections", [])],
        "callback_requested": bool(s.get("callback")),
        "language": s.get("lang"),
        "channel": call.channel,
        "record_url": record_url,
    }


def send_crm(payload: dict) -> bool:
    url = os.getenv("CRM_WEBHOOK_URL", "").strip()
    if not url:
        return False
    body = json.dumps(payload, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json"}
    secret = os.getenv("CRM_WEBHOOK_SECRET", "")
    if secret:
        headers["X-Astra-Signature"] = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    for attempt in range(3):
        try:
            r = httpx.post(url, content=body, headers=headers, timeout=5)
            if r.status_code < 300:
                return True
        except Exception as e:
            log.warning("CRM webhook attempt %d failed: %s", attempt + 1, e)
    return False


def send_webhook(url: str, payload: dict) -> bool:
    """POST a workflow's call summary to a staff-chosen https address. Refuses private and local
    addresses (checked again after DNS) and does not follow redirects."""
    from urllib.parse import urlparse
    import ipaddress
    import socket
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        return False
    try:
        ips = {ai[4][0] for ai in socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP)}
    except OSError as e:
        log.warning("Workflow webhook: cannot resolve host: %s", e)
        return False
    if not ips or any(not ipaddress.ip_address(ip.split("%")[0]).is_global for ip in ips):
        log.warning("Workflow webhook refused: %s resolves to a private address", p.hostname)
        return False
    # Connect to the address that was checked (no second DNS lookup that could be rebound);
    # TLS still verifies the certificate against the real host name via SNI.
    ip = sorted(ips)[0]
    netloc = f"[{ip}]" if ":" in ip else ip
    pinned = p._replace(netloc=f"{netloc}:{p.port or 443}").geturl()
    body = json.dumps(payload, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json", "Host": p.netloc.rsplit("@", 1)[-1]}
    secret = os.getenv("CRM_WEBHOOK_SECRET", "")
    if secret:
        headers["X-Astra-Signature"] = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    try:
        with httpx.Client(timeout=5, follow_redirects=False) as client:
            r = client.send(client.build_request("POST", pinned, content=body, headers=headers,
                                                 extensions={"sni_hostname": p.hostname}))
        return r.status_code < 300
    except Exception as e:
        log.warning("Workflow webhook failed: %s", e)
        return False


# ------------------------------------------------------------------ retention
def purge(db: Session, days: int = RETENTION_DAYS, now: datetime | None = None, by: str = "system") -> dict:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    old_calls = [c for c in db.query(Call).all()
                 if c.started_at and c.started_at.replace(tzinfo=c.started_at.tzinfo or timezone.utc) < cutoff]
    n_calls = len(old_calls)
    n_turns = sum(len(c.turns) for c in old_calls)
    for c in old_calls:
        recordings.delete(c.id)   # Astra's copy of the call audio is kept no longer than the transcript
        db.delete(c)
    n_sms = 0
    for m in db.query(SmsLog).all():
        if m.at and m.at.replace(tzinfo=m.at.tzinfo or timezone.utc) < cutoff:
            db.delete(m)
            n_sms += 1
    db.query(CallIssue).filter(CallIssue.at < cutoff).delete(synchronize_session=False)   # issue archive too
    for cb in db.query(Callback).filter(Callback.status.in_(["done", "failed", "cancelled"])).all():
        if cb.created_at and cb.created_at.replace(tzinfo=cb.created_at.tzinfo or timezone.utc) < cutoff:
            db.delete(cb)
    result = {"retention_days": days, "cutoff": cutoff.isoformat(timespec="seconds"),
              "calls_deleted": n_calls, "turns_deleted": n_turns, "sms_deleted": n_sms}
    log_event(db, by, "retention.purge", None, json.dumps(result))
    db.commit()
    return result


# ------------------------------------------------------------------ worker loops
def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=dt.tzinfo or timezone.utc)


def dial_due_callbacks(start_call, limit: int | None = None) -> int:
    """Place calls for due callbacks, oldest first, at most `limit` (MAX_DIALS_PER_ROUND) this round.
    `start_call(db, customer, channel, by)` -> Call."""
    n = 0
    limit = MAX_DIALS_PER_ROUND if limit is None else limit
    now = datetime.now(timezone.utc)
    with settings.use_org(None), SessionLocal() as db:   # each callback switches organisation; restored afterwards
        due = sorted((c for c in db.query(Callback).filter(Callback.status == "scheduled").all() if _utc(c.due_at) <= now),
                     key=lambda c: _utc(c.due_at))
        for cb in due:
            if n >= limit:
                break
            org = cb.customer.org_id
            # each organisation may use its own phone credentials (Secrets screen); skip those without any
            settings.set_org(org)
            if not telephony.status()["ready"]:
                continue
            if not hours.can_start(now, org):
                # hard stop: past closing time (or too close to it) the call waits for the next opening
                cb.due_at = in_window(now + timedelta(seconds=hours.MIN_CALL_SECONDS), org_id=org)
                db.commit()
                continue
            cb.attempts += 1
            cb.status = "dialing"
            extra = {"flow": cb.flow} if (cb.flow or "kyc") != "kyc" else {}
            try:
                call = start_call(db, cb.customer, telephony.provider(), cb.created_by or "callback-worker", **extra)
            except Exception as e:   # e.g. the workflow was deleted: do not block the other callbacks
                db.rollback()
                cb = db.get(Callback, cb.id)
                cb.status, cb.last_error = "failed", str(getattr(e, "detail", e))[:200]
                db.commit()
                continue
            ok, ref = telephony.place_call(cb.customer.phone, call.id)
            call.channel_ref = ref if ok else None
            cb.call_id = call.id
            if ok:
                cb.status = "done"
                n += 1
            else:
                cb.last_error = ref
                # a set-up problem (wrong key, number not on the account, India not allowed) fails the same way every
                # time: stop now instead of ringing Twilio again every 30 minutes; only an outage is retried
                retry = telephony.can_retry(ref) and cb.attempts < MAX_CALLBACK_ATTEMPTS
                cb.status = "scheduled" if retry else "failed"
                cb.due_at = in_window(now + timedelta(minutes=30), org_id=org)
                st = call.state
                st.update(ended=True, status="Dial failed", step="ended", ended_reason=f"Dial failed: {ref}",
                          dial_retry=retry)
                call.state = st
                call.status = "Dial failed"
                call.ended_at = now
            db.commit()
    return n


async def run_forever(start_call, interval: int = 30, tick=None) -> None:
    """`tick()` runs every round before dialling (workflow schedules queue their calls there)."""
    last_purge = None
    while True:
        try:
            if tick:
                await asyncio.to_thread(tick)
            await asyncio.to_thread(dial_due_callbacks, start_call)
            today = datetime.now(timezone.utc).date()
            if last_purge != today:
                with SessionLocal() as db:
                    r = await asyncio.to_thread(purge, db)
                log.info("Retention purge: %s", r)
                last_purge = today
        except Exception as e:  # keep the worker alive
            log.exception("Background job error: %s", e)
        await asyncio.sleep(interval)
