"""Anchor each finished call's audit head hash outside the database.

The per-call hash chain (audit.py) shows whether a transcript was edited, but a
database admin could rewrite a whole chain and recompute every hash. Anchoring
closes that gap: when a call ends, its head hash is written to

  1. an append-only anchor log (JSON lines). Each entry is chained to the
     previous entry and signed with ANCHOR_SIGNING_KEY. Point ANCHOR_LOG_PATH at
     storage the database admin cannot write: a different server, a mounted
     WORM / S3 Object Lock bucket, or a different OS user's directory.
  2. optionally ANCHOR_WEBHOOK_URL (POSTed as JSON): an independent witness such
     as a compliance inbox, a ticketing system or a timestamping service.

A record is "anchored and intact" only when its recomputed head equals the head
in a correctly signed anchor entry. Rewriting a chain in the database then shows
up as "head does not match anchor".
"""

import hashlib
import hmac
import json
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

import httpx

from . import security

log = logging.getLogger("astra.anchors")
_lock = threading.Lock()


def _path() -> Path:
    default = security._data_dir() / "anchors" / "anchor-log.jsonl"
    p = Path(os.getenv("ANCHOR_LOG_PATH", "").strip() or str(default))
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _key() -> tuple[bytes, bool]:
    env = os.getenv("ANCHOR_SIGNING_KEY", "").strip()
    if env:
        return env.encode(), False
    return security._derive(b"anchor-signing"), True


def warnings() -> list[str]:
    out = []
    if _key()[1]:
        out.append("ANCHOR_SIGNING_KEY is not set: anchors are signed with a key derived from ASTRA_DATA_KEY. "
                   "Use a separate key held by compliance, not by the database admin.")
    db_dir = security._data_dir().resolve()
    if _path().resolve().is_relative_to(db_dir) and not os.getenv("ANCHOR_WEBHOOK_URL"):
        out.append("Audit anchors are stored next to the database. Set ANCHOR_LOG_PATH to write-once storage "
                   "the database admin cannot edit, or set ANCHOR_WEBHOOK_URL to an independent witness.")
    return out


def _entry_hash(entry: dict) -> str:
    body = {k: entry[k] for k in ("seq", "at", "call_id", "head", "turns", "prev")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _sign(h: str) -> str:
    return hmac.new(_key()[0], h.encode(), hashlib.sha256).hexdigest()


def _read() -> list[dict]:
    p = _path()
    if not p.exists():
        return []
    out = []
    for raw in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.strip():
            try:
                e = json.loads(raw)
            except ValueError:
                e = None
            out.append(e if isinstance(e, dict) else {"damaged": True})   # verify_log reports it; find() skips it
    return out


def anchor(call_id: str, head: str, turns: int) -> dict:
    """Append one signed entry and (best effort) send it to the webhook."""
    with _lock:
        entries = [e for e in _read() if not e.get("damaged")]
        prev = entries[-1]["entry_hash"] if entries else "0" * 64
        entry = {"seq": len(entries) + 1, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "call_id": call_id, "head": head, "turns": turns, "prev": prev}
        entry["entry_hash"] = _entry_hash(entry)
        entry["sig"] = _sign(entry["entry_hash"])
        with _path().open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")
    url = os.getenv("ANCHOR_WEBHOOK_URL", "").strip()
    if url:
        try:
            httpx.post(url, json={"type": "astra.audit_anchor", **entry}, timeout=5)
        except Exception as e:  # the local log is the source of truth; the webhook is a second witness
            log.warning("Anchor webhook failed for call %s: %s", call_id, e)
    return entry


def verify_log() -> dict:
    """Check every entry's chain link and signature."""
    prev = "0" * 64
    entries = _read()
    for e in entries:
        if e.get("damaged"):
            return {"valid": False, "entries": len(entries), "broken_at": None, "reason": "unreadable line in the anchor file"}
        if e.get("prev") != prev or _entry_hash(e) != e.get("entry_hash"):
            return {"valid": False, "entries": len(entries), "broken_at": e.get("seq"), "reason": "anchor chain broken"}
        if not hmac.compare_digest(_sign(e["entry_hash"]), e.get("sig", "")):
            return {"valid": False, "entries": len(entries), "broken_at": e.get("seq"), "reason": "bad signature"}
        prev = e["entry_hash"]
    return {"valid": True, "entries": len(entries), "broken_at": None, "reason": None, "path": str(_path())}


def find(call_id: str) -> dict | None:
    """Latest correctly signed anchor entry for a call, or None."""
    found = None
    for e in _read():
        if not e.get("damaged") and e.get("call_id") == call_id and hmac.compare_digest(_sign(e.get("entry_hash", "")), e.get("sig", "")) \
                and _entry_hash(e) == e.get("entry_hash"):
            found = e
    return found


def check(call_id: str, current_head: str | None) -> dict:
    e = find(call_id)
    if not e:
        return {"anchored": False, "matches": None, "anchored_at": None}
    return {"anchored": True, "matches": e["head"] == current_head, "anchored_at": e["at"],
            "anchored_head": e["head"], "anchor_seq": e["seq"]}
