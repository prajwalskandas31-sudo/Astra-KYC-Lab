"""Tests for audit chain, review decisions, metrics and the safety notice (no web stack needed)."""

import pytest

from server import audit, dialogue, metrics, review

RAMESH = {"name": "Ramesh Kumar", "language": "kn", "date_of_birth": "1978-06-12",
          "pan_last4": "4821", "address": "14 Station Road, Hubli"}


def _chain(n=3):
    prev, out = audit.GENESIS, []
    for i in range(1, n + 1):
        at = f"2026-01-01T00:00:0{i}"
        h = audit.turn_hash(prev, "c1", i, "agent", f"line {i}", at)
        out.append({"seq": i, "speaker": "agent", "text": f"line {i}", "at": at, "prev_hash": prev, "hash": h})
        prev = h
    return out


def test_chain_valid():
    r = audit.verify_chain("c1", _chain())
    assert r["valid"] and r["turns"] == 3


def test_chain_detects_edit_delete_and_reorder():
    t = _chain(); t[1]["text"] = "tampered"
    assert audit.verify_chain("c1", t)["broken_at_seq"] == 2
    t = _chain(); del t[1]
    assert not audit.verify_chain("c1", t)["valid"]
    t = _chain(); t[0], t[1] = t[1], t[0]
    assert not audit.verify_chain("c1", t)["valid"]


def test_greeting_has_safety_notice_in_every_language():
    for lang in ("en", "hi", "kn"):
        _, utt = dialogue.start({**RAMESH, "language": lang}, "Astra Finance")
        assert "OTP" in utt["text"] and "OTP" in utt["roman"] and "OTP" in utt["en"]
        assert "call us back" in utt["en"]


def _state(status=review.PENDING):
    return {"corrections": [{"field": "address", "old": "a", "new": "b", "status": status}]}


def test_review_approve_reject_once():
    s = _state()
    c = review.decide(s, 0, "approve", "ravi", "t")
    assert c["status"] == review.APPROVED and c["reviewed_by"] == "ravi"
    with pytest.raises(ValueError):
        review.decide(s, 0, "reject", "ravi", "t")


def test_review_bad_input():
    with pytest.raises(ValueError):
        review.decide(_state(), 5, "approve", "x", "t")
    with pytest.raises(ValueError):
        review.decide(_state(), 0, "maybe", "x", "t")


def test_metrics():
    calls = [
        {"status": "Completed", "duration_seconds": 60, "language": "kn", "corrections": 1, "customer_turns": 5, "unclear_turns": 1},
        {"status": "Needs human", "duration_seconds": 30, "language": "kn", "corrections": 0, "customer_turns": 4, "unclear_turns": 3},
        {"status": "In progress", "duration_seconds": None, "language": "hi", "corrections": 0, "customer_turns": 0, "unclear_turns": 0},
    ]
    m = metrics.summarise(calls, cost_per_human_call=30, cost_per_astra_call=5)
    assert m["finished_calls"] == 2 and m["completion_rate"] == 0.5 and m["handoff_rate"] == 0.5
    assert m["avg_duration_seconds"] == 45 and m["estimated_saving"] == 25
    assert m["per_language"]["kn"]["unclear_rate"] == round(4 / 9, 3)
    assert metrics.summarise([])["completion_rate"] is None
