"""Background work: callbacks, data retention and the CRM webhook.

* Callbacks: "call me later", no answer, and missed calls create a Callback row.
  Due times are moved into the allowed calling window (CALL_WINDOW, default
  09:00-20:00 IST, inside TRAI's 9 am - 9 pm limit). The worker dials due
  callbacks when telephony is configured; otherwise they wait on the staff
  Callbacks page.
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

from . import settings, telephony
from .db import Call, Callback, Customer, SessionLocal, SmsLog, log_event

log = logging.getLogger("astra.jobs")
IST = timezone(timedelta(hours=5, minutes=30))

RETENTION_DAYS = int(os.getenv("RETENTION_DAYS") or "180")
MAX_CALLBACK_ATTEMPTS = int(os.getenv("MAX_CALLBACK_ATTEMPTS") or "3")
DELAYS_MIN = {
    "missed_call": int(os.getenv("MISSED_CALL_CALLBACK_MINUTES") or "1"),
    "customer_request": int(os.getenv("CALL_LATER_MINUTES") or "240"),
    "no_answer": int(os.getenv("NO_ANSWER_RETRY_MINUTES") or "120"),
    "staff": 0,
}


def _window() -> tuple[time, time]:
    try:
        a, b = os.getenv("CALL_WINDOW", "09:00-20:00").split("-")
        start, end = time.fromisoformat(a.strip()), time.fromisoformat(b.strip())
        if start < end:
            return start, end
    except ValueError:
        pass
    log.warning("CALL_WINDOW should look like 09:00-20:00; using that")
    return time(9, 0), time(20, 0)


def in_window(dt: datetime) -> datetime:
    """Move a UTC datetime into the next allowed IST calling slot."""
    start, end = _window()
    local = dt.astimezone(IST)
    if local.time() < start:
        local = local.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
    elif local.time() >= end:
        local = (local + timedelta(days=1)).replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
    return local.astimezone(timezone.utc)


def schedule_callback(db: Session, customer: Customer, source: str, now: datetime | None = None,
                      flow: str = "kyc", minutes: int | None = None) -> Callback | None:
    """Create (or reuse) a pending callback. Returns None when the attempt limit is reached."""
    now = now or datetime.now(timezone.utc)
    pending = next((c for c in customer.callbacks if c.status == "scheduled" and (c.flow or "kyc") == flow), None)
    if pending:
        return pending
    recent = [c for c in customer.callbacks if c.source == source and c.status in ("done", "failed")]
    if source != "missed_call" and len(recent) >= MAX_CALLBACK_ATTEMPTS:
        return None
    cb = Callback(customer=customer, source=source, flow=flow,
                  due_at=in_window(now + timedelta(minutes=DELAYS_MIN.get(source, 60) if minutes is None else minutes)))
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
        db.delete(c)
    n_sms = 0
    for m in db.query(SmsLog).all():
        if m.at and m.at.replace(tzinfo=m.at.tzinfo or timezone.utc) < cutoff:
            db.delete(m)
            n_sms += 1
    for cb in db.query(Callback).filter(Callback.status.in_(["done", "failed", "cancelled"])).all():
        if cb.created_at and cb.created_at.replace(tzinfo=cb.created_at.tzinfo or timezone.utc) < cutoff:
            db.delete(cb)
    result = {"retention_days": days, "cutoff": cutoff.isoformat(timespec="seconds"),
              "calls_deleted": n_calls, "turns_deleted": n_turns, "sms_deleted": n_sms}
    log_event(db, by, "retention.purge", None, json.dumps(result))
    db.commit()
    return result


# ------------------------------------------------------------------ worker loops
def dial_due_callbacks(start_call) -> int:
    """Place calls for due callbacks. `start_call(db, customer, channel, by)` -> Call."""
    n = 0
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        due = [c for c in db.query(Callback).filter(Callback.status == "scheduled").all()
               if c.due_at.replace(tzinfo=c.due_at.tzinfo or timezone.utc) <= now]
        for cb in due:
            # each organisation may use its own phone credentials (Secrets screen); skip those without any
            settings.set_org(cb.customer.org_id)
            if not telephony.status()["ready"]:
                continue
            cb.attempts += 1
            cb.status = "dialing"
            extra = {"flow": cb.flow} if (cb.flow or "kyc") != "kyc" else {}
            try:
                call = start_call(db, cb.customer, telephony.provider(), "callback-worker", **extra)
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
                cb.status = "failed" if cb.attempts >= MAX_CALLBACK_ATTEMPTS else "scheduled"
                cb.due_at = in_window(now + timedelta(minutes=30))
                st = call.state
                st.update(ended=True, status="No answer", step="ended", ended_reason=f"Dial failed: {ref}")
                call.state = st
                call.status = "No answer"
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
