"""Tamper-evident call log: every turn is hashed together with the previous turn's hash.

Editing, deleting or re-ordering any stored turn breaks every hash after it, so
`verify_chain` can show that a record was changed after the call. This is
tamper-*evidence*, not tamper-proofing: anchor the head hash somewhere the
database admin cannot write (a signed email, a WORM bucket) for real audits.
"""

import hashlib
import json

GENESIS = "0" * 64


def turn_hash(prev_hash: str, call_id: str, seq: int, speaker: str, text: str, at: str) -> str:
    payload = json.dumps([prev_hash, call_id, seq, speaker, text, at], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_chain(call_id: str, turns: list[dict]) -> dict:
    """`turns`: dicts with seq, speaker, text, at, prev_hash, hash, in seq order."""
    prev = GENESIS
    for t in turns:
        if t.get("prev_hash") != prev:
            return {"valid": False, "broken_at_seq": t["seq"], "reason": "previous-hash link broken", "head": None}
        if turn_hash(prev, call_id, t["seq"], t["speaker"], t["text"], t["at"]) != t.get("hash"):
            return {"valid": False, "broken_at_seq": t["seq"], "reason": "turn content changed", "head": None}
        prev = t["hash"]
    return {"valid": True, "broken_at_seq": None, "reason": None, "head": prev, "turns": len(turns)}
