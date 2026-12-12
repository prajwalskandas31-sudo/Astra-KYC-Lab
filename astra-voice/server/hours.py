"""Calling hours: when Astra may phone customers, with a hard stop at the end.

* The platform sets the outer limit with CALL_WINDOW (default 09:00-18:00 IST, inside TRAI's 9 am - 9 pm rule).
* Each organisation can narrow it on its Organisation page (Organization.call_hours), never widen it.
* Hard stop: nothing is dialled outside the hours (queued calls wait for the next opening), a phone call that
  staff start by hand is refused, and every outbound call gets a provider time limit that ends it at the stop,
  so no call runs past the closing time.
"""

import logging
import os
import re
import threading
import time as _time
from datetime import datetime, time, timedelta, timezone

log = logging.getLogger("astra.hours")
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_WINDOW = "09:00-18:00"
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

_cache: dict[str | None, str | None] = {}
_cache_at = 0.0
_lock = threading.Lock()


def parse(value: str) -> tuple[time, time] | None:
    """'09:00-18:00' -> (09:00, 18:00); None when malformed or the start is not before the end."""
    try:
        a, b = (x.strip() for x in (value or "").split("-"))
    except ValueError:
        return None
    if not (_HHMM.match(a) and _HHMM.match(b)):
        return None
    start, end = time.fromisoformat(a), time.fromisoformat(b)
    return (start, end) if start < end else None


def fmt(w: tuple[time, time]) -> str:
    return f"{w[0].strftime('%H:%M')}-{w[1].strftime('%H:%M')}"


def platform_window() -> tuple[time, time]:
    w = parse(os.getenv("CALL_WINDOW") or DEFAULT_WINDOW)   # unset or empty (docker-compose passes "") = 9 to 6
    if w is None:
        log.warning("CALL_WINDOW should look like 09:00-18:00; using that")
        return time(9, 0), time(18, 0)
    return w


def _org_hours(org_id: str | None) -> str | None:
    """The organisation's own hours (cached for a few seconds: the dialler asks for every queued call)."""
    global _cache, _cache_at
    if org_id is None:
        return None
    with _lock:
        if _time.monotonic() - _cache_at < 5 and org_id in _cache:
            return _cache[org_id]
    from .db import Organization, SessionLocal   # late import: db does not import this module
    try:
        with SessionLocal() as db:
            org = db.get(Organization, org_id)
            value = org.call_hours if org else None
    except Exception:
        value = None
    with _lock:
        if _time.monotonic() - _cache_at >= 5:
            _cache, _cache_at = {}, _time.monotonic()
        _cache[org_id] = value
    return value


def invalidate() -> None:
    global _cache_at
    with _lock:
        _cache_at = 0.0


def window(org_id: str | None = None) -> tuple[time, time]:
    """The hours that apply to this organisation: its own, clipped to the platform's limit."""
    outer = platform_window()
    own = parse(_org_hours(org_id) or "")
    if not own:
        return outer
    start, end = max(own[0], outer[0]), min(own[1], outer[1])
    return (start, end) if start < end else outer


def within_platform(w: tuple[time, time]) -> bool:
    outer = platform_window()
    return outer[0] <= w[0] and w[1] <= outer[1]


def next_open(dt: datetime, org_id: str | None = None) -> datetime:
    """`dt` (UTC) if calls are allowed then, otherwise the next opening (UTC)."""
    start, end = window(org_id)
    local = dt.astimezone(IST)
    if local.time() < start:
        local = local.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
    elif local.time() >= end:
        local = (local + timedelta(days=1)).replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
    return local.astimezone(timezone.utc)


def seconds_left(now: datetime | None = None, org_id: str | None = None) -> int:
    """Seconds until today's hard stop; 0 when calls are not allowed right now."""
    now = now or datetime.now(timezone.utc)
    start, end = window(org_id)
    local = now.astimezone(IST)
    if not (start <= local.time() < end):
        return 0
    stop = local.replace(hour=end.hour, minute=end.minute, second=0, microsecond=0)
    return int((stop - local).total_seconds())


def is_open(now: datetime | None = None, org_id: str | None = None) -> bool:
    return seconds_left(now, org_id) > 0


# A call needs at least this long before the stop to be worth starting (the KYC script takes a few minutes).
MIN_CALL_SECONDS = int(os.getenv("MIN_CALL_SECONDS") or "120")


def can_start(now: datetime | None = None, org_id: str | None = None) -> bool:
    return seconds_left(now, org_id) >= MIN_CALL_SECONDS


def closed_message(org_id: str | None = None) -> str:
    return f"Calls are allowed only between {fmt(window(org_id)).replace('-', ' and ')} IST (hard stop at the end)."
